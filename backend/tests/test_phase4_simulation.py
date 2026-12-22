from __future__ import annotations

import json

import httpx
import yaml

from app.services.routing_service import (
    DemoRouteProvider,
    GraphHopperRouteProvider,
    validate_flood_polygons,
)
from app.settings import load_settings


def _create_stroke(client):
    res = client.post(
        "/api/incidents",
        json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
    )
    assert res.status_code == 201
    return res.json()["incident"]["incident_id"]


def test_kurla_and_hindmata_flood_polygons_individual_and_combined(client):
    inc_id = _create_stroke(client)
    cfg = client.get("/api/config").json()
    poly_ids = {p["polygon_id"] for p in cfg["flood_polygons"]}
    assert poly_ids == {"flood_kurla_segment", "flood_hindmata_segment"}

    # Toggle Hindmata only -> H4 gets detour (+5m), H2 unchanged (17m).
    r1 = client.post(
        "/api/simulation/events",
        json={
            "event_type": "TOGGLE_FLOOD",
            "payload": {"polygon_id": "flood_hindmata_segment", "active": True},
        },
    )
    assert r1.status_code == 200
    assert r1.json()["simulation_state"]["flood_polygon_ids"] == ["flood_hindmata_segment"]
    rec1 = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    validate_flood_polygons(rec1["active_flood_polygons"])
    assert rec1["routes"]["H4"]["flooded_avoided"] is True
    assert rec1["routes"]["H4"]["eta_interval"]["expected"] == 32.0
    assert rec1["routes"]["H2"]["flooded_avoided"] is False
    assert rec1["routes"]["H2"]["eta_interval"]["expected"] == 17.0

    # Add Kurla too -> both polygons active, H2 detours (+4m -> 21m) and H3 promotes to Plan A!
    r2 = client.post(
        "/api/simulation/events",
        json={
            "event_type": "TOGGLE_FLOOD",
            "payload": {"polygon_id": "flood_kurla_segment", "active": True},
        },
    )
    assert set(r2.json()["simulation_state"]["flood_polygon_ids"]) == poly_ids
    rec2 = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert len(rec2["active_flood_polygons"]["features"]) == 2
    assert rec2["routes"]["H2"]["eta_interval"]["expected"] == 21.0
    assert rec2["plan_a"]["hospital_id"] == "H3"
    detail = client.get(f"/api/incidents/{inc_id}").json()
    assert any(e["event_type"] == "FLOOD_TOGGLED" for e in detail["timeline"])


def test_traffic_regimes_update_etas_and_intervals(client):
    inc_id = _create_stroke(client)
    normal = client.get(f"/api/incidents/{inc_id}/recommendations").json()["routes"]["H2"]
    client.post(
        "/api/simulation/events",
        json={"event_type": "SET_TRAFFIC", "payload": {"traffic_scenario": "peak"}},
    )
    peak = client.get(f"/api/incidents/{inc_id}/recommendations").json()["routes"]["H2"]
    client.post(
        "/api/simulation/events",
        json={"event_type": "SET_TRAFFIC", "payload": {"traffic_scenario": "heavy"}},
    )
    heavy = client.get(f"/api/incidents/{inc_id}/recommendations").json()["routes"]["H2"]

    assert normal["eta_interval"]["expected"] < peak["eta_interval"]["expected"]
    assert peak["eta_interval"]["expected"] < heavy["eta_interval"]["expected"]
    assert (heavy["eta_interval"]["high"] - heavy["eta_interval"]["low"]) > (
        normal["eta_interval"]["high"] - normal["eta_interval"]["low"]
    )


def test_prealert_state_machine_blocks_ready_to_declined_and_regression(client):
    inc_id = _create_stroke(client)
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
    client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "ACCEPTED"},
    )
    client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "PREPARING"},
    )
    rdy = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "READY"},
    )
    assert rdy.status_code == 200

    for bad_status in ("DECLINED", "ACCEPTED", "PREPARING", "TIMED_OUT"):
        resp = client.post(
            f"/api/incidents/{inc_id}/hospital-response",
            json={"hospital_id": "H2", "status": bad_status},
        )
        assert resp.status_code == 409, f"Expected 409 for READY->{bad_status}"
        assert resp.json()["error"]["code"] == "INVALID_PREALERT_TRANSITION"


