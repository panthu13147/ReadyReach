from __future__ import annotations

from typing import Any
from uuid import uuid4

from readyreach import EngineConfig

from ..errors import ApiError
from ..repositories.base import StateRepository
from ..schemas.common import ACCEPTANCE_NON_RESERVATION_NOTICE
from .matching_service import active_requirements_for_incident, evaluate_incident
from .routing_service import RouteProvider
from .ws_manager import WebSocketManager

ALLOWED_PREALERT_TRANSITIONS: dict[str, set[str]] = {
    "NONE": {"RECEIVED", "ACCEPTED", "PREPARING", "READY", "DECLINED", "TIMED_OUT"},
    "SENT": {"RECEIVED", "ACCEPTED", "PREPARING", "READY", "DECLINED", "TIMED_OUT"},
    "RECEIVED": {"RECEIVED", "ACCEPTED", "PREPARING", "READY", "DECLINED", "TIMED_OUT"},
    "ACCEPTED": {"ACCEPTED", "PREPARING", "READY", "DECLINED", "TIMED_OUT"},
    "PREPARING": {"PREPARING", "READY", "DECLINED", "TIMED_OUT"},
    # READY cannot transition directly to DECLINED or regress; use diversion or resource outage.
    "READY": {"READY"},
    # DECLINED and TIMED_OUT are terminal for that pre-alert; retrying requires a distinct resend.
    "DECLINED": {"DECLINED"},
    "TIMED_OUT": {"TIMED_OUT"},
}


def build_handover_card(
    incident_id: str,
    pathway_id: str,
    severity: str,
    age_band: str,
    synthetic_vitals: dict[str, Any],
    last_known_well_minutes_ago: int | None,
    interventions_given: list[str],
    resources_to_prepare: list[str],
    eta_interval: dict[str, Any] | None,
) -> dict[str, Any]:
    """Minimal pseudonymous synthetic handover card — no real PII."""
    return {
        "case_id": incident_id,
        "age_band": age_band,
        "pathway_id": pathway_id,
        "severity": severity,
        "synthetic_vitals": synthetic_vitals,
        "last_known_well_minutes_ago": last_known_well_minutes_ago,
        "interventions_given": interventions_given,
        "resources_to_prepare": resources_to_prepare,
        "eta_interval": eta_interval,
        "simulated": True,
        "notice": ACCEPTANCE_NON_RESERVATION_NOTICE,
    }


def _derive_commitment_demands(
    config: EngineConfig,
    pathway_id: str,
    intake_flags: dict[str, bool],
) -> tuple[dict[str, int], dict[str, float]]:
    _, live_keys = active_requirements_for_incident(config, pathway_id, intake_flags)
    consumables: dict[str, int] = {}
    serials: dict[str, float] = {}
    for res_id in live_keys:
        definition = config.resources[res_id]
        if definition.kind == "consumable":
            consumables[res_id] = 1
        elif definition.kind == "serial":
            serials[res_id] = definition.default_service_minutes
    return consumables, serials


