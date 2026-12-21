from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SourceTier = Literal["TIER_1", "TIER_2", "TIER_3", "TIER_4"]
PreAlertStatusLiteral = Literal[
    "SENT", "RECEIVED", "ACCEPTED", "PREPARING", "READY", "DECLINED", "TIMED_OUT"
]
ConfirmationOutcome = Literal[
    "CONFIRM_AVAILABLE", "REPORT_UNAVAILABLE", "NO_RESPONSE_TIMEOUT"
]
TrafficScenario = Literal["normal", "peak", "heavy"]

SIMULATED_DISCLAIMER = (
    "SIMULATED advisory decision support only. Not a live emergency dispatch system, "
    "medical device, clinical protocol, or guaranteed bed reservation."
)
ACCEPTANCE_NON_RESERVATION_NOTICE = (
    "Acceptance acknowledges readiness to receive this simulated case; it is not a "
    "guaranteed bed reservation."
)
RISK_HEURISTIC_NOTICE = (
    "Readiness risk is a configurable heuristic in [0, 1], not a calibrated probability "
    "or statistically validated expected value."
)


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: str = "ok"
    engine_version: str
    backend_version: str
    routing_provider: str
    routing_fallback_active: bool = False
    routing_warning: str | None = None
    simulated: bool = True
    watermark: str = "SIMULATED"
    sim_now: str
    offline_mode: bool
    disclaimer: str = SIMULATED_DISCLAIMER


class LocationModel(BaseModel):
    lat: float
    lon: float
    corridor_label: str | None = None


class EtaInterval(BaseModel):
    low: float
    expected: float
    high: float
    basis_label: str
    simulated_estimate: bool = True


class TimelineEvent(BaseModel):
    event_id: str
    seq: int
    sim_now: str
    actor_role: str
    event_type: str
    summary: str
    incident_id: str | None = None
    hospital_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