def test_timed_out_and_declined_are_terminal_and_require_resend(client):
    inc_id = _create_stroke(client)
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
    tmo = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "TIMED_OUT"},
    )
    assert tmo.status_code == 200
    for bad_status in ("RECEIVED", "ACCEPTED", "PREPARING", "READY", "DECLINED"):
        resp = client.post(
            f"/api/incidents/{inc_id}/hospital-response",
            json={"hospital_id": "H2", "status": bad_status},
        )
        assert resp.status_code == 409, f"Expected 409 for TIMED_OUT->{bad_status}"
        assert resp.json()["error"]["code"] == "INVALID_PREALERT_TRANSITION"
        assert "new pre-alert" in resp.json()["error"]["message"].lower()

    # Distinct resend creates a fresh SENT attempt and logs a new PREALERT_SENT event.
    resend = client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
    assert resend.status_code == 201
    assert resend.json()["prealert"]["status"] == "SENT"
    detail = client.get(f"/api/incidents/{inc_id}").json()
    assert any(
        e["event_type"] == "PREALERT_SENT"
        and "new attempt after timed_out" in e["summary"].lower()
        for e in detail["timeline"]
    )

    # DECLINED is likewise terminal for that pre-alert.
    client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "DECLINED"},
    )
    for bad_status in ("RECEIVED", "ACCEPTED", "PREPARING", "READY", "TIMED_OUT"):
        resp = client.post(
            f"/api/incidents/{inc_id}/hospital-response",
            json={"hospital_id": "H2", "status": bad_status},
        )
        assert resp.status_code == 409, f"Expected 409 for DECLINED->{bad_status}"
        assert resp.json()["error"]["code"] == "INVALID_PREALERT_TRANSITION"


def test_trigger_no_response_keeps_confirmation_separate_from_handover(client):
    inc_id = _create_stroke(client)
    res = client.post(
        "/api/simulation/events",
        json={
            "event_type": "TRIGGER_NO_RESPONSE",
            "payload": {"incident_id": inc_id, "hospital_id": "H1"},
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["details"]["handover_created"] is False
    assert body["details"]["confirmation"]["status"] == "TIMED_OUT"
    assert body["details"]["confirmation"]["resource_id"] == "ct_scanner"

    h1 = client.get("/api/hospitals/H1").json()
    assert len(h1["incoming_prealerts"]) == 0
    assert len(h1["pending_confirmations"]) == 1
    assert h1["pending_confirmations"][0]["status"] == "TIMED_OUT"
    ct = next(r for r in h1["resources"] if r["resource_id"] == "ct_scanner")
    assert ct["freshness_state"] == "STALE"


def test_post_ready_diversion_and_resource_outage_promote_backup(client):
    inc_id = _create_stroke(client)
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
    client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "READY"},
    )

    # Post-READY diversion promotes H3 and transfers handover card + logs PLAN_B_PROMOTED.
    div = client.post(
        "/api/hospitals/H2/diversion",
        json={"active": True, "reason": "Post-READY power interruption (sim)"},
    ).json()
    assert div["promoted_incidents"][0]["new_plan_a"] == "H3"
    h3 = client.get("/api/hospitals/H3").json()
    assert len(h3["incoming_prealerts"]) == 1
    assert h3["incoming_prealerts"][0]["handover_card"]["case_id"] == inc_id
    detail = client.get(f"/api/incidents/{inc_id}").json()
    assert any(e["event_type"] == "PLAN_B_PROMOTED" and e["hospital_id"] == "H3" for e in detail["timeline"])

    # Also test post-READY resource unavailability on H3:
    # While H1 is still stale, H4 (ETA 27) is 20m slower than H1 (ETA 7) > 12m tolerance,
    # so H1 surfaces ONLY with manual_dispatcher_review_required=True.
    client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H3", "status": "READY"},
    )
    upd = client.patch(
        "/api/hospitals/H3/resources/ct_scanner",
        json={"value": 0, "source_tier": "TIER_2"},
    )
    assert upd.status_code == 200
    rec = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert rec["plan_a"]["hospital_id"] == "H1"
    assert rec["manual_dispatcher_review_required"] is True

    # Once H1 explicitly confirms CT down, H4 becomes Plan A cleanly.
    client.patch(
        "/api/hospitals/H1/resources/ct_scanner",
        json={"value": 0, "source_tier": "TIER_2"},
    )
    rec2 = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert rec2["plan_a"]["hospital_id"] == "H4"
    assert rec2["manual_dispatcher_review_required"] is False


