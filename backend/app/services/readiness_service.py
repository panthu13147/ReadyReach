from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

from readyreach import EngineConfig

from ..errors import ApiError
from ..repositories.base import StateRepository
from ..schemas.common import ACCEPTANCE_NON_RESERVATION_NOTICE
from ..settings import format_utc, parse_utc
from .config_validator import validate_resource_value
from .matching_service import build_ledger, evaluate_incident
from .routing_service import RouteProvider
from .ws_manager import WebSocketManager


def build_hospital_view(
    repo: StateRepository,
    config: EngineConfig,
    hospital_id: str,
    include_events: bool = False,
) -> dict[str, Any]:
    with repo.lock:
        row = repo.get_hospital(hospital_id)
        if row is None:
            raise ApiError(404, "HOSPITAL_NOT_FOUND", f"Unknown hospital '{hospital_id}'.")
        sim_state = repo.get_sim_state()
        assert sim_state is not None
        now = parse_utc(sim_state["sim_now"])
        obs_map = repo.get_observations(hospital_id)
        ledger = build_ledger(repo)

        resources: list[dict[str, Any]] = []
        for resource_id, definition in config.resources.items():
            obs = obs_map.get(resource_id)
            uncommitted: int | None = None
            queue_minutes = 0.0
            active_inbound = len(ledger.active_for_hospital(hospital_id))
            if obs is None:
                resources.append(
                    {
                        "resource_id": resource_id,
                        "value_type": definition.value_type,
                        "kind": definition.kind,
                        "description": definition.description,
                        "value": None,
                        "source_tier": None,
                        "source": None,
                        "observed_at": None,
                        "age_minutes": None,
                        "ttl_minutes": definition.default_ttl_minutes,
                        "freshness_state": "UNKNOWN",
                        "uncommitted_count": None,
                        "active_inbound_count": active_inbound,
                        "serial_queue_minutes": 0.0,
                        "available_boolean_value": (
                            definition.available_boolean_value
                            if definition.value_type == "boolean"
                            else None
                        ),
                    }
                )
                continue

            observed_dt = parse_utc(obs["observed_at"])
            age = round(max(0.0, (now - observed_dt).total_seconds() / 60.0), 2)
            stale = age > definition.default_ttl_minutes
            state = "STALE" if stale else "VERIFIED"
            val = obs["value"]
            if definition.kind == "flag":
                if not stale and val != definition.available_boolean_value:
                    state = "UNAVAILABLE"
            elif definition.kind == "consumable":
                demand = ledger.consumable_demand_since(hospital_id, resource_id, observed_dt)
                uncommitted = int(val) - demand
                if not stale and uncommitted <= 0:
                    state = "UNAVAILABLE"
            elif definition.kind == "serial":
                servers = int(val)
                if not stale and servers <= 0:
                    state = "UNAVAILABLE"
                elif servers > 0:
                    workload = ledger.serial_workload_since(
                        hospital_id, resource_id, observed_dt, definition.default_service_minutes
                    )
                    queue_minutes = round(workload / servers, 2)

            resources.append(
                {
                    "resource_id": resource_id,
                    "value_type": definition.value_type,
                    "kind": definition.kind,
                    "description": definition.description,
                    "value": val,
                    "source_tier": obs["source_tier"],
                    "source": obs["source"],
                    "observed_at": obs["observed_at"],
                    "age_minutes": age,
                    "ttl_minutes": definition.default_ttl_minutes,
                    "freshness_state": state,
                    "uncommitted_count": uncommitted,
                    "active_inbound_count": active_inbound,
                    "serial_queue_minutes": queue_minutes,
                    "available_boolean_value": (
                        definition.available_boolean_value
                        if definition.value_type == "boolean"
                        else None
                    ),
                }
            )

        prealerts = [
            {**pa, "notice": ACCEPTANCE_NON_RESERVATION_NOTICE}
            for pa in repo.list_prealerts_for_hospital(hospital_id)
        ]
        confirmations = repo.list_confirmations_for_hospital(hospital_id)
        return {
            "hospital_id": row["hospital_id"],
            "display_name": row["display_name"],
            "synthetic": True,
            "simulated": True,
            "static_registry_tier": row["static_registry_tier"],
            "location": row["location"],
            "static_capabilities": row["static_capabilities"],
            "prep_minutes_by_pathway": row["prep_minutes_by_pathway"],
            "resources": resources,
            "pending_confirmations": confirmations,
            "incoming_prealerts": prealerts,
            "handover_history": row.get("handover_history", {}),
            "recent_events": repo.list_events(hospital_id=hospital_id, limit=25)
            if include_events
            else [],
        }


