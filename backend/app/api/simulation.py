from __future__ import annotations

from fastapi import APIRouter, Request

from ..errors import ApiError
from ..schemas.simulation import (
    SimulationEventRequest,
    SimulationEventResponse,
    SimulationResetRequest,
    SimulationResetResponse,
    SimulationRunRequest,
    SimulationStateView,
)
from ..services.simulation_service import (
    apply_simulation_event,
    get_simulation_state_view,
    reset_to_scenario,
)

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


@router.get("/state", response_model=SimulationStateView)
def get_state(request: Request) -> dict:
    ctx = request.app.state.ctx
    return get_simulation_state_view(ctx.repo, ctx.route_provider)


@router.post("/reset", response_model=SimulationResetResponse)
def post_reset(body: SimulationResetRequest, request: Request) -> dict:
    ctx = request.app.state.ctx
    return reset_to_scenario(
        ctx.repo,
        ctx.settings,
        ctx.config,
        ctx.hospitals_doc,
        ctx.scenarios_doc,
        ctx.route_provider,
        ctx.ws,
        scenario_id=body.scenario_id,
        seed=body.seed,
    )


@router.post("/events", response_model=SimulationEventResponse)
def post_event(body: SimulationEventRequest, request: Request) -> dict:
    ctx = request.app.state.ctx
    return apply_simulation_event(
        ctx.repo,
        ctx.config,
        ctx.scenarios_doc,
        ctx.route_provider,
        ctx.ws,
        event_type=body.event_type,
        payload=body.payload,
        event_id=body.event_id,
    )


@router.post("/run")
def post_run_simulation(body: SimulationRunRequest) -> dict:
    raise ApiError(
        501,
        "SIMULATOR_PHASE_5_PENDING",
        "Ground-truth batch simulator execution is scheduled for Phase 5. "
        "No simulated metrics have been fabricated.",
        {"requested_preset": body.preset, "cases_per_seed": body.cases_per_seed},
    )


@router.get("/results")
def list_simulation_results() -> dict:
    return {"runs": [], "status": "phase_5_pending", "simulated": True}


@router.get("/results/{run_id}")
def get_simulation_results(run_id: str) -> dict:
    raise ApiError(
        404,
        "SIMULATION_RUN_NOT_FOUND",
        f"Simulation run '{run_id}' not found. Batch simulator runs are added in Phase 5.",
    )