def test_clock_advance_expires_ttl_naturally(client):
    # diversion_active starts 2m old with TTL 10m -> advancing +11m makes it STALE (13m > 10m).
    client.post(
        "/api/simulation/events",
        json={"event_type": "ADVANCE_CLOCK", "payload": {"minutes": 11}},
    )
    h2 = client.get("/api/hospitals/H2").json()
    div = next(r for r in h2["resources"] if r["resource_id"] == "diversion_active")
    assert div["age_minutes"] == 13.0
    assert div["freshness_state"] == "STALE"


def test_offline_sync_deduplicates_and_rejects_stale_conflicts_without_overwriting(client):
    # First update H1 CT on backend at t = 13:00:00Z.
    client.post(
        "/api/simulation/events",
        json={"event_type": "ADVANCE_CLOCK", "payload": {"minutes": 5}},
    )
    client.patch(
        "/api/hospitals/H1/resources/ct_scanner",
        json={"value": 1, "source_tier": "TIER_2"},
    )

    # Now sync an offline queue containing:
    # 1) valid flood event (applied),
    # 2) duplicate of same flood event (deduped),
    # 3) stale SET_RESOURCE targeting H1.ct_scanner with older base_observed_at (conflict, skipped!),
    # 4) malformed event missing resource_id (conflict, does not crash batch!).
    sync = client.post(
        "/api/simulation/events",
        json={
            "event_type": "SYNC_OFFLINE_QUEUE",
            "payload": {
                "events": [
                    {
                        "event_id": "OFF-FLOOD-1",
                        "event_type": "TOGGLE_FLOOD",
                        "payload": {"polygon_id": "flood_kurla_segment", "active": True},
                    },
                    {
                        "event_id": "OFF-FLOOD-1",
                        "event_type": "TOGGLE_FLOOD",
                        "payload": {"polygon_id": "flood_kurla_segment", "active": False},
                    },
                    {
                        "event_id": "OFF-STALE-CT",
                        "event_type": "SET_RESOURCE",
                        "payload": {"hospital_id": "H1", "resource_id": "ct_scanner", "value": 0},
                        "base_observed_at": "2026-12-21T12:05:00Z",
                    },
                    {
                        "event_id": "OFF-BAD",
                        "event_type": "SET_RESOURCE",
                        "payload": {"hospital_id": "H1", "value": 0},
                    },
                ]
            },
        },
    ).json()

    assert sync["details"]["applied_ids"] == ["OFF-FLOOD-1"]
    assert sync["details"]["deduped_ids"] == ["OFF-FLOOD-1"]
    assert len(sync["details"]["conflicts"]) == 2
    assert sync["details"]["conflicts"][0]["code"] == "STALE_OFFLINE_CONFLICT"
    # Verify newer backend H1 CT=1 was NOT overwritten!
    h1_ct = next(
        r for r in client.get("/api/hospitals/H1").json()["resources"] if r["resource_id"] == "ct_scanner"
    )
    assert h1_ct["value"] == 1


def test_graphhopper_fallback_preserves_multi_flood_polygons():
    s = load_settings()
    hdoc = json.loads(s.hospitals_fixture_path.read_text(encoding="utf-8"))
    sdoc = yaml.safe_load(s.scenarios_config_path.read_text(encoding="utf-8"))
    demo = DemoRouteProvider(s.route_cache_path, sdoc)
    origin = sdoc["origins"]["ghatkopar_west_corridor"]

    def fail(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    client = httpx.Client(transport=httpx.MockTransport(fail))
    gh = GraphHopperRouteProvider("http://offline:8989", demo, client=client)
    matrix = gh.get_routing_matrix(
        "ghatkopar_west_corridor",
        {"lat": origin["lat"], "lon": origin["lon"]},
        hdoc["hospitals"],
        "normal",
        flood_active=True,
        flood_polygon_ids=["flood_kurla_segment", "flood_hindmata_segment"],
    )
    client.close()
    assert matrix.fallback_active is True
    assert matrix.provider == "demo_cached"
    assert len(matrix.active_flood_polygons["features"]) == 2
    assert matrix.eta_from_origin_minutes["H2"] == 21.0
    assert matrix.eta_from_origin_minutes["H4"] == 32.0
