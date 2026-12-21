from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Request

from ..errors import ApiError
from ..schemas.common import ACCEPTANCE_NON_RESERVATION_NOTICE
from ..schemas.incident import (
    CreateIncidentRequest,
    CreateIncidentResponse,
    HospitalResponseRequest,
    HospitalResponseResult,
    IncidentDetailResponse,
    OverrideRequest,
    OverrideResponse,
    PreAlertCreateRequest,
    PreAlertCreateResponse,
    RecommendationResponse,
    ReevaluateRequest,
    ReevaluateResponse,
)
from ..services.matching_service import evaluate_incident
from ..services.prealert_service import create_prealert, record_hospital_response
from ..services.simulation_service import create_incident_record

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


@router.get("", response_model=dict)
def list_incidents(request: Request) -> dict:
    ctx = request.app.state.ctx
    items = []
    for inc in ctx.repo.list_incidents():
        rec = evaluate_incident(
            ctx.repo, ctx.config, ctx.route_provider, ctx.scenarios_doc, inc["incident_id"]
        )
        items.append(
            {
                "incident_id": inc["incident_id"],
                "pathway_id": inc["pathway_id"],
                "origin_id": inc["origin_id"],
                "severity": inc["severity"],
                "intake_flags": inc["intake_flags"],
                "created_at": inc["created_at"],
                "selected_destination_id": inc["selected_destination_id"],
                "plan_a_hospital_id": rec["plan_a"]["hospital_id"] if rec["plan_a"] else None,
                "plan_b_hospital_id": rec["plan_b"]["hospital_id"] if rec["plan_b"] else None,
                "plan_c_hospital_id": rec["plan_c"]["hospital_id"] if rec["plan_c"] else None,
                "manual_dispatcher_review_required": rec["manual_dispatcher_review_required"],
                "simulated": True,
            }
        )
    return {"incidents": items, "simulated": True}


@router.post("", response_model=CreateIncidentResponse, status_code=201)
def post_incident(body: CreateIncidentRequest, request: Request) -> dict:
    ctx = request.app.state.ctx
    origin_loc = body.origin_location.model_dump() if body.origin_location else None
    return create_incident_record(
        ctx.repo,
        ctx.config,
        ctx.scenarios_doc,
        ctx.route_provider,
        ctx.ws,
        pathway_id=body.pathway_id,
        origin_id=body.origin_id,
        origin_location=origin_loc,
        severity=body.severity,
        intake_flags=body.intake_flags,
        age_band=body.age_band,
        synthetic_vitals=body.synthetic_vitals,
        last_known_well_minutes_ago=body.last_known_well_minutes_ago,
        interventions_given=body.interventions_given,
        actor_role=body.actor_role,
        incident_id=body.incident_id,
        event_id=body.event_id,
    )


@router.get("/{incident_id}", response_model=IncidentDetailResponse)
def get_incident(incident_id: str, request: Request) -> dict:
    ctx = request.app.state.ctx
    inc = ctx.repo.get_incident(incident_id)
    if inc is None:
        raise ApiError(404, "INCIDENT_NOT_FOUND", f"Unknown incident '{incident_id}'.")
    rec = evaluate_incident(
        ctx.repo, ctx.config, ctx.route_provider, ctx.scenarios_doc, incident_id
    )
    prealerts = [
        {**pa, "notice": ACCEPTANCE_NON_RESERVATION_NOTICE}
        for pa in ctx.repo.list_prealerts_for_incident(incident_id)
    ]
    return {
        "incident": {
            "incident_id": inc["incident_id"],
            "pathway_id": inc["pathway_id"],
            "origin_id": inc["origin_id"],
            "severity": inc["severity"],
            "intake_flags": inc["intake_flags"],
            "created_at": inc["created_at"],
            "selected_destination_id": inc["selected_destination_id"],
            "plan_a_hospital_id": rec["plan_a"]["hospital_id"] if rec["plan_a"] else None,
            "plan_b_hospital_id": rec["plan_b"]["hospital_id"] if rec["plan_b"] else None,
            "plan_c_hospital_id": rec["plan_c"]["hospital_id"] if rec["plan_c"] else None,
            "manual_dispatcher_review_required": rec["manual_dispatcher_review_required"],
            "simulated": True,
        },
        "handover_card": inc["handover_card"],
        "prealerts": prealerts,
        "confirmations": ctx.repo.list_confirmations_for_incident(incident_id),
        "overrides": ctx.repo.list_overrides_for_incident(incident_id),
        "timeline": ctx.repo.list_events(
            incident_id=incident_id, limit=200, include_global=True
        ),
        "recommendation": rec,
    }


@router.get("/{incident_id}/recommendations", response_model=RecommendationResponse)
def get_recommendations(incident_id: str, request: Request) -> dict:
    ctx = request.app.state.ctx
    if ctx.repo.get_incident(incident_id) is None:
        raise ApiError(404, "INCIDENT_NOT_FOUND", f"Unknown incident '{incident_id}'.")
    return evaluate_incident(
        ctx.repo, ctx.config, ctx.route_provider, ctx.scenarios_doc, incident_id
    )


@router.post("/{incident_id}/prealerts", response_model=PreAlertCreateResponse, status_code=201)
def post_prealert(incident_id: str, body: PreAlertCreateRequest, request: Request) -> dict:
    ctx = request.app.state.ctx
    return create_prealert(
        ctx.repo,
        ctx.config,
        ctx.route_provider,
        ctx.scenarios_doc,
        ctx.ws,
        incident_id=incident_id,
        hospital_id=body.hospital_id,
        send_confirmation_if_stale=body.send_confirmation_if_stale,
        actor_role=body.actor_role,
        event_id=body.event_id,
    )