def update_resource(
    repo: StateRepository,
    config: EngineConfig,
    route_provider: RouteProvider,
    scenarios_doc: dict[str, Any],
    ws: WebSocketManager,
    hospital_id: str,
    resource_id: str,
    value: bool | int,
    source_tier: str,
    source: str,
    note: str | None = None,
    event_id: str | None = None,
    actor_role: str | None = None,
) -> dict[str, Any]:
    evt_id = event_id or f"EVT-{uuid4().hex[:12]}"
    with repo.lock:
        if repo.get_hospital(hospital_id) is None:
            raise ApiError(404, "HOSPITAL_NOT_FOUND", f"Unknown hospital '{hospital_id}'.")
        try:
            clean_val = validate_resource_value(resource_id, value, config)
        except ValueError as exc:
            raise ApiError(
                422,
                "INVALID_RESOURCE_VALUE",
                str(exc),
                {"resource_id": resource_id},
            ) from exc

        sim_state = repo.get_sim_state()
        assert sim_state is not None
        if repo.has_event(evt_id):
            hview = build_hospital_view(repo, config, hospital_id)
            res_view = next(r for r in hview["resources"] if r["resource_id"] == resource_id)
            return {
                "applied": False,
                "event_id": evt_id,
                "hospital_id": hospital_id,
                "resource": res_view,
                "reevaluated_incidents": [],
                "simulated": True,
            }

        before = {
            inc["incident_id"]: evaluate_incident(
                repo, config, route_provider, scenarios_doc, inc["incident_id"]
            )
            for inc in repo.list_incidents()
        }

        now = parse_utc(sim_state["sim_now"])
        delay = int(sim_state.get("reporting_delay_minutes", 0))
        observed_at = format_utc(now - timedelta(minutes=delay))
        repo.upsert_observation(hospital_id, resource_id, clean_val, source_tier, source, observed_at)

        event = repo.append_event(
            event_id=evt_id,
            sim_now=sim_state["sim_now"],
            actor_role=actor_role or f"HOSPITAL_{hospital_id}",
            event_type="RESOURCE_UPDATED",
            summary=f"{hospital_id} updated {resource_id}={clean_val} ({source_tier})"
            + (f" — {note}" if note else ""),
            hospital_id=hospital_id,
            payload={
                "resource_id": resource_id,
                "value": clean_val,
                "source_tier": source_tier,
                "source": source,
                "observed_at": observed_at,
                "note": note,
            },
        )

        reevaluated: list[str] = []
        for inc_id, prev_rec in before.items():
            new_rec = evaluate_incident(repo, config, route_provider, scenarios_doc, inc_id)
            reevaluated.append(inc_id)
            prev_a = prev_rec["plan_a"]["hospital_id"] if prev_rec["plan_a"] else None
            prev_b = prev_rec["plan_b"]["hospital_id"] if prev_rec["plan_b"] else None
            new_a = new_rec["plan_a"]["hospital_id"] if new_rec["plan_a"] else None
            new_b = new_rec["plan_b"]["hospital_id"] if new_rec["plan_b"] else None
            if prev_a == hospital_id and new_a == prev_b and new_a is not None:
                inc_row = repo.get_incident(inc_id)
                if inc_row is not None and repo.get_prealert(inc_id, new_a) is None:
                    repo.upsert_prealert(
                        {
                            "incident_id": inc_id,
                            "hospital_id": new_a,
                            "status": "SENT",
                            "updated_at": sim_state["sim_now"],
                            "preparation_started_at": None,
                            "initial_remaining_minutes": None,
                            "confirmed_remaining_minutes": None,
                            "handover_card": dict(inc_row["handover_card"]),
                        }
                    )
                repo.append_event(
                    event_id=f"PROMO-{uuid4().hex[:10]}",
                    sim_now=sim_state["sim_now"],
                    actor_role="SYSTEM",
                    event_type="PLAN_B_PROMOTED",
                    summary=(
                        f"Promoted Plan B ({new_a}) to Plan A for {inc_id} after "
                        f"{hospital_id} updated {resource_id}={clean_val}; handover card preserved."
                    ),
                    incident_id=inc_id,
                    hospital_id=new_a,
                    payload={
                        "previous_plan_a": hospital_id,
                        "new_plan_a": new_a,
                        "new_plan_b": new_b,
                        "reason": f"{resource_id}={clean_val}",
                    },
                )

        hview = build_hospital_view(repo, config, hospital_id)
        res_view = next(r for r in hview["resources"] if r["resource_id"] == resource_id)

    if event is not None:
        ws.broadcast_sync(
            {
                "type": "hospital_updated",
                "seq": event["seq"],
                "sim_now": event["sim_now"],
                "event_id": evt_id,
                "payload": {"hospital_id": hospital_id, "resource_id": resource_id, "value": clean_val},
            }
        )
    return {
        "applied": True,
        "event_id": evt_id,
        "hospital_id": hospital_id,
        "resource": res_view,
        "reevaluated_incidents": reevaluated,
        "simulated": True,
    }


