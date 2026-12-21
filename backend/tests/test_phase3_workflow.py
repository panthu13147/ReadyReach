from __future__ import annotations


def _create_stroke_incident(client):
    res = client.post(
        "/api/incidents",
        json={
            "pathway_id": "STROKE",
            "origin_id": "ghatkopar_west_corridor",
            "age_band": "55-64",
            "last_known_well_minutes_ago": 45,
            "synthetic_vitals": {"bp": "158/94", "hr_bpm": 92, "spo2_pct": 96},
            "interventions_given": ["IV line placed"],
        },
    )
    assert res.status_code == 201
    return res.json()["incident"]["incident_id"]


def test_incoming_prealert_is_scoped_to_target_hospital(client):
    inc_id = _create_stroke_incident(client)
    sent = client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
    assert sent.status_code == 201

    h2 = client.get("/api/hospitals/H2").json()
    h3 = client.get("/api/hospitals/H3").json()
    assert len(h2["incoming_prealerts"]) == 1
    assert h2["incoming_prealerts"][0]["incident_id"] == inc_id
    assert h2["incoming_prealerts"][0]["status"] == "SENT"
    assert "not a guaranteed bed reservation" in h2["incoming_prealerts"][0]["notice"].lower()
    assert len(h3["incoming_prealerts"]) == 0


def test_received_and_accepted_do_not_reduce_prep_time(client):
    inc_id = _create_stroke_incident(client)
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})

    rec_v = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "RECEIVED"},
    ).json()
    assert rec_v["prealert"]["status"] == "RECEIVED"
    assert rec_v["commitment_status"] is None
    assert rec_v["recommendation"]["plan_a"]["prep_minutes"] == 10.0

    acc = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "ACCEPTED"},
    ).json()
    assert acc["prealert"]["status"] == "ACCEPTED"
    assert acc["commitment_status"] == "ACCEPTED"
    assert acc["recommendation"]["plan_a"]["prep_minutes"] == 10.0
    assert "not a guaranteed bed reservation" in acc["notice"].lower()


def test_preparing_decays_and_ready_zeros_base_prep_subject_to_serial_queue(client):
    inc1 = _create_stroke_incident(client)
    inc2 = _create_stroke_incident(client)
    client.post(f"/api/incidents/{inc1}/prealerts", json={"hospital_id": "H2"})
    client.post(f"/api/incidents/{inc2}/prealerts", json={"hospital_id": "H2"})

    # Accept inc1 at H2 -> adds 20m CT serial workload for OTHER incidents (inc2).
    client.post(
        f"/api/incidents/{inc1}/hospital-response",
        json={"hospital_id": "H2", "status": "ACCEPTED"},
    )
    client.post(
        f"/api/incidents/{inc2}/hospital-response",
        json={"hospital_id": "H2", "status": "PREPARING"},
    )
    client.post("/api/simulation/events", json={"event_type": "ADVANCE_CLOCK", "payload": {"minutes": 4}})

    mid = client.get(f"/api/incidents/{inc2}/recommendations").json()
    h2_mid = next(c for c in mid["ranked_candidates"] if c["hospital_id"] == "H2")
    # Base prep 10 - 4 elapsed = 6m, plus 20m CT serial queue from inc1 = 26m!
    assert h2_mid["serial_queue_minutes"] == 20.0
    assert h2_mid["prep_minutes"] == 26.0

    rdy = client.post(
        f"/api/incidents/{inc2}/hospital-response",
        json={"hospital_id": "H2", "status": "READY"},
    ).json()
    h2_rdy = next(c for c in rdy["recommendation"]["ranked_candidates"] if c["hospital_id"] == "H2")
    # READY sets base prep to 0m, while serial CT queue (20m) remains!
    assert h2_rdy["prep_minutes"] == 20.0


def test_declined_promotes_plan_b_and_preserves_handover_card(client):
    inc_id = _create_stroke_incident(client)
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
    orig_card = client.get("/api/hospitals/H2").json()["incoming_prealerts"][0]["handover_card"]

    declined = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "DECLINED", "note": "CT bay blocked"},
    ).json()
    assert declined["commitment_status"] == "CANCELLED"
    promo = declined["promoted_plan_change"]
    assert promo["previous_plan_a"] == "H2"
    assert promo["new_plan_a"] == "H3"
    assert promo["new_plan_b"] == "H4"
    assert promo["promoted_from_plan_b"] is True
    assert promo["handover_card_preserved"] is True
    assert "H2" in declined["recommendation"]["excluded"]

    h3 = client.get("/api/hospitals/H3").json()
    assert len(h3["incoming_prealerts"]) == 1
    assert h3["incoming_prealerts"][0]["handover_card"]["case_id"] == orig_card["case_id"]
    assert h3["incoming_prealerts"][0]["handover_card"]["age_band"] == orig_card["age_band"]

    detail = client.get(f"/api/incidents/{inc_id}").json()
    assert any(e["event_type"] == "PLAN_B_PROMOTED" and e["hospital_id"] == "H3" for e in detail["timeline"])