@router.post("/{incident_id}/hospital-response", response_model=HospitalResponseResult)
def post_hospital_response(
    incident_id: str, body: HospitalResponseRequest, request: Request
) -> dict:
    ctx = request.app.state.ctx
    return record_hospital_response(
        ctx.repo,
        ctx.config,
        ctx.route_provider,
        ctx.scenarios_doc,
        ctx.ws,
        incident_id=incident_id,
        hospital_id=body.hospital_id,
        status=body.status,
        confirmed_remaining_minutes=body.confirmed_remaining_minutes,
        note=body.note,
        actor_role=body.actor_role,
        event_id=body.event_id,
    )


@router.post("/{incident_id}/reevaluate", response_model=ReevaluateResponse)
def post_reevaluate(
    incident_id: str, body: ReevaluateRequest, request: Request
) -> dict:
    ctx = request.app.state.ctx
    if ctx.repo.get_incident(incident_id) is None:
        raise ApiError(404, "INCIDENT_NOT_FOUND", f"Unknown incident '{incident_id}'.")
    rec = evaluate_incident(
        ctx.repo, ctx.config, ctx.route_provider, ctx.scenarios_doc, incident_id
    )
    sim_state = ctx.repo.get_sim_state()
    assert sim_state is not None
    ctx.repo.append_event(
        event_id=f"REEVAL-{uuid4().hex[:10]}",
        sim_now=sim_state["sim_now"],
        actor_role="DISPATCHER",
        event_type="INCIDENT_REEVALUATED",
        summary=f"Re-evaluated {incident_id}" + (f" ({body.reason})" if body.reason else ""),
        incident_id=incident_id,
        payload={
            "plan_a": rec["plan_a"]["hospital_id"] if rec["plan_a"] else None,
            "plan_b": rec["plan_b"]["hospital_id"] if rec["plan_b"] else None,
            "plan_c": rec["plan_c"]["hospital_id"] if rec["plan_c"] else None,
        },
    )
    return {
        "recommendation": rec,
        "changes": {
            "reason": body.reason,
            "plan_a": rec["plan_a"]["hospital_id"] if rec["plan_a"] else None,
            "plan_b": rec["plan_b"]["hospital_id"] if rec["plan_b"] else None,
            "plan_c": rec["plan_c"]["hospital_id"] if rec["plan_c"] else None,
        },
    }


@router.post("/{incident_id}/override", response_model=OverrideResponse)
def post_override(incident_id: str, body: OverrideRequest, request: Request) -> dict:
    ctx = request.app.state.ctx
    evt_id = body.event_id or f"OVR-{uuid4().hex[:10]}"
    with ctx.repo.lock:
        inc = ctx.repo.get_incident(incident_id)
        if inc is None:
            raise ApiError(404, "INCIDENT_NOT_FOUND", f"Unknown incident '{incident_id}'.")
        if ctx.repo.get_hospital(body.target_hospital_id) is None:
            raise ApiError(
                404, "HOSPITAL_NOT_FOUND", f"Unknown hospital '{body.target_hospital_id}'."
            )
        sim_state = ctx.repo.get_sim_state()
        assert sim_state is not None
        now_iso = sim_state["sim_now"]
        rec = evaluate_incident(
            ctx.repo, ctx.config, ctx.route_provider, ctx.scenarios_doc, incident_id
        )
        engine_plan_a = rec["plan_a"]["hospital_id"] if rec["plan_a"] else None

        if ctx.repo.has_event(evt_id):
            return {
                "applied": False,
                "event_id": evt_id,
                "incident_id": incident_id,
                "selected_destination_id": inc["selected_destination_id"] or body.target_hospital_id,
                "engine_plan_a_id": engine_plan_a,
                "reason": body.reason,
                "operator_role": body.operator_role,
                "recorded_at": now_iso,
            }

        ctx.repo.upsert_incident({**inc, "selected_destination_id": body.target_hospital_id})
        ctx.repo.add_override(
            {
                "event_id": evt_id,
                "incident_id": incident_id,
                "target_hospital_id": body.target_hospital_id,
                "engine_plan_a_id": engine_plan_a,
                "reason": body.reason,
                "operator_role": body.operator_role,
                "recorded_at": now_iso,
            }
        )
        event = ctx.repo.append_event(
            event_id=evt_id,
            sim_now=now_iso,
            actor_role=body.operator_role,
            event_type="MANUAL_OVERRIDE",
            summary=(
                f"Manual override for {incident_id}: {body.target_hospital_id} "
                f"(engine Plan A was {engine_plan_a}) — {body.reason}"
            ),
            incident_id=incident_id,
            hospital_id=body.target_hospital_id,
            payload={"reason": body.reason, "engine_plan_a_id": engine_plan_a},
        )

    if event is not None:
        ctx.ws.broadcast_sync(
            {
                "type": "incident_updated",
                "seq": event["seq"],
                "sim_now": now_iso,
                "event_id": evt_id,
                "payload": {"incident_id": incident_id, "override_hospital_id": body.target_hospital_id},
            }
        )
    return {
        "applied": True,
        "event_id": evt_id,
        "incident_id": incident_id,
        "selected_destination_id": body.target_hospital_id,
        "engine_plan_a_id": engine_plan_a,
        "reason": body.reason,
        "operator_role": body.operator_role,
        "recorded_at": now_iso,
    }
