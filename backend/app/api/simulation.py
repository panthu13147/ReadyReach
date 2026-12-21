from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from ..schemas.simulation import (
    SimulationEventRequest,
    SimulationEventResponse,
    SimulationResetRequest,
    SimulationResetResponse,
    SimulationRunRequest,
    SimulationStateView,
)
from ..services import sim_runner_service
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


@router.post("/run", status_code=202)
def post_run_simulation(body: SimulationRunRequest, request: Request) -> dict:
    ctx = request.app.state.ctx
    return sim_runner_service.start_background_run(
        preset_name=body.preset,
        train_seeds=body.train_seeds,
        eval_seeds=body.eval_seeds,
        cases_per_seed=body.cases_per_seed,
        run_ablations=body.run_ablations,
        run_sweeps=body.run_sweeps,
        ws=ctx.ws,
    )


@router.get("/results")
def list_simulation_results() -> dict:
    return {
        "runs": sim_runner_service.list_runs(),
        "simulated": True,
        "label": "SIMULATED RESULTS",
    }


@router.get("/results/{run_id}")
def get_simulation_results(run_id: str) -> dict:
    return sim_runner_service.get_run_detail(run_id)


@router.get("/results/{run_id}/artifacts/{filename}")
def get_simulation_artifact(run_id: str, filename: str) -> FileResponse:
    path = sim_runner_service.get_artifact_path(run_id, filename)
    return FileResponse(path, filename=filename)