def test_timed_out_acknowledgement_promotes_backup_and_adds_risk(client):
    inc_id = _create_stroke_incident(client)
    client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})

    res = client.post(
        f"/api/incidents/{inc_id}/hospital-response",
        json={"hospital_id": "H2", "status": "TIMED_OUT"},
    ).json()
    assert res["promoted_plan_change"]["new_plan_a"] == "H3"
    h2 = next(c for c in res["recommendation"]["ranked_candidates"] if c["hospital_id"] == "H2")
    assert h2["stale_essential"] is True
    assert h2["score_components"]["prealert_timeout_risk_applied"] is True
    assert h2["plan_a_restricted"] is True


def test_confirmation_available_refreshes_stale_h1_data(client):
    inc_id = _create_stroke_incident(client)
    pa = client.post(
        f"/api/incidents/{inc_id}/prealerts",
        json={"hospital_id": "H1", "send_confirmation_if_stale": True},
    ).json()
    req_id = pa["confirmation_requests"][0]["request_id"]

    resp = client.post(
        f"/api/hospitals/H1/confirmations/{req_id}/respond",
        json={"outcome": "CONFIRM_AVAILABLE"},
    ).json()
    assert resp["confirmation"]["status"] == "CONFIRMED"
    assert resp["manual_phone_confirmation_required"] is False
    assert resp["updated_resource"]["freshness_state"] == "VERIFIED"
    assert resp["updated_resource"]["age_minutes"] == 0.0

    rec = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    # Now that H1 CT is freshly verified, closest H1 (ETA 7m) becomes Plan A!
    assert rec["plan_a"]["hospital_id"] == "H1"


def test_hospital_resource_update_reevaluates_active_incidents(client):
    inc_id = _create_stroke_incident(client)
    before = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert before["plan_a"]["hospital_id"] == "H2"

    upd = client.patch(
        "/api/hospitals/H2/resources/ct_scanner",
        json={"value": 0, "source_tier": "TIER_2"},
    ).json()
    assert inc_id in upd["reevaluated_incidents"]
    assert upd["resource"]["freshness_state"] == "UNAVAILABLE"

    after = client.get(f"/api/incidents/{inc_id}/recommendations").json()
    assert "H2" in after["excluded"]
    assert after["plan_a"]["hospital_id"] == "H3"


def test_websocket_broadcasts_for_hospital_workflow_events(client):
    inc_id = _create_stroke_incident(client)
    with client.websocket_connect("/ws/events") as ws:
        client.post(f"/api/incidents/{inc_id}/prealerts", json={"hospital_id": "H2"})
        assert ws.receive_json()["type"] == "prealert_updated"

        client.post(
            f"/api/incidents/{inc_id}/hospital-response",
            json={"hospital_id": "H2", "status": "ACCEPTED"},
        )
        msg_acc = ws.receive_json()
        assert msg_acc["type"] == "prealert_updated"
        assert msg_acc["payload"]["status"] == "ACCEPTED"

        client.post(
            f"/api/incidents/{inc_id}/hospital-response",
            json={"hospital_id": "H2", "status": "PREPARING"},
        )
        assert ws.receive_json()["payload"]["status"] == "PREPARING"

        client.post(
            f"/api/incidents/{inc_id}/hospital-response",
            json={"hospital_id": "H2", "status": "READY"},
        )
        assert ws.receive_json()["payload"]["status"] == "READY"

        client.patch(
            "/api/hospitals/H2/resources/icu_beds",
            json={"value": 1, "source_tier": "TIER_2"},
        )
        assert ws.receive_json()["type"] == "hospital_updated"

        # READY cannot transition directly to DECLINED -> 409 conflict.
        bad_decl = client.post(
            f"/api/incidents/{inc_id}/hospital-response",
            json={"hospital_id": "H2", "status": "DECLINED"},
        )
        assert bad_decl.status_code == 409
        assert bad_decl.json()["error"]["code"] == "INVALID_PREALERT_TRANSITION"

        # Post-READY unavailability uses diversion -> promotes H3 and broadcasts WS event.
        client.post(
            "/api/hospitals/H2/diversion",
            json={"active": True, "reason": "Post-READY bay emergency (simulated)"},
        )
        div_evt = ws.receive_json()
        assert div_evt["type"] == "hospital_updated"
        assert div_evt["payload"]["diversion_active"] is True
        assert div_evt["payload"]["promoted"][0]["new_plan_a"] == "H3"
