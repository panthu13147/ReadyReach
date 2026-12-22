from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

from readyreach import EngineConfig

from ..errors import ApiError
from ..repositories.base import StateRepository
from ..settings import Settings, format_utc, parse_utc
from .matching_service import active_requirements_for_incident, evaluate_incident
from .prealert_service import build_handover_card
from .readiness_service import respond_to_confirmation, set_diversion, update_resource
from .routing_service import RouteProvider
from .ws_manager import WebSocketManager


def get_simulation_state_view(
    repo: StateRepository, route_provider: RouteProvider
) -> dict[str, Any]:
    with repo.lock:
        state = repo.get_sim_state()
        assert state is not None
        return {
            **state,
            "routing_provider": route_provider.provider_name,
            "routing_fallback_active": getattr(route_provider, "fallback_active", False),
            "active_incidents_count": len(repo.list_incidents()),
            "simulated": True,
            "watermark": "SIMULATED",
        }


def reset_to_scenario(
    repo: StateRepository,
    settings: Settings,
    config: EngineConfig,
    hospitals_doc: dict[str, Any],
    scenarios_doc: dict[str, Any],
    route_provider: RouteProvider,
    ws: WebSocketManager,
    scenario_id: str | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    chosen_id = scenario_id or settings.sim_default_scenario
    scenarios = scenarios_doc["scenarios"]
    if chosen_id not in scenarios:
        raise ApiError(
            404,
            "SCENARIO_NOT_FOUND",
            f"Unknown scenario '{chosen_id}'. Available: {sorted(scenarios)}",
        )
    scenario = scenarios[chosen_id]
    sim_start = parse_utc(scenario.get("sim_start_utc", settings.sim_start_utc))
    chosen_seed = int(seed if seed is not None else scenario.get("seed", settings.sim_default_seed))

    with repo.lock:
        repo.clear_all()
        repo.save_sim_state(
            {
                "scenario_id": chosen_id,
                "seed": chosen_seed,
                "sim_now": format_utc(sim_start),
                "traffic_scenario": scenario.get("default_traffic", "normal"),
                "flood_active": bool(scenario.get("default_flood_active", False)),
                "flood_polygon_ids": [],
                "offline_mode": False,
                "reporting_delay_minutes": 0,
            }
        )

        overrides = scenario.get("hospital_overrides") or {}
        for hospital in hospitals_doc["hospitals"]:
            hid = hospital["hospital_id"]
            repo.upsert_hospital(hospital)
            obs_map = dict(hospital.get("default_observations") or {})
            for res_id, ovr in (overrides.get(hid) or {}).items():
                obs_map[res_id] = ovr
            for res_id, obs in obs_map.items():
                observed_at = format_utc(
                    sim_start - timedelta(minutes=float(obs.get("age_minutes", 0)))
                )
                repo.upsert_observation(
                    hid,
                    res_id,
                    obs["value"],
                    obs["source_tier"],
                    obs["source"],
                    observed_at,
                )

        event = repo.append_event(
            event_id=f"RESET-{uuid4().hex[:10]}",
            sim_now=format_utc(sim_start),
            actor_role="SIM_OPERATOR",
            event_type="SIMULATION_RESET",
            summary=f"Reset to scenario '{chosen_id}' (seed={chosen_seed}, clock={format_utc(sim_start)})",
            payload={"scenario_id": chosen_id, "seed": chosen_seed},
        )
        state_view = get_simulation_state_view(repo, route_provider)
        hospitals_count = len(repo.list_hospitals())
        incidents_count = len(repo.list_incidents())

    if event is not None:
        ws.broadcast_sync(
            {
                "type": "sim_updated",
                "seq": event["seq"],
                "sim_now": event["sim_now"],
                "event_id": event["event_id"],
                "payload": state_view,
            }
        )
    return {
        "simulation_state": state_view,
        "hospitals_count": hospitals_count,
        "incidents_count": incidents_count,
        "message": f"Simulation reset to '{chosen_id}' at {state_view['sim_now']} (SIMULATED).",
    }


def create_incident_record(
    repo: StateRepository,
    config: EngineConfig,
    scenarios_doc: dict[str, Any],
    route_provider: RouteProvider,
    ws: WebSocketManager,
    pathway_id: str,
    origin_id: str = "ghatkopar_west_corridor",
    origin_location: dict[str, Any] | None = None,
    severity: str = "CRITICAL",
    intake_flags: dict[str, bool] | None = None,
    age_band: str = "55-64",
    synthetic_vitals: dict[str, Any] | None = None,
    last_known_well_minutes_ago: int | None = None,
    interventions_given: list[str] | None = None,
    actor_role: str = "DISPATCHER",
    incident_id: str | None = None,
    event_id: str | None = None,
) -> dict[str, Any]:
    if pathway_id not in config.pathways:
        raise ApiError(422, "UNKNOWN_PATHWAY", f"Unknown pathway_id '{pathway_id}'.")
    if origin_location is None and origin_id not in scenarios_doc["origins"]:
        raise ApiError(422, "UNKNOWN_ORIGIN", f"Unknown origin_id '{origin_id}'.")

    pathway = config.pathways[pathway_id]
    try:
        merged_flags = pathway.enabled_flags(intake_flags)
    except (ValueError, TypeError) as exc:
        raise ApiError(422, "INVALID_INTAKE_FLAGS", str(exc)) from exc

    evt_id = event_id or f"EVT-{uuid4().hex[:12]}"
    with repo.lock:
        sim_state = repo.get_sim_state()
        assert sim_state is not None
        now_iso = sim_state["sim_now"]
        existing_count = len(repo.list_incidents())
        inc_id = incident_id or f"RR-{existing_count + 1:03d}"
        if repo.get_incident(inc_id) is not None and not repo.has_event(evt_id):
            inc_id = f"RR-{uuid4().hex[:6].upper()}"

        _, live_reqs = active_requirements_for_incident(config, pathway_id, merged_flags)
        card = build_handover_card(
            incident_id=inc_id,
            pathway_id=pathway_id,
            severity=severity,
            age_band=age_band,
            synthetic_vitals=synthetic_vitals or {},
            last_known_well_minutes_ago=last_known_well_minutes_ago,
            interventions_given=interventions_given or [],
            resources_to_prepare=[r for r in live_reqs if r != "diversion_active"],
            eta_interval=None,
        )
        incident = {
            "incident_id": inc_id,
            "pathway_id": pathway_id,
            "origin_id": origin_id,
            "origin_location": origin_location,
            "severity": severity,
            "intake_flags": merged_flags,
            "handover_card": card,
            "created_at": now_iso,
            "selected_destination_id": None,
        }
        repo.upsert_incident(incident)
        rec = evaluate_incident(repo, config, route_provider, scenarios_doc, inc_id)
        if rec["plan_a"] is not None:
            hid_a = rec["plan_a"]["hospital_id"]
            card["eta_interval"] = rec["routes"][hid_a]["eta_interval"]
            incident["handover_card"] = card
            repo.upsert_incident(incident)

        event = repo.append_event(
            event_id=evt_id,
            sim_now=now_iso,
            actor_role=actor_role,
            event_type="INCIDENT_CREATED",
            summary=f"Created synthetic {pathway_id} incident {inc_id} (Plan A: "
            f"{rec['plan_a']['hospital_id'] if rec['plan_a'] else 'NONE'})",
            incident_id=inc_id,
            payload={"pathway_id": pathway_id, "origin_id": origin_id, "intake_flags": merged_flags},
        )

    if event is not None:
        ws.broadcast_sync(
            {
                "type": "incident_updated",
                "seq": event["seq"],
                "sim_now": now_iso,
                "event_id": evt_id,
                "payload": {"incident_id": inc_id},
            }
        )
    return {
        "incident": {
            "incident_id": incident["incident_id"],
            "pathway_id": incident["pathway_id"],
            "origin_id": incident["origin_id"],
            "severity": incident["severity"],
            "intake_flags": incident["intake_flags"],
            "created_at": incident["created_at"],
            "selected_destination_id": incident["selected_destination_id"],
            "plan_a_hospital_id": rec["plan_a"]["hospital_id"] if rec["plan_a"] else None,
            "plan_b_hospital_id": rec["plan_b"]["hospital_id"] if rec["plan_b"] else None,
            "plan_c_hospital_id": rec["plan_c"]["hospital_id"] if rec["plan_c"] else None,
            "manual_dispatcher_review_required": rec["manual_dispatcher_review_required"],
            "simulated": True,
        },
        "handover_card": card,
        "recommendation": rec,
    }


def apply_simulation_event(
    repo: StateRepository,
    config: EngineConfig,
    scenarios_doc: dict[str, Any],
    route_provider: RouteProvider,
    ws: WebSocketManager,
    event_type: str,
    payload: dict[str, Any],
    event_id: str | None = None,
) -> dict[str, Any]:
    evt_id = event_id or f"SIM-{uuid4().hex[:12]}"
    with repo.lock:
        if repo.has_event(evt_id):
            return {
                "applied": False,
                "event_id": evt_id,
                "simulation_state": get_simulation_state_view(repo, route_provider),
                "affected_incidents": [],
                "events_created": [],
                "details": {"duplicate": True},
            }

        state = repo.get_sim_state()
        assert state is not None
        now_iso = state["sim_now"]
        affected: list[str] = []
        created_events: list[dict[str, Any]] = []
        details: dict[str, Any] = {}

        if event_type == "SET_RESOURCE":
            res = update_resource(
                repo,
                config,
                route_provider,
                scenarios_doc,
                ws,
                hospital_id=payload["hospital_id"],
                resource_id=payload["resource_id"],
                value=payload["value"],
                source_tier=payload.get("source_tier", "TIER_2"),
                source=payload.get("source", "SIM_OPERATOR"),
                note=payload.get("note"),
                event_id=evt_id,
                actor_role="SIM_OPERATOR",
            )
            affected = res["reevaluated_incidents"]
            details = {"resource": res["resource"]}

        elif event_type == "SET_DIVERSION":
            res = set_diversion(
                repo,
                config,
                route_provider,
                scenarios_doc,
                ws,
                hospital_id=payload["hospital_id"],
                active=bool(payload["active"]),
                reason=payload.get("reason"),
                event_id=evt_id,
                actor_role="SIM_OPERATOR",
            )
            affected = [p["incident_id"] for p in res["promoted_incidents"]]
            details = {"promoted_incidents": res["promoted_incidents"]}

        elif event_type == "TRIGGER_NO_RESPONSE":
            inc_id = payload["incident_id"]
            hid = payload["hospital_id"]
            pending = [
                c
                for c in repo.list_confirmations_for_incident(inc_id)
                if c["hospital_id"] == hid and c["status"] == "PENDING"
            ]
            if pending:
                res = respond_to_confirmation(
                    repo,
                    config,
                    route_provider,
                    scenarios_doc,
                    ws,
                    hospital_id=hid,
                    request_id=pending[0]["request_id"],
                    outcome="NO_RESPONSE_TIMEOUT",
                    note=payload.get("note", "Simulated confirmation timeout — unverified."),
                    event_id=evt_id,
                )
                affected = res["reevaluated_incidents"]
                details = {"confirmation": res["confirmation"], "manual_phone_confirmation_required": True}
            else:
                # Keep stale-resource confirmation pings separate from patient handover pre-alerts:
                # record a TIMED_OUT confirmation request instead of fabricating a handover card.
                rec = evaluate_incident(repo, config, route_provider, scenarios_doc, inc_id)
                cand = next((c for c in rec["ranked_candidates"] if c["hospital_id"] == hid), None)
                stale_res = next(
                    (
                        r["key"]
                        for r in (cand["requirements"] if cand else [])
                        if r["state"] in {"STALE", "UNKNOWN"}
                    ),
                    None,
                )
                res_id = stale_res or (
                    "ct_scanner" if "ct_scanner" in config.resources else next(iter(config.resources))
                )
                conf = {
                    "request_id": f"CONF-{uuid4().hex[:8]}",
                    "incident_id": inc_id,
                    "hospital_id": hid,
                    "resource_id": res_id,
                    "status": "TIMED_OUT",
                    "requested_at": now_iso,
                    "responded_at": now_iso,
                    "note": payload.get(
                        "note",
                        "Simulated stale-resource confirmation timeout — unverified; "
                        "manual phone confirmation required.",
                    ),
                }
                repo.upsert_confirmation(conf)
                ev = repo.append_event(
                    event_id=evt_id,
                    sim_now=now_iso,
                    actor_role="SIM_OPERATOR",
                    event_type="CONFIRMATION_RESPONDED",
                    summary=f"{hid} confirmation for {res_id}: TIMED_OUT (no handover created)",
                    incident_id=inc_id,
                    hospital_id=hid,
                    payload={
                        "request_id": conf["request_id"],
                        "outcome": "NO_RESPONSE_TIMEOUT",
                        "resource_id": res_id,
                    },
                )
                if ev:
                    created_events.append(ev)
                affected = [inc_id]
                details = {
                    "confirmation": conf,
                    "handover_created": False,
                    "manual_phone_confirmation_required": True,
                }

        elif event_type == "TOGGLE_FLOOD":
            current_ids = list(state.get("flood_polygon_ids") or [])
            if "polygon_id" in payload:
                pid = str(payload["polygon_id"])
                available = {
                    p["polygon_id"] for p in route_provider.get_available_flood_polygons()
                }
                if pid not in available:
                    raise ApiError(
                        422,
                        "UNKNOWN_FLOOD_POLYGON",
                        f"Unknown flood polygon_id '{pid}'. Available: {sorted(available)}",
                    )
                want_active = payload.get("active")
                if want_active is None:
                    want_active = pid not in current_ids
                if want_active and pid not in current_ids:
                    current_ids.append(pid)
                elif not want_active and pid in current_ids:
                    current_ids.remove(pid)
                polygon_ids = current_ids
                flood_active = len(polygon_ids) > 0
            elif "polygon_ids" in payload:
                polygon_ids = list(dict.fromkeys(str(p) for p in payload["polygon_ids"]))
                flood_active = len(polygon_ids) > 0
            else:
                flood_active = bool(payload.get("active", not state["flood_active"]))
                if flood_active:
                    if current_ids:
                        polygon_ids = current_ids
                    else:
                        first_id = route_provider.get_available_flood_polygons()[0]["polygon_id"]
                        polygon_ids = [first_id]
                else:
                    polygon_ids = []

            state = {**state, "flood_active": flood_active, "flood_polygon_ids": polygon_ids}
            repo.save_sim_state(state)
            ev = repo.append_event(
                evt_id, now_iso, "SIM_OPERATOR", "FLOOD_TOGGLED",
                (
                    f"Active flood segments: {', '.join(polygon_ids)}"
                    if flood_active
                    else "All flood segments cleared"
                ),
                payload={"flood_active": flood_active, "polygon_ids": polygon_ids},
            )
            if ev:
                created_events.append(ev)
            affected = [inc["incident_id"] for inc in repo.list_incidents()]

        elif event_type == "SET_TRAFFIC":
            regime = payload.get("traffic_scenario")
            if regime not in scenarios_doc["traffic_regimes"]:
                raise ApiError(422, "INVALID_TRAFFIC_REGIME", f"Unknown traffic regime '{regime}'.")
            state = {**state, "traffic_scenario": regime}
            repo.save_sim_state(state)
            ev = repo.append_event(
                evt_id, now_iso, "SIM_OPERATOR", "TRAFFIC_UPDATED",
                f"Traffic scenario set to '{regime}'",
                payload={"traffic_scenario": regime},
            )
            if ev:
                created_events.append(ev)
            affected = [inc["incident_id"] for inc in repo.list_incidents()]

        elif event_type == "SET_OFFLINE":
            offline = bool(payload.get("offline", not state["offline_mode"]))
            state = {**state, "offline_mode": offline}
            repo.save_sim_state(state)
            ev = repo.append_event(
                evt_id, now_iso, "SIM_OPERATOR", "OFFLINE_TOGGLED",
                f"Simulated offline mode set to {offline}",
                payload={"offline_mode": offline},
            )
            if ev:
                created_events.append(ev)

        elif event_type == "SET_REPORTING_DELAY":
            delay = int(payload.get("minutes", 0))
            if delay < 0:
                raise ApiError(422, "INVALID_DELAY", "Reporting delay minutes must be >= 0.")
            state = {**state, "reporting_delay_minutes": delay}
            repo.save_sim_state(state)
            ev = repo.append_event(
                evt_id, now_iso, "SIM_OPERATOR", "REPORTING_DELAY_UPDATED",
                f"Reporting delay set to {delay} min",
                payload={"reporting_delay_minutes": delay},
            )
            if ev:
                created_events.append(ev)

        elif event_type == "ADVANCE_CLOCK":
            minutes = float(payload.get("minutes", 1))
            if minutes < 0:
                raise ApiError(422, "INVALID_CLOCK_STEP", "Clock advance minutes must be >= 0.")
            new_now = format_utc(parse_utc(state["sim_now"]) + timedelta(minutes=minutes))
            state = {**state, "sim_now": new_now}
            repo.save_sim_state(state)
            ev = repo.append_event(
                evt_id, new_now, "SIM_OPERATOR", "CLOCK_ADVANCED",
                f"Simulated clock advanced +{minutes:.0f} min to {new_now}",
                payload={"minutes": minutes, "sim_now": new_now},
            )
            if ev:
                created_events.append(ev)
            affected = [inc["incident_id"] for inc in repo.list_incidents()]
            now_iso = new_now

        elif event_type == "SPAWN_SECOND_INCIDENT":
            pathway_id = payload.get("pathway_id", "STROKE")
            origin_id = payload.get("origin_id", scenarios_doc["scenarios"][state["scenario_id"]]["default_origin_id"])
            res = create_incident_record(
                repo,
                config,
                scenarios_doc,
                route_provider,
                ws,
                pathway_id=pathway_id,
                origin_id=origin_id,
                severity=payload.get("severity", "CRITICAL"),
                intake_flags=payload.get("intake_flags", {}),
                age_band=payload.get("age_band", "45-54"),
                actor_role="SIM_OPERATOR",
                event_id=evt_id,
            )
            affected = [res["incident"]["incident_id"]]
            details = {"spawned_incident": res["incident"], "recommendation": res["recommendation"]}

        elif event_type == "SYNC_OFFLINE_QUEUE":
            queued = payload.get("events", [])
            applied_ids: list[str] = []
            deduped_ids: list[str] = []
            conflicts: list[dict[str, Any]] = []
            for item in queued:
                sub_id = item.get("event_id") or f"OFF-{uuid4().hex[:10]}"
                if repo.has_event(sub_id):
                    deduped_ids.append(sub_id)
                    continue
                sub_type = item.get("event_type", "")
                sub_payload = item.get("payload", {})
                base_obs_at = item.get("base_observed_at")
                # Never silently overwrite newer backend resource observations during sync.
                if base_obs_at and sub_type in {"SET_RESOURCE", "SET_DIVERSION"}:
                    hid = sub_payload.get("hospital_id")
                    rid = (
                        "diversion_active"
                        if sub_type == "SET_DIVERSION"
                        else sub_payload.get("resource_id")
                    )
                    if hid and rid:
                        existing_obs = repo.get_observations(hid).get(rid)
                        if existing_obs is not None and parse_utc(
                            existing_obs["observed_at"]
                        ) > parse_utc(base_obs_at):
                            conflicts.append(
                                {
                                    "event_id": sub_id,
                                    "event_type": sub_type,
                                    "code": "STALE_OFFLINE_CONFLICT",
                                    "message": (
                                        f"Skipped {sub_type} on {hid}.{rid}: backend has a newer "
                                        f"observation ({existing_obs['observed_at']} > {base_obs_at})."
                                    ),
                                }
                            )
                            continue
                try:
                    sub = apply_simulation_event(
                        repo,
                        config,
                        scenarios_doc,
                        route_provider,
                        ws,
                        sub_type,
                        sub_payload,
                        event_id=sub_id,
                    )
                    if sub["applied"]:
                        applied_ids.append(sub_id)
                    else:
                        deduped_ids.append(sub_id)
                except (ApiError, KeyError, ValueError) as exc:
                    err_code = exc.code if isinstance(exc, ApiError) else exc.__class__.__name__
                    err_msg = exc.message if isinstance(exc, ApiError) else str(exc)
                    conflicts.append(
                        {
                            "event_id": sub_id,
                            "event_type": sub_type,
                            "code": err_code,
                            "message": err_msg,
                        }
                    )
            ev = repo.append_event(
                evt_id, now_iso, "SIM_OPERATOR", "OFFLINE_QUEUE_SYNCED",
                (
                    f"Synced offline queue: {len(applied_ids)} applied, "
                    f"{len(deduped_ids)} deduplicated, {len(conflicts)} conflict(s)"
                ),
                payload={
                    "applied_ids": applied_ids,
                    "deduped_ids": deduped_ids,
                    "conflicts": conflicts,
                },
            )
            if ev:
                created_events.append(ev)
            details = {
                "applied_ids": applied_ids,
                "deduped_ids": deduped_ids,
                "conflicts": conflicts,
            }

        state_view = get_simulation_state_view(repo, route_provider)

    for ev in created_events:
        ws.broadcast_sync(
            {
                "type": "sim_updated",
                "seq": ev["seq"],
                "sim_now": ev["sim_now"],
                "event_id": ev["event_id"],
                "payload": state_view,
            }
        )
    return {
        "applied": True,
        "event_id": evt_id,
        "simulation_state": state_view,
        "affected_incidents": affected,
        "events_created": created_events,
        "details": details,
    }
