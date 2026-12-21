from __future__ import annotations


def test_health_and_config_endpoints(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    hdata = health.json()
    assert hdata["status"] == "ok"
    assert hdata["engine_version"] == "0.4.0"
    assert hdata["simulated"] is True
    assert hdata["sim_now"] == "2026-12-21T13:00:00Z"

    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    cdata = cfg.json()
    assert "STROKE" in cdata["pathways"]
    assert "ct_scanner" in cdata["resources"]
    assert "heuristic" in cdata["risk_notice"].lower()


def test_hospitals_and_resource_validation_errors(client):
    listing = client.get("/api/hospitals")
    assert listing.status_code == 200
    ids = [h["hospital_id"] for h in listing.json()["hospitals"]]
    assert ids == ["H1", "H2", "H3", "H4"]

    bad_type = client.patch(
        "/api/hospitals/H1/resources/ct_scanner",
        json={"value": True, "source_tier": "TIER_2"},
    )
    assert bad_type.status_code == 422
    assert bad_type.json()["error"]["code"] == "INVALID_RESOURCE_VALUE"

    missing = client.get("/api/hospitals/H99")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "HOSPITAL_NOT_FOUND"


def test_resource_update_is_idempotent(client):
    first = client.patch(
        "/api/hospitals/H1/resources/ct_scanner",
        json={"value": 1, "source_tier": "TIER_2", "event_id": "EVT-IDEMP-1"},
    )
    assert first.status_code == 200
    assert first.json()["applied"] is True
    assert first.json()["resource"]["freshness_state"] == "VERIFIED"

    dup = client.patch(
        "/api/hospitals/H1/resources/ct_scanner",
        json={"value": 0, "source_tier": "TIER_2", "event_id": "EVT-IDEMP-1"},
    )
    assert dup.status_code == 200
    assert dup.json()["applied"] is False
    # Value must stay 1 because duplicate event_id was ignored.
    check = client.get("/api/hospitals/H1").json()
    ct = next(r for r in check["resources"] if r["resource_id"] == "ct_scanner")
    assert ct["value"] == 1


def test_override_and_audit_trail(client):
    created = client.post(
        "/api/incidents",
        json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
    )
    assert created.status_code == 201
    inc_id = created.json()["incident"]["incident_id"]

    ovr = client.post(
        f"/api/incidents/{inc_id}/override",
        json={"target_hospital_id": "H3", "reason": "Crew radio request (simulated)"},
    )
    assert ovr.status_code == 200
    assert ovr.json()["engine_plan_a_id"] == "H2"
    assert ovr.json()["selected_destination_id"] == "H3"

    detail = client.get(f"/api/incidents/{inc_id}").json()
    assert len(detail["overrides"]) == 1
    assert any(e["event_type"] == "MANUAL_OVERRIDE" for e in detail["timeline"])
    # Engine recommendation stays authoritative and unchanged by override.
    assert detail["recommendation"]["plan_a"]["hospital_id"] == "H2"


def test_offline_queue_dedup_and_phase5_honest_stub(client):
    client.post("/api/simulation/events", json={"event_type": "SET_OFFLINE", "payload": {"offline": True}})
    sync = client.post(
        "/api/simulation/events",
        json={
            "event_type": "SYNC_OFFLINE_QUEUE",
            "payload": {
                "events": [
                    {"event_id": "OFF-1", "event_type": "TOGGLE_FLOOD", "payload": {"active": True}},
                    {"event_id": "OFF-1", "event_type": "TOGGLE_FLOOD", "payload": {"active": False}},
                ]
            },
        },
    )
    assert sync.status_code == 200
    assert sync.json()["details"]["applied_ids"] == ["OFF-1"]
    assert sync.json()["details"]["deduped_ids"] == ["OFF-1"]
    assert sync.json()["simulation_state"]["flood_active"] is True

    sim_run = client.post(
        "/api/simulation/run",
        json={"preset": "quick_demo", "cases_per_seed": 2, "run_ablations": False, "run_sweeps": False},
    )
    assert sim_run.status_code == 202
    assert sim_run.json()["label"] == "SIMULATED RESULTS"
    assert sim_run.json()["run_id"].startswith("quick_demo_")

    listing = client.get("/api/simulation/results")
    assert listing.status_code == 200
    assert any(r["run_id"] == sim_run.json()["run_id"] for r in listing.json()["runs"])


def test_websocket_receives_live_event_broadcast(client):
    with client.websocket_connect("/ws/events") as ws:
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}
        client.post(
            "/api/incidents",
            json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
        )
        msg = ws.receive_json()
        assert msg["type"] == "incident_updated"
        assert msg["sim_now"] == "2026-12-21T13:00:00Z"
