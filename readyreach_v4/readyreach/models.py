from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Mapping, Optional, Tuple, Union

ResourceValue = Union[bool, int, float]


@dataclass(frozen=True)
class ResourceDefinition:
    resource_id: str
    value_type: str  # boolean | count
    kind: str  # flag | consumable | serial
    default_ttl_minutes: float
    default_service_minutes: float = 0.0
    available_boolean_value: bool = True
    description: str = ""


@dataclass(frozen=True)
class ResourceObservation:
    value: ResourceValue
    source_tier: str
    source: str
    observed_at: datetime


@dataclass
class Hospital:
    hospital_id: str
    display_name: str
    static_capabilities: Dict[str, bool]
    resource_observations: Dict[str, ResourceObservation]
    prep_minutes_by_pathway: Dict[str, float] = field(default_factory=dict)
    location: Optional[Dict[str, float]] = None
    static_registry_tier: str = "TIER_3"


@dataclass(frozen=True)
class ConditionalRequirement:
    requirement_type: str  # static | live
    key: str
    when_flag: str


@dataclass(frozen=True)
class PathwayConfig:
    pathway_id: str
    time_critical: bool
    required_static: Tuple[str, ...]
    required_live: Tuple[str, ...]
    intake_flags: Dict[str, bool]
    conditional_requirements: Tuple[ConditionalRequirement, ...]
    prep_minutes_default: float
    stale_resource_eta_tolerance_minutes: float

    def enabled_flags(self, supplied: Optional[Mapping[str, bool]]) -> Dict[str, bool]:
        """Merge user-selected flags with pathway defaults; unspecified flags stay safe/off."""
        merged = dict(self.intake_flags)
        if supplied:
            unknown = set(supplied) - set(self.intake_flags)
            if unknown:
                raise ValueError(
                    f"Unknown intake flag(s) for {self.pathway_id}: {', '.join(sorted(unknown))}"
                )
            for key, value in supplied.items():
                if not isinstance(value, bool):
                    raise TypeError(f"Intake flag '{key}' must be boolean")
                merged[key] = value
        return merged


@dataclass(frozen=True)
class PreAlertState:
    status: str  # NONE | RECEIVED | ACCEPTED | PREPARING | READY | DECLINED
    updated_at: Optional[datetime] = None
    preparation_started_at: Optional[datetime] = None
    initial_remaining_minutes: Optional[float] = None
    confirmed_remaining_minutes: Optional[float] = None

    def remaining_minutes(self, base_minutes: float, now: datetime) -> float:
        """Remaining prep falls minute-for-minute after PREPARING starts.

        A hospital-provided confirmed remaining value takes precedence. Merely
        RECEIVED or ACCEPTED does not reduce prep time. READY means zero.
        """
        status = self.status.upper()
        if status == "READY":
            return 0.0
        if self.confirmed_remaining_minutes is not None:
            return max(0.0, float(self.confirmed_remaining_minutes))
        if status == "PREPARING" and self.preparation_started_at is not None:
            initial = (
                float(self.initial_remaining_minutes)
                if self.initial_remaining_minutes is not None
                else float(base_minutes)
            )
            elapsed = max(0.0, (now - self.preparation_started_at).total_seconds() / 60.0)
            return max(0.0, initial - elapsed)
        return max(0.0, float(base_minutes))


@dataclass(frozen=True)
class InboundCommitment:
    event_id: str
    incident_id: str
    hospital_id: str
    created_at: datetime
    status: str  # ACKNOWLEDGED | ACCEPTED | PREPARING | ARRIVED | CANCELLED | EXPIRED
    consumable_demands: Mapping[str, int] = field(default_factory=dict)
    serial_service_minutes: Mapping[str, float] = field(default_factory=dict)

    @property
    def active(self) -> bool:
        return self.status.upper() in {"ACKNOWLEDGED", "ACCEPTED", "PREPARING"}


@dataclass(frozen=True)
class HandoverHistory:
    hospital_id: str
    pathway_id: str
    successful_handovers: int
    redirects: int

    @property
    def total(self) -> int:
        return self.successful_handovers + self.redirects


@dataclass(frozen=True)
class MatchRequest:
    incident_id: str
    pathway_id: str
    now: datetime
    eta_from_origin_minutes: Mapping[str, float]
    inter_hospital_eta_minutes: Mapping[Tuple[str, str], float]
    intake_flags: Mapping[str, bool] = field(default_factory=dict)
    excluded_hospital_ids: Tuple[str, ...] = ()
    pre_alerts: Mapping[str, PreAlertState] = field(default_factory=dict)
    histories: Mapping[Tuple[str, str], HandoverHistory] = field(default_factory=dict)


@dataclass(frozen=True)
class RequirementStatus:
    key: str
    requirement_type: str
    state: str  # VERIFIED | STALE | UNKNOWN | UNAVAILABLE
    reason: str
    effective_value: Optional[ResourceValue] = None
    age_minutes: Optional[float] = None
    ttl_minutes: Optional[float] = None
    risk: float = 0.0


@dataclass
class CandidateScore:
    hospital_id: str
    display_name: str
    eta_minutes: float
    prep_minutes: float
    serial_queue_minutes: float
    readiness_risk: float
    redirect_cost_minutes: float
    risk_adjusted_t2t_minutes: float
    requirement_statuses: Tuple[RequirementStatus, ...]
    stale_essential: bool
    plan_a_restricted: bool = False
    explanation: str = ""


@dataclass
class MatchResult:
    incident_id: str
    pathway_id: str
    plan_a: Optional[CandidateScore]
    plan_b: Optional[CandidateScore]
    plan_c: Optional[CandidateScore]
    ranked_candidates: Tuple[CandidateScore, ...]
    excluded: Dict[str, Tuple[str, ...]]
    warnings: Tuple[str, ...] = ()

    def as_dict(self) -> Dict[str, Any]:
        def candidate_dict(c: Optional[CandidateScore]) -> Optional[Dict[str, Any]]:
            if c is None:
                return None
            return {
                "hospital_id": c.hospital_id,
                "display_name": c.display_name,
                "eta_minutes": round(c.eta_minutes, 2),
                "prep_minutes": round(c.prep_minutes, 2),
                "serial_queue_minutes": round(c.serial_queue_minutes, 2),
                "readiness_risk_heuristic": round(c.readiness_risk, 4),
                "redirect_cost_minutes": round(c.redirect_cost_minutes, 2),
                "risk_adjusted_t2t_minutes": round(c.risk_adjusted_t2t_minutes, 2),
                "stale_essential": c.stale_essential,
                "plan_a_restricted": c.plan_a_restricted,
                "explanation": c.explanation,
                "requirements": [
                    {
                        "key": r.key,
                        "type": r.requirement_type,
                        "state": r.state,
                        "reason": r.reason,
                        "age_minutes": None if r.age_minutes is None else round(r.age_minutes, 2),
                        "ttl_minutes": r.ttl_minutes,
                        "risk": round(r.risk, 4),
                    }
                    for r in c.requirement_statuses
                ],
            }

        return {
            "incident_id": self.incident_id,
            "pathway_id": self.pathway_id,
            "plan_a": candidate_dict(self.plan_a),
            "plan_b": candidate_dict(self.plan_b),
            "plan_c": candidate_dict(self.plan_c),
            "ranked_candidates": [candidate_dict(c) for c in self.ranked_candidates],
            "excluded": {k: list(v) for k, v in self.excluded.items()},
            "warnings": list(self.warnings),
        }
