from __future__ import annotations

from fastapi import APIRouter, Request

from .. import __version__ as backend_version
from ..schemas.common import HealthResponse
from ..services.simulation_service import get_simulation_state_view

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    ctx = request.app.state.ctx
    sim_state = get_simulation_state_view(ctx.repo, ctx.route_provider)
    return HealthResponse(
        status="ok",
        engine_version="0.4.0",
        backend_version=backend_version,
        routing_provider=sim_state["routing_provider"],
        routing_fallback_active=sim_state["routing_fallback_active"],
        routing_warning=getattr(ctx.route_provider, "last_warning", None),
        simulated=True,
        watermark="SIMULATED",
        sim_now=sim_state["sim_now"],
        offline_mode=sim_state["offline_mode"],
    )
