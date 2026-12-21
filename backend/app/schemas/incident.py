from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from .common import (
    ACCEPTANCE_NON_RESERVATION_NOTICE,
    RISK_HEURISTIC_NOTICE,
    SIMULATED_DISCLAIMER,
    EtaInterval,
    LocationModel,
    PreAlertStatusLiteral,
    TimelineEvent,
)
from .hospital import ConfirmationRequestView, PreAlertSummaryView


class CreateIncidentRequest(BaseModel):
    incident_id: str | None = None
    pathway_id: str
    origin_id: str = "ghatkopar_west_corridor"
    origin_location: LocationModel | None = None
    severity: Literal["CRITICAL", "HIGH", "MODERATE"] = "CRITICAL"
    intake_flags: dict[str, bool] = Field(default_factory=dict)
    age_band: str = "55-64"
    synthetic_vitals: dict[str, Any] = Field(default_factory=dict)
    last_known_well_minutes_ago: int | None = None
    interventions_given: list[str] = Field(default_factory=list)
    actor_role: str = "DISPATCHER"
    event_id: str | None = None


class RequirementView(BaseModel):
    key: str
    type: str
    state: str
    reason: str
    age_minutes: float | None = None
    ttl_minutes: float | None = None
    risk: float


class RouteInfoView(BaseModel):
    hospital_id: str
    provider: str
    fallback_active: bool = False
    route_variant: str  # normal | flood_avoid
    flooded_avoided: bool = False
    eta_interval: EtaInterval
    geometry: dict[str, Any]  # GeoJSON LineString


class ScoreComponentsView(BaseModel):
    base_eta_minutes: float
    prep_and_queue_minutes: float
    serial_queue_minutes: float
    readiness_risk_heuristic: float
    redirect_cost_minutes: float
    weighted_redirect_penalty_minutes: float
    per_resource_risks: dict[str, float]
    scarce_consumable_bump_applied: bool = False
    prealert_timeout_risk_applied: bool = False
    beta_binomial_history_used: bool = False
    heuristic_note: str = RISK_HEURISTIC_NOTICE


class CandidateView(BaseModel):
    hospital_id: str
    display_name: str
    eta_minutes: float
    prep_minutes: float
    serial_queue_minutes: float
    readiness_risk_heuristic: float
    redirect_cost_minutes: float
    risk_adjusted_t2t_minutes: float
    stale_essential: bool
    plan_a_restricted: bool
    explanation: str
    requirements: list[RequirementView]
    eta_interval: EtaInterval | None = None
    manual_confirmation_required: bool = False
    prealert_status: str | None = None
    score_components: ScoreComponentsView | None = None


class RecommendationResponse(BaseModel):
    incident_id: str
    pathway_id: str
    sim_now: str
    plan_a: CandidateView | None = None
    plan_b: CandidateView | None = None
    plan_c: CandidateView | None = None
    ranked_candidates: list[CandidateView]
    excluded: dict[str, list[str]]
    warnings: list[str]
    manual_dispatcher_review_required: bool = False
    manual_review_reason: str | None = None
    routes: dict[str, RouteInfoView]
    active_flood_polygons: dict[str, Any]
    routing_provider: str
    routing_fallback_active: bool = False
    simulated: bool = True
    disclaimer: str = SIMULATED_DISCLAIMER
    risk_notice: str = RISK_HEURISTIC_NOTICE


class PreAlertCreateRequest(BaseModel):
    hospital_id: str
    send_confirmation_if_stale: bool = True
    actor_role: str = "DISPATCHER"
    event_id: str | None = None


class PreAlertCreateResponse(BaseModel):
    applied: bool
    event_id: str
    prealert: PreAlertSummaryView
    confirmation_requests: list[ConfirmationRequestView]
    timeline_event: TimelineEvent | None = None
    notice: str = ACCEPTANCE_NON_RESERVATION_NOTICE


class HospitalResponseRequest(BaseModel):
    hospital_id: str
    status: PreAlertStatusLiteral
    confirmed_remaining_minutes: float | None = Field(default=None, ge=0)
    note: str | None = None
    actor_role: str | None = None
    event_id: str | None = None


class HospitalResponseResult(BaseModel):
    applied: bool
    event_id: str
    prealert: PreAlertSummaryView
    commitment_status: str | None = None
    promoted_plan_change: dict[str, Any] | None = None
    recommendation: RecommendationResponse
    notice: str = ACCEPTANCE_NON_RESERVATION_NOTICE


class ReevaluateRequest(BaseModel):
    reason: str | None = None


class ReevaluateResponse(BaseModel):
    recommendation: RecommendationResponse
    changes: dict[str, Any]


class OverrideRequest(BaseModel):
    target_hospital_id: str
    reason: str = Field(min_length=3, max_length=500)
    operator_role: str = "DISPATCHER"
    event_id: str | None = None


class OverrideResponse(BaseModel):
    applied: bool
    event_id: str
    incident_id: str
    selected_destination_id: str
    engine_plan_a_id: str | None = None
    reason: str
    operator_role: str
    recorded_at: str


class IncidentSummaryView(BaseModel):
    incident_id: str
    pathway_id: str
    origin_id: str
    severity: str
    intake_flags: dict[str, bool]
    created_at: str
    selected_destination_id: str | None = None
    plan_a_hospital_id: str | None = None
    plan_b_hospital_id: str | None = None
    plan_c_hospital_id: str | None = None
    manual_dispatcher_review_required: bool = False
    simulated: bool = True


class IncidentDetailResponse(BaseModel):
    incident: IncidentSummaryView
    handover_card: dict[str, Any]
    prealerts: list[PreAlertSummaryView]
    confirmations: list[ConfirmationRequestView]
    overrides: list[dict[str, Any]]
    timeline: list[TimelineEvent]
    recommendation: RecommendationResponse


class CreateIncidentResponse(BaseModel):
    incident: IncidentSummaryView
    handover_card: dict[str, Any]
    recommendation: RecommendationResponse
