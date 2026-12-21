from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from .common import TrafficScenario


class SimulationStateView(BaseModel):
    scenario_id: str
    seed: int
    sim_now: str
    traffic_scenario: TrafficScenario
    flood_active: bool
    flood_polygon_ids: list[str]
    offline_mode: bool
    reporting_delay_minutes: int
    routing_provider: str
    routing_fallback_active: bool = False
    active_incidents_count: int
    simulated: bool = True
    watermark: str = "SIMULATED"


class SimulationResetRequest(BaseModel):
    scenario_id: str | None = None
    seed: int | None = None


class SimulationResetResponse(BaseModel):
    simulation_state: SimulationStateView
    hospitals_count: int
    incidents_count: int
    message: str


SimulationEventType = Literal[
    "SET_RESOURCE",
    "SET_DIVERSION",
    "TRIGGER_NO_RESPONSE",
    "TOGGLE_FLOOD",
    "SET_TRAFFIC",
    "SET_OFFLINE",
    "SET_REPORTING_DELAY",
    "ADVANCE_CLOCK",
    "SPAWN_SECOND_INCIDENT",
    "SYNC_OFFLINE_QUEUE",
]


class SimulationEventRequest(BaseModel):
    event_type: SimulationEventType
    payload: dict[str, Any] = Field(default_factory=dict)
    event_id: str | None = None


class SimulationEventResponse(BaseModel):
    applied: bool
    event_id: str
    simulation_state: SimulationStateView
    affected_incidents: list[str]
    events_created: list[dict[str, Any]] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class SimulationRunRequest(BaseModel):
    preset: Literal["quick_demo", "full_eval"] = "quick_demo"
    train_seeds: list[int] | None = None
    eval_seeds: list[int] | None = None
    cases_per_seed: int = Field(default=20, ge=1, le=200)
    run_ablations: bool = True
    run_sweeps: bool = True
