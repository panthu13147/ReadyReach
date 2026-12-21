from __future__ import annotations


def test_canonical_stroke_initial_and_no_response_variant(client):
    created = client.post(
        "/api/incidents",
        json={
            "pathway_id": "STROKE",
            "origin_id": "ghatkopar_west_corridor",
            "age_band": "55-64",
            "last_known_well_minutes_ago": 45,
        },
    ).json()
    inc_id = created["incident"]["incident_id"]
    rec = created["recommendation"]

    assert rec["sim_now"] == "2026-12-21T13:00:00Z"
    assert rec["plan_a"]["hospital_id"] == "H2"
    assert rec["plan_b"]["hospital_id"] == "H3"
    assert rec["plan_c"]["hospital_id"] == "H4"
    h1 = next(c for c in rec["ranked_candidates"] if c["hospital_id"] == "H1")
    assert h1["stale_essential"] is True
    assert h1["plan_a_restricted"] is True
    assert h1["manual_confirmation_required"] is True

    # Send pre-alert to H1 -> creates stale confirmation ping for ct_scanner.
    pa = client.post(
        f"/api/incidents/{inc_id}/prealerts",
        json={"hospital_id": "H1", "send_confirmation_if_stale": True},
    ).json()
    assert len(pa["confirmation_requests"]) == 1
    assert pa["confirmation_requests"][0]["resource_id"] == "ct_scanner"
    req_id = pa["confirmation_requests"][0]["request_id"]

    # Variant A: H1 does not respond -> remains STALE/TIMED_OUT, never promoted to available.
    resp = client.post(
        f"/api/hospitals/H1/confirmations/{req_id}/respond",
        json={"outcome": "NO_RESPONSE_TIMEOUT"},
    ).json()
    assert resp["manual_phone_confirmation_required"] is True
    assert resp["confirmation"]["status"] == "TIMED_OUT"

    rec_after = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert rec_after["plan_a"]["hospital_id"] == "H2"
    h1_after = next(c for c in rec_after["ranked_candidates"] if c["hospital_id"] == "H1")
    assert h1_after["score_components"]["prealert_timeout_risk_applied"] is True
    assert any(r["key"] == "ct_scanner" and r["state"] == "STALE" for r in h1_after["requirements"])


def test_canonical_stroke_ct_unavailable_and_h2_diversion_promotes_h3_h4(client):
    inc_id = client.post(
        "/api/incidents",
        json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
    ).json()["incident"]["incident_id"]

    pa = client.post(
        f"/api/incidents/{inc_id}/prealerts",
        json={"hospital_id": "H1", "send_confirmation_if_stale": True},
    ).json()
    req_id = pa["confirmation_requests"][0]["request_id"]

    # Variant B: H1 explicitly reports CT unavailable -> hard excluded.
    client.post(
        f"/api/hospitals/H1/confirmations/{req_id}/respond",
        json={"outcome": "REPORT_UNAVAILABLE"},
    )
    # Send pre-alert to H2 so handover card preservation is tested on diversion.
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
    rec_b = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert "H1" in rec_b["excluded"]
    assert rec_b["plan_a"]["hospital_id"] == "H2"
    assert rec_b["plan_b"]["hospital_id"] == "H3"
    assert rec_b["plan_c"]["hospital_id"] == "H4"

    # Toggle H2 diversion -> promotes H3 to Plan A and regenerates H4 as Plan B.
    div = client.post(
        "/api/hospitals/H2/diversion",
        json={"active": True, "reason": "ED bay saturated (simulated)"},
    ).json()
    assert div["promoted_incidents"][0]["previous_plan_a"] == "H2"
    assert div["promoted_incidents"][0]["new_plan_a"] == "H3"
    assert div["promoted_incidents"][0]["new_plan_b"] == "H4"
    assert div["promoted_incidents"][0]["promoted_from_plan_b"] is True

    rec_after = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert rec_after["plan_a"]["hospital_id"] == "H3"
    assert rec_after["plan_b"]["hospital_id"] == "H4"
    assert rec_after["plan_c"] is None
    assert "H2" in rec_after["excluded"]