def set_diversion(
    repo: StateRepository,
    config: EngineConfig,
    route_provider: RouteProvider,
    scenarios_doc: dict[str, Any],
    ws: WebSocketManager,
    hospital_id: str,
    active: bool,
    reason: str | None = None,
    source_tier: str = "TIER_2",
    source: str = "SIMULATED_HOSPITAL_PORTAL",
    event_id: str | None = None,
    actor_role: str | None = None,
) -> dict[str, Any]:
    evt_id = event_id or f"EVT-{uuid4().hex[:12]}"
    with repo.lock:
        if repo.get_hospital(hospital_id) is None:
            raise ApiError(404, "HOSPITAL_NOT_FOUND", f"Unknown hospital '{hospital_id}'.")
        if repo.has_event(evt_id):
            return {
                "applied": False,
                "event_id": evt_id,
                "hospital_id": hospital_id,
                "diversion_active": active,
                "promoted_incidents": [],
                "simulated": True,
            }

        before = {
            inc["incident_id"]: evaluate_incident(
                repo, config, route_provider, scenarios_doc, inc["incident_id"]
            )
            for inc in repo.list_incidents()
        }

        sim_state = repo.get_sim_state()
        assert sim_state is not None
        now = parse_utc(sim_state["sim_now"])
        delay = int(sim_state.get("reporting_delay_minutes", 0))
        observed_at = format_utc(now - timedelta(minutes=delay))
        repo.upsert_observation(
            hospital_id, "diversion_active", bool(active), source_tier, source, observed_at
        )

        # If diverting, cancel active inbound commitments at this hospital for matching cleanliness.
        if active:
            for item in repo.list_commitments():
                if item["hospital_id"] == hospital_id and item["status"].upper() in {
                    "ACKNOWLEDGED",
                    "ACCEPTED",
                    "PREPARING",
                }:
                    repo.upsert_commitment({**item, "status": "CANCELLED"})

        promoted: list[dict[str, Any]] = []
        for inc_id, prev_rec in before.items():
            new_rec = evaluate_incident(repo, config, route_provider, scenarios_doc, inc_id)
            prev_a = prev_rec["plan_a"]["hospital_id"] if prev_rec["plan_a"] else None
            prev_b = prev_rec["plan_b"]["hospital_id"] if prev_rec["plan_b"] else None
            new_a = new_rec["plan_a"]["hospital_id"] if new_rec["plan_a"] else None
            new_b = new_rec["plan_b"]["hospital_id"] if new_rec["plan_b"] else None
            if prev_a != new_a or prev_b != new_b:
                was_promoted = prev_a == hospital_id and new_a == prev_b
                promoted.append(
                    {
                        "incident_id": inc_id,
                        "previous_plan_a": prev_a,
                        "previous_plan_b": prev_b,
                        "new_plan_a": new_a,
                        "new_plan_b": new_b,
                        "promoted_from_plan_b": was_promoted,
                        "handover_card_preserved": True,
                    }
                )
                if was_promoted and new_a is not None:
                    inc_row = repo.get_incident(inc_id)
                    if inc_row is not None and repo.get_prealert(inc_id, new_a) is None:
                        repo.upsert_prealert(
                            {
                                "incident_id": inc_id,
                                "hospital_id": new_a,
                                "status": "SENT",
                                "updated_at": sim_state["sim_now"],
                                "preparation_started_at": None,
                                "initial_remaining_minutes": None,
                                "confirmed_remaining_minutes": None,
                                "handover_card": dict(inc_row["handover_card"]),
                            }
                        )
                    repo.append_event(
                        event_id=f"PROMO-{uuid4().hex[:10]}",
                        sim_now=sim_state["sim_now"],
                        actor_role="SYSTEM",
                        event_type="PLAN_B_PROMOTED",
                        summary=(
                            f"Promoted Plan B ({new_a}) to Plan A for {inc_id} after "
                            f"{hospital_id} activated diversion"
                            + (f" ({reason})" if reason else "")
                            + "; handover card transferred intact."
                        ),
                        incident_id=inc_id,
                        hospital_id=new_a,
                        payload={
                            "previous_plan_a": hospital_id,
                            "new_plan_a": new_a,
                            "new_plan_b": new_b,
                            "reason": reason or "diversion_active=True",
                        },
                    )

        event = repo.append_event(
            event_id=evt_id,
            sim_now=sim_state["sim_now"],
            actor_role=actor_role or f"HOSPITAL_{hospital_id}",
            event_type="DIVERSION_UPDATED",
            summary=(
                f"{hospital_id} diversion set to {active}"
                + (f" — {reason}" if reason else "")
            ),
            hospital_id=hospital_id,
            payload={"active": active, "reason": reason, "promoted_incidents": promoted},
        )

    if event is not None:
        ws.broadcast_sync(
            {
                "type": "hospital_updated",
                "seq": event["seq"],
                "sim_now": event["sim_now"],
                "event_id": evt_id,
                "payload": {"hospital_id": hospital_id, "diversion_active": active, "promoted": promoted},
            }
        )
    return {
        "applied": True,
        "event_id": evt_id,
        "hospital_id": hospital_id,
        "diversion_active": active,
        "promoted_incidents": promoted,
        "simulated": True,
    }


