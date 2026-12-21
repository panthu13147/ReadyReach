from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .common import ConfirmationOutcome, LocationModel, SourceTier


class ResourceView(BaseModel):
    resource_id: str
    value_type: str
    kind: str
    description: str = ""
    value: bool | int | float | None = None
    source_tier: str | None = None
    source: str | None = None
    observed_at: str | None = None
    age_minutes: float | None = None
    ttl_minutes: float
    freshness_state: str  # VERIFIED | STALE | UNKNOWN | UNAVAILABLE
    uncommitted_count: int | None = None
    active_inbound_count: int = 0
    serial_queue_minutes: float = 0.0
    available_boolean_value: bool | None = None


class ConfirmationRequestView(BaseModel):
    request_id: str
    incident_id: str
    hospital_id: str
    resource_id: str
    status: str  # PENDING | CONFIRMED | UNAVAILABLE | TIMED_OUT
    requested_at: str
    responded_at: str | None = None
    note: str | None = None


class PreAlertSummaryView(BaseModel):
    incident_id: str
    hospital_id: str
    status: str
    updated_at: str
    preparation_started_at: str | None = None
    initial_remaining_minutes: float | None = None
    confirmed_remaining_minutes: float | None = None
    handover_card: dict[str, Any] = Field(default_factory=dict)
    notice: str = ""


class HospitalView(BaseModel):
    hospital_id: str
    display_name: str
    synthetic: bool = True
    simulated: bool = True
    static_registry_tier: str
    location: LocationModel
    static_capabilities: dict[str, bool]
    prep_minutes_by_pathway: dict[str, float]
    resources: list[ResourceView]
    pending_confirmations: list[ConfirmationRequestView] = Field(default_factory=list)
    incoming_prealerts: list[PreAlertSummaryView] = Field(default_factory=list)
    handover_history: dict[str, dict[str, int]] = Field(default_factory=dict)
    recent_events: list[dict[str, Any]] = Field(default_factory=list)


class ResourceUpdateRequest(BaseModel):
    value: bool | int
    source_tier: SourceTier = "TIER_2"
    source: str = "SIMULATED_HOSPITAL_PORTAL"
    note: str | None = None
    event_id: str | None = None


class ResourceUpdateResponse(BaseModel):
    applied: bool
    event_id: str
    hospital_id: str
    resource: ResourceView
    reevaluated_incidents: list[str]
    simulated: bool = True


class DiversionRequest(BaseModel):
    active: bool
    reason: str | None = None
    source_tier: SourceTier = "TIER_2"
    source: str = "SIMULATED_HOSPITAL_PORTAL"
    event_id: str | None = None


class DiversionResponse(BaseModel):
    applied: bool
    event_id: str
    hospital_id: str
    diversion_active: bool
    promoted_incidents: list[dict[str, Any]]
    simulated: bool = True


class ConfirmationRespondRequest(BaseModel):
    outcome: ConfirmationOutcome
    value: bool | int | None = None
    note: str | None = None
    source_tier: SourceTier = "TIER_2"
    source: str = "SIMULATED_HOSPITAL_PORTAL"
    event_id: str | None = None


class ConfirmationRespondResponse(BaseModel):
    applied: bool
    event_id: str
    confirmation: ConfirmationRequestView
    updated_resource: ResourceView | None = None
    reevaluated_incidents: list[str]
    manual_phone_confirmation_required: bool = False
    simulated: bool = True