def create_prealert(
    repo: StateRepository,
    config: EngineConfig,
    route_provider: RouteProvider,
    scenarios_doc: dict[str, Any],
    ws: WebSocketManager,
    incident_id: str,
    hospital_id: str,
    send_confirmation_if_stale: bool = True,
    actor_role: str = "DISPATCHER",
    event_id: str | None = None,
) -> dict[str, Any]:
    evt_id = event_id or f"EVT-{uuid4().hex[:12]}"
    with repo.lock:
        incident = repo.get_incident(incident_id)
        if incident is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"Unknown incident '{incident_id}'.")
        if repo.get_hospital(hospital_id) is None:
            raise ApiError(404, "HOSPITAL_NOT_FOUND", f"Unknown hospital '{hospital_id}'.")
        sim_state = repo.get_sim_state()
        assert sim_state is not None
        now_iso = sim_state["sim_now"]

        if repo.has_event(evt_id):
            existing = repo.get_prealert(incident_id, hospital_id)
            return {
                "applied": False,
                "event_id": evt_id,
                "prealert": {**(existing or {}), "notice": ACCEPTANCE_NON_RESERVATION_NOTICE},
                "confirmation_requests": repo.list_confirmations_for_incident(incident_id),
                "timeline_event": None,
                "notice": ACCEPTANCE_NON_RESERVATION_NOTICE,
            }

        rec = evaluate_incident(repo, config, route_provider, scenarios_doc, incident_id)
        card = dict(incident["handover_card"])
        if hospital_id in rec["routes"]:
            card["eta_interval"] = rec["routes"][hospital_id]["eta_interval"]

        prev_pa = repo.get_prealert(incident_id, hospital_id)
        prev_status = prev_pa["status"].upper() if prev_pa else None
        prealert = {
            "incident_id": incident_id,
            "hospital_id": hospital_id,
            "status": "SENT",
            "updated_at": now_iso,
            "preparation_started_at": None,
            "initial_remaining_minutes": None,
            "confirmed_remaining_minutes": None,
            "handover_card": card,
        }
        repo.upsert_prealert(prealert)

        confirmations_created: list[dict[str, Any]] = []
        if send_confirmation_if_stale:
            cand = next(
                (c for c in rec["ranked_candidates"] if c["hospital_id"] == hospital_id), None
            )
            if cand is not None:
                existing_confs = {
                    (c["hospital_id"], c["resource_id"]): c
                    for c in repo.list_confirmations_for_incident(incident_id)
                    if c["status"] == "PENDING"
                }
                for req in cand["requirements"]:
                    if req["state"] in {"STALE", "UNKNOWN"} and (
                        hospital_id,
                        req["key"],
                    ) not in existing_confs:
                        conf = {
                            "request_id": f"CONF-{uuid4().hex[:8]}",
                            "incident_id": incident_id,
                            "hospital_id": hospital_id,
                            "resource_id": req["key"],
                            "status": "PENDING",
                            "requested_at": now_iso,
                            "responded_at": None,
                            "note": "One-tap freshness confirmation requested (simulated).",
                        }
                        repo.upsert_confirmation(conf)
                        confirmations_created.append(conf)

        resend_suffix = (
            f" (new attempt after {prev_status})"
            if prev_status in {"DECLINED", "TIMED_OUT"}
            else ""
        )
        event = repo.append_event(
            event_id=evt_id,
            sim_now=now_iso,
            actor_role=actor_role,
            event_type="PREALERT_SENT",
            summary=f"Pre-alert sent to {hospital_id} for {incident_id}{resend_suffix}"
            + (
                f" (+{len(confirmations_created)} stale-resource ping(s))"
                if confirmations_created
                else ""
            ),
            incident_id=incident_id,
            hospital_id=hospital_id,
            payload={
                "confirmations_created": [c["request_id"] for c in confirmations_created],
                "previous_status": prev_status,
                "is_resend": prev_status in {"DECLINED", "TIMED_OUT"},
            },
        )

    if event is not None:
        ws.broadcast_sync(
            {
                "type": "prealert_updated",
                "seq": event["seq"],
                "sim_now": now_iso,
                "event_id": evt_id,
                "payload": {"incident_id": incident_id, "hospital_id": hospital_id, "status": "SENT"},
            }
        )
    return {
        "applied": True,
        "event_id": evt_id,
        "prealert": {**prealert, "notice": ACCEPTANCE_NON_RESERVATION_NOTICE},
        "confirmation_requests": confirmations_created,
        "timeline_event": event,
        "notice": ACCEPTANCE_NON_RESERVATION_NOTICE,
    }