def test_stale_h1_remains_restricted_after_h2_diversion_and_warns_when_exceeded(client):
    inc_id = client.post(
        "/api/incidents",
        json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
    ).json()["incident"]["incident_id"]

    # H2 diverts while H1 is STILL stale (no CT response):
    # H3 ETA=18 is 11 min slower than H1 ETA=7 (<= 12 min tolerance), so H3 is Plan A and H4 is Plan B!
    client.post("/api/hospitals/H2/diversion", json={"active": True})
    rec = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert rec["plan_a"]["hospital_id"] == "H3"
    assert rec["plan_b"]["hospital_id"] == "H4"
    assert rec["plan_c"]["hospital_id"] == "H1"
    assert rec["plan_c"]["plan_a_restricted"] is True

    # Under heavy traffic (1.45x), H3 ETA=26.1 vs H1 ETA=10.15 (extra=15.95 > 12 min):
    # Guardrail tolerance is exceeded -> manual_dispatcher_review_required MUST be True!
    client.post(
        "/api/simulation/events",
        json={"event_type": "SET_TRAFFIC", "payload": {"traffic_scenario": "heavy"}},
    )
    rec_heavy = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert rec_heavy["plan_a"]["hospital_id"] == "H1"
    assert rec_heavy["manual_dispatcher_review_required"] is True
    assert "never silently auto-dispatch" in rec_heavy["manual_review_reason"].lower()


def test_flood_toggle_reroutes_h2_and_promotes_h3(client):
    inc_id = client.post(
        "/api/incidents",
        json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
    ).json()["incident"]["incident_id"]
    before = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert before["plan_a"]["hospital_id"] == "H2"
    assert before["routes"]["H2"]["eta_interval"]["expected"] == 17.0

    client.post(
        "/api/simulation/events",
        json={"event_type": "TOGGLE_FLOOD", "payload": {"active": True}},
    )
    after = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert after["routes"]["H2"]["flooded_avoided"] is True
    assert after["routes"]["H2"]["eta_interval"]["expected"] == 21.0
    assert after["plan_a"]["hospital_id"] == "H3"
    assert after["plan_b"]["hospital_id"] == "H2"
    assert len(after["active_flood_polygons"]["features"]) == 1


def test_accepted_vs_preparing_vs_ready_prep_semantics(client):
    inc_id = client.post(
        "/api/incidents",
        json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
    ).json()["incident"]["incident_id"]
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})

    acc = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "ACCEPTED"},
    ).json()
    assert "not a guaranteed bed reservation" in acc["notice"].lower()
    assert acc["recommendation"]["plan_a"]["prep_minutes"] == 10.0

    client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "PREPARING"},
    )
    client.post(
        "/api/simulation/events",
        json={"event_type": "ADVANCE_CLOCK", "payload": {"minutes": 4}},
    )
    mid = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert mid["plan_a"]["prep_minutes"] == 6.0

    rdy = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "READY"},
    ).json()
    assert rdy["recommendation"]["plan_a"]["prep_minutes"] == 0.0


def test_serial_ct_queue_and_icu_herding_prevention(client):
    # Serial CT queue: two simultaneous STROKE cases at H2.
    inc1 = client.post(
        "/api/incidents",
        json={"pathway_id": "STROKE", "origin_id": "ghatkopar_west_corridor"},
    ).json()["incident"]["incident_id"]
    client.post(
        f"/api/incidents/{inc1}/hospital-response",
        json={"hospital_id": "H2", "status": "ACCEPTED"},
    )
    inc2 = client.post(
        "/api/simulation/events",
        json={"event_type": "SPAWN_SECOND_INCIDENT", "payload": {"pathway_id": "STROKE"}},
    ).json()["details"]
    h2_for_inc2 = next(
        c for c in inc2["recommendation"]["ranked_candidates"] if c["hospital_id"] == "H2"
    )
    assert h2_for_inc2["serial_queue_minutes"] == 20.0
    assert h2_for_inc2["prep_minutes"] == 30.0
    assert any(r["key"] == "ct_scanner" and r["state"] == "VERIFIED" for r in h2_for_inc2["requirements"])

    # Consumable ICU herding: reset to icu_herding_pair preset where H1 has icu_beds=1.
    client.post("/api/simulation/reset", json={"scenario_id": "icu_herding_pair"})
    c1 = client.post(
        "/api/incidents",
        json={
            "pathway_id": "CARDIAC_ARREST",
            "origin_id": "vikhroli_south_corridor",
            "intake_flags": {"critical_care_required": True},
        },
    ).json()
    assert c1["recommendation"]["plan_a"]["hospital_id"] == "H1"
    client.post(
        f"/api/incidents/{c1['incident']['incident_id']}/hospital-response",
        json={"hospital_id": "H1", "status": "ACCEPTED"},
    )
    c2 = client.post(
        "/api/incidents",
        json={
            "pathway_id": "CARDIAC_ARREST",
            "origin_id": "vikhroli_south_corridor",
            "intake_flags": {"critical_care_required": True},
        },
    ).json()
    assert "H1" in c2["recommendation"]["excluded"]
    assert "No uncommitted capacity" in " ".join(c2["recommendation"]["excluded"]["H1"])
    assert c2["recommendation"]["plan_a"]["hospital_id"] != "H1"