def respond_to_confirmation(
    repo: StateRepository,
    config: EngineConfig,
    route_provider: RouteProvider,
    scenarios_doc: dict[str, Any],
    ws: WebSocketManager,
    hospital_id: str,
    request_id: str,
    outcome: str,
    value: bool | int | None = None,
    note: str | None = None,
    source_tier: str = "TIER_2",
    source: str = "SIMULATED_HOSPITAL_PORTAL",
    event_id: str | None = None,
) -> dict[str, Any]:
    evt_id = event_id or f"EVT-{uuid4().hex[:12]}"
    with repo.lock:
        conf = repo.get_confirmation(request_id)
        if conf is None or conf["hospital_id"] != hospital_id:
            raise ApiError(
                404,
                "CONFIRMATION_NOT_FOUND",
                f"Confirmation request '{request_id}' not found for hospital '{hospital_id}'.",
            )
        if repo.has_event(evt_id):
            return {
                "applied": False,
                "event_id": evt_id,
                "confirmation": conf,
                "updated_resource": None,
                "reevaluated_incidents": [],
                "manual_phone_confirmation_required": conf["status"] == "TIMED_OUT",
                "simulated": True,
            }

        sim_state = repo.get_sim_state()
        assert sim_state is not None
        now_iso = sim_state["sim_now"]
        resource_id = conf["resource_id"]
        definition = config.resources[resource_id]
        updated_res: dict[str, Any] | None = None
        manual_phone = False

        if outcome == "CONFIRM_AVAILABLE":
            default_val: bool | int = (
                definition.available_boolean_value if definition.value_type == "boolean" else 1
            )
            chosen_val = default_val if value is None else validate_resource_value(resource_id, value, config)
            repo.upsert_observation(hospital_id, resource_id, chosen_val, source_tier, source, now_iso)
            conf_status = "CONFIRMED"
        elif outcome == "REPORT_UNAVAILABLE":
            unavail_val: bool | int = (
                (not definition.available_boolean_value) if definition.value_type == "boolean" else 0
            )
            repo.upsert_observation(hospital_id, resource_id, unavail_val, source_tier, source, now_iso)
            conf_status = "UNAVAILABLE"
        else:
            # NO_RESPONSE_TIMEOUT: preserve stale observation; never assume available.
            # Never fabricate a handover card when none exists, and never overwrite READY/DECLINED.
            conf_status = "TIMED_OUT"
            manual_phone = True
            existing_pa = repo.get_prealert(conf["incident_id"], hospital_id)
            if existing_pa is not None and existing_pa["status"].upper() not in {
                "READY",
                "DECLINED",
                "TIMED_OUT",
            }:
                repo.upsert_prealert({**existing_pa, "status": "TIMED_OUT", "updated_at": now_iso})

        updated_conf = {**conf, "status": conf_status, "responded_at": now_iso, "note": note}
        repo.upsert_confirmation(updated_conf)

        event = repo.append_event(
            event_id=evt_id,
            sim_now=now_iso,
            actor_role=f"HOSPITAL_{hospital_id}",
            event_type="CONFIRMATION_RESPONDED",
            summary=f"{hospital_id} confirmation for {resource_id}: {conf_status}",
            incident_id=conf["incident_id"],
            hospital_id=hospital_id,
            payload={"request_id": request_id, "outcome": outcome, "resource_id": resource_id, "note": note},
        )

        reevaluated = [inc["incident_id"] for inc in repo.list_incidents()]
        for inc_id in reevaluated:
            evaluate_incident(repo, config, route_provider, scenarios_doc, inc_id)

        if outcome in {"CONFIRM_AVAILABLE", "REPORT_UNAVAILABLE"}:
            hview = build_hospital_view(repo, config, hospital_id)
            updated_res = next(r for r in hview["resources"] if r["resource_id"] == resource_id)

    if event is not None:
        ws.broadcast_sync(
            {
                "type": "confirmation_updated",
                "seq": event["seq"],
                "sim_now": now_iso,
                "event_id": evt_id,
                "payload": updated_conf,
            }
        )
    return {
        "applied": True,
        "event_id": evt_id,
        "confirmation": updated_conf,
        "updated_resource": updated_res,
        "reevaluated_incidents": reevaluated,
        "manual_phone_confirmation_required": manual_phone,
        "simulated": True,
    }
