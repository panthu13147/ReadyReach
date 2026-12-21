from __future__ import annotations

from fastapi import APIRouter, Request

from ..schemas.hospital import (
    ConfirmationRespondRequest,
    ConfirmationRespondResponse,
    DiversionRequest,
    DiversionResponse,
    HospitalView,
    ResourceUpdateRequest,
    ResourceUpdateResponse,
)
from ..services.readiness_service import (
    build_hospital_view,
    respond_to_confirmation,
    set_diversion,
    update_resource,
)

router = APIRouter(prefix="/api/hospitals", tags=["hospitals"])


@router.get("", response_model=dict)
def list_hospitals(request: Request) -> dict:
    ctx = request.app.state.ctx
    hospitals = [
        build_hospital_view(ctx.repo, ctx.config, row["hospital_id"], include_events=False)
        for row in ctx.repo.list_hospitals()
    ]
    return {"hospitals": hospitals, "simulated": True, "watermark": "SIMULATED"}


@router.get("/{hospital_id}", response_model=HospitalView)
def get_hospital(hospital_id: str, request: Request) -> dict:
    ctx = request.app.state.ctx
    return build_hospital_view(ctx.repo, ctx.config, hospital_id, include_events=True)


@router.patch("/{hospital_id}/resources/{resource_id}", response_model=ResourceUpdateResponse)
def patch_hospital_resource(
    hospital_id: str,
    resource_id: str,
    body: ResourceUpdateRequest,
    request: Request,
) -> dict:
    ctx = request.app.state.ctx
    return update_resource(
        ctx.repo,
        ctx.config,
        ctx.route_provider,
        ctx.scenarios_doc,
        ctx.ws,
        hospital_id=hospital_id,
        resource_id=resource_id,
        value=body.value,
        source_tier=body.source_tier,
        source=body.source,
        note=body.note,
        event_id=body.event_id,
    )


@router.post("/{hospital_id}/diversion", response_model=DiversionResponse)
def post_hospital_diversion(
    hospital_id: str,
    body: DiversionRequest,
    request: Request,
) -> dict:
    ctx = request.app.state.ctx
    return set_diversion(
        ctx.repo,
        ctx.config,
        ctx.route_provider,
        ctx.scenarios_doc,
        ctx.ws,
        hospital_id=hospital_id,
        active=body.active,
        reason=body.reason,
        source_tier=body.source_tier,
        source=body.source,
        event_id=body.event_id,
    )


@router.post(
    "/{hospital_id}/confirmations/{request_id}/respond",
    response_model=ConfirmationRespondResponse,
)
def post_confirmation_response(
    hospital_id: str,
    request_id: str,
    body: ConfirmationRespondRequest,
    request: Request,
) -> dict:
    ctx = request.app.state.ctx
    return respond_to_confirmation(
        ctx.repo,
        ctx.config,
        ctx.route_provider,
        ctx.scenarios_doc,
        ctx.ws,
        hospital_id=hospital_id,
        request_id=request_id,
        outcome=body.outcome,
        value=body.value,
        note=body.note,
        source_tier=body.source_tier,
        source=body.source,
        event_id=body.event_id,
    )