def record_hospital_response(
    repo: StateRepository,
    config: EngineConfig,
    route_provider: RouteProvider,
    scenarios_doc: dict[str, Any],
    ws: WebSocketManager,
    incident_id: str,
    hospital_id: str,
    status: str,
    confirmed_remaining_minutes: float | None = None,
    note: str | None = None,
    actor_role: str | None = None,
    event_id: str | None = None,
) -> dict[str, Any]:
    evt_id = event_id or f"EVT-{uuid4().hex[:12]}"
    with repo.lock:
        incident = repo.get_incident(incident_id)
        if incident is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"Unknown incident '{incident_id}'.")
        hospital = repo.get_hospital(hospital_id)
        if hospital is None:
            raise ApiError(404, "HOSPITAL_NOT_FOUND", f"Unknown hospital '{hospital_id}'.")
        sim_state = repo.get_sim_state()
        assert sim_state is not None
        now_iso = sim_state["sim_now"]

        if repo.has_event(evt_id):
            existing = repo.get_prealert(incident_id, hospital_id)
            rec = evaluate_incident(repo, config, route_provider, scenarios_doc, incident_id)
            return {
                "applied": False,
                "event_id": evt_id,
                "prealert": {**(existing or {}), "notice": ACCEPTANCE_NON_RESERVATION_NOTICE},
                "commitment_status": None,
                "promoted_plan_change": None,
                "recommendation": rec,
                "notice": ACCEPTANCE_NON_RESERVATION_NOTICE,
            }

        prev_rec = evaluate_incident(repo, config, route_provider, scenarios_doc, incident_id)
        prev_pa = repo.get_prealert(incident_id, hospital_id)
        current_status = (prev_pa["status"].upper() if prev_pa else "NONE")
        target_status = status.upper()
        if target_status not in ALLOWED_PREALERT_TRANSITIONS.get(current_status, set()):
            if current_status == "READY":
                msg = (
                    f"Case {incident_id} at {hospital_id} is READY and cannot transition directly "
                    f"to {target_status}. Trigger hospital diversion or report a required resource "
                    "unavailable to re-evaluate and promote the next backup."
                )
            elif current_status in {"DECLINED", "TIMED_OUT"}:
                msg = (
                    f"Pre-alert for {incident_id} at {hospital_id} is {current_status} (terminal) "
                    f"and cannot transition directly to {target_status}. Send a new pre-alert "
                    "from the Dispatcher Console to start a fresh attempt."
                )
            else:
                msg = (
                    f"Invalid pre-alert transition from {current_status} to {target_status} "
                    f"for {incident_id} at {hospital_id}."
                )
            raise ApiError(
                409,
                "INVALID_PREALERT_TRANSITION",
                msg,
                {"from_status": current_status, "to_status": target_status},
            )
        card = (
            dict(prev_pa["handover_card"])
            if prev_pa is not None
            else dict(incident["handover_card"])
        )

        pathway = config.pathways[incident["pathway_id"]]
        base_prep = float(
            hospital["prep_minutes_by_pathway"].get(
                incident["pathway_id"], pathway.prep_minutes_default
            )
        )

        prep_started_at = prev_pa.get("preparation_started_at") if prev_pa else None
        initial_remaining = prev_pa.get("initial_remaining_minutes") if prev_pa else None
        confirmed_remaining = confirmed_remaining_minutes

        if status == "PREPARING":
            if prep_started_at is None:
                prep_started_at = now_iso
                initial_remaining = base_prep
        elif status == "READY":
            confirmed_remaining = 0.0
        elif status in {"RECEIVED", "ACCEPTED", "DECLINED", "TIMED_OUT"}:
            # RECEIVED and ACCEPTED never reduce remaining preparation time.
            prep_started_at = None
            initial_remaining = None
            confirmed_remaining = None

        prealert = {
            "incident_id": incident_id,
            "hospital_id": hospital_id,
            "status": status,
            "updated_at": now_iso,
            "preparation_started_at": prep_started_at,
            "initial_remaining_minutes": initial_remaining,
            "confirmed_remaining_minutes": confirmed_remaining,
            "handover_card": card,
        }
        repo.upsert_prealert(prealert)

        # Keep InboundLedger synchronized with hospital acknowledgement lifecycle.
        commitment_id = f"CMT-{incident_id}-{hospital_id}"
        commitment_status: str | None = None
        consumables, serials = _derive_commitment_demands(
            config, incident["pathway_id"], incident.get("intake_flags", {})
        )
        if status in {"ACCEPTED", "PREPARING", "READY"}:
            commitment_status = "PREPARING" if status in {"PREPARING", "READY"} else "ACCEPTED"
            existing_cmt = next(
                (c for c in repo.list_commitments() if c["event_id"] == commitment_id), None
            )
            repo.upsert_commitment(
                {
                    "event_id": commitment_id,
                    "incident_id": incident_id,
                    "hospital_id": hospital_id,
                    "created_at": existing_cmt["created_at"] if existing_cmt else now_iso,
                    "status": commitment_status,
                    "consumable_demands": consumables,
                    "serial_service_minutes": serials,
                }
            )
        elif status in {"DECLINED", "TIMED_OUT"}:
            commitment_status = "CANCELLED" if status == "DECLINED" else "EXPIRED"
            existing_cmt = next(
                (c for c in repo.list_commitments() if c["event_id"] == commitment_id), None
            )
            if existing_cmt is not None:
                repo.upsert_commitment({**existing_cmt, "status": commitment_status})

        new_rec = evaluate_incident(repo, config, route_provider, scenarios_doc, incident_id)
        prev_a = prev_rec["plan_a"]["hospital_id"] if prev_rec["plan_a"] else None
        prev_b = prev_rec["plan_b"]["hospital_id"] if prev_rec["plan_b"] else None
        new_a = new_rec["plan_a"]["hospital_id"] if new_rec["plan_a"] else None
        new_b = new_rec["plan_b"]["hospital_id"] if new_rec["plan_b"] else None
        promoted_change: dict[str, Any] | None = None
        if prev_a != new_a or prev_b != new_b:
            promoted_change = {
                "previous_plan_a": prev_a,
                "previous_plan_b": prev_b,
                "new_plan_a": new_a,
                "new_plan_b": new_b,
                "promoted_from_plan_b": prev_a == hospital_id and new_a == prev_b,
                "handover_card_preserved": True,
            }
            if (
                promoted_change["promoted_from_plan_b"]
                and new_a is not None
                and repo.get_prealert(incident_id, new_a) is None
            ):
                # Preserve exact handover card when Plan B is promoted to Plan A.
                repo.upsert_prealert(
                    {
                        "incident_id": incident_id,
                        "hospital_id": new_a,
                        "status": "SENT",
                        "updated_at": now_iso,
                        "preparation_started_at": None,
                        "initial_remaining_minutes": None,
                        "confirmed_remaining_minutes": None,
                        "handover_card": card,
                    }
                )
                repo.append_event(
                    event_id=f"PROMO-{uuid4().hex[:10]}",
                    sim_now=now_iso,
                    actor_role="SYSTEM",
                    event_type="PLAN_B_PROMOTED",
                    summary=(
                        f"Promoted Plan B ({new_a}) to Plan A for {incident_id} after "
                        f"{hospital_id} responded {status}; handover card transferred intact."
                    ),
                    incident_id=incident_id,
                    hospital_id=new_a,
                    payload={
                        "previous_plan_a": hospital_id,
                        "new_plan_a": new_a,
                        "new_plan_b": new_b,
                        "handover_card_preserved": True,
                    },
                )

        event = repo.append_event(
            event_id=evt_id,
            sim_now=now_iso,
            actor_role=actor_role or f"HOSPITAL_{hospital_id}",
            event_type="HOSPITAL_RESPONSE",
            summary=f"{hospital_id} responded {status} for {incident_id}"
            + (f" ({note})" if note else ""),
            incident_id=incident_id,
            hospital_id=hospital_id,
            payload={
                "status": status,
                "confirmed_remaining_minutes": confirmed_remaining_minutes,
                "commitment_status": commitment_status,
                "promoted_plan_change": promoted_change,
            },
        )

    if event is not None:
        ws.broadcast_sync(
            {
                "type": "prealert_updated",
                "seq": event["seq"],
                "sim_now": now_iso,
                "event_id": evt_id,
                "payload": {
                    "incident_id": incident_id,
                    "hospital_id": hospital_id,
                    "status": status,
                    "promoted_plan_change": promoted_change,
                },
            }
        )
    return {
        "applied": True,
        "event_id": evt_id,
        "prealert": {**prealert, "notice": ACCEPTANCE_NON_RESERVATION_NOTICE},
        "commitment_status": commitment_status,
        "promoted_plan_change": promoted_change,
        "recommendation": new_rec,
        "notice": ACCEPTANCE_NON_RESERVATION_NOTICE,
    }
