from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .config import EngineConfig
from .ledger import InboundLedger
from .models import (
    CandidateScore,
    Hospital,
    MatchRequest,
    MatchResult,
    PathwayConfig,
    PreAlertState,
    RequirementStatus,
    ResourceDefinition,
    ResourceObservation,
)
from .risk import beta_binomial_redirect_risk, combine_noisy_or, smooth_freshness_risk


@dataclass
class _EvaluatedCandidate:
    hospital: Hospital
    eta: float
    prep: float
    serial_queue: float
    statuses: List[RequirementStatus]
    risk_components: List[float]
    stale_essential: bool
    scarce_essential: bool
    readiness_risk: float


def _is_valid_value(value, definition: ResourceDefinition) -> bool:
    if definition.value_type == "boolean":
        return isinstance(value, bool)
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _active_requirements(pathway: PathwayConfig, supplied_flags: Mapping[str, bool]):
    static = list(pathway.required_static)
    live = list(pathway.required_live)
    for conditional in pathway.conditional_requirements:
        if supplied_flags.get(conditional.when_flag, False):
            (static if conditional.requirement_type == "static" else live).append(conditional.key)
    # Diversion is a global operational guard for every destination.
    if "diversion_active" not in live:
        live.append("diversion_active")
    return tuple(dict.fromkeys(static)), tuple(dict.fromkeys(live))


def _resource_status_with_scoring(
    hospital: Hospital,
    resource_id: str,
    definition: ResourceDefinition,
    request: MatchRequest,
    ledger: InboundLedger,
    scoring: Mapping[str, object],
) -> Tuple[RequirementStatus, Optional[int], float]:
    """Same evaluation with explicit scoring config (kept pure/thread-safe)."""
    observation = hospital.resource_observations.get(resource_id)
    if observation is None:
        risk_key = (
            "unknown_static_only_risk"
            if hospital.static_registry_tier == "TIER_3"
            else "missing_observation_risk"
        )
        risk = float(scoring[risk_key])
        return RequirementStatus(
            key=resource_id,
            requirement_type="live",
            state="UNKNOWN",
            reason="No live observation; availability is not assumed.",
            ttl_minutes=definition.default_ttl_minutes,
            risk=risk,
        ), None, 0.0

    if not _is_valid_value(observation.value, definition):
        return RequirementStatus(
            key=resource_id,
            requirement_type="live",
            state="UNKNOWN",
            reason="Malformed resource value; manual verification required.",
            ttl_minutes=definition.default_ttl_minutes,
            risk=float(scoring["missing_observation_risk"]),
        ), None, 0.0

    age = max(0.0, (request.now - observation.observed_at).total_seconds() / 60.0)
    ttl = definition.default_ttl_minutes
    stale = age > ttl
    state = "STALE" if stale else "VERIFIED"
    reason = f"Observed {age:.0f} min ago via {observation.source_tier}."
    effective_count: Optional[int] = None
    queue_minutes = 0.0

    if definition.kind == "flag":
        if not stale and observation.value != definition.available_boolean_value:
            state = "UNAVAILABLE"
            reason = "Fresh report confirms this operational condition is not satisfied."
    elif definition.kind == "consumable":
        demand = ledger.consumable_demand_since(
            hospital.hospital_id, resource_id, observation.observed_at,
            exclude_incident_id=request.incident_id,
        )
        effective_count = int(observation.value) - demand
        if not stale and effective_count <= 0:
            state = "UNAVAILABLE"
            reason = f"No uncommitted capacity: reported {observation.value}, newer acknowledged inbound demand {demand}."
        elif not stale and effective_count == 1:
            reason += " Only one uncommitted unit remains."
    elif definition.kind == "serial":
        servers = int(observation.value)
        if not stale and servers <= 0:
            state = "UNAVAILABLE"
            reason = "Fresh report confirms no operational serial resource is available."
        elif servers > 0:
            workload = ledger.serial_workload_since(
                hospital.hospital_id, resource_id, observation.observed_at,
                definition.default_service_minutes, exclude_incident_id=request.incident_id,
            )
            queue_minutes = workload / servers
            if queue_minutes > 0:
                reason += f" Estimated inbound queue: {queue_minutes:.1f} min."

    risk = smooth_freshness_risk(observation, definition, request.now, scoring)
    return RequirementStatus(
        key=resource_id,
        requirement_type="live",
        state=state,
        reason=reason,
        effective_value=effective_count if effective_count is not None else observation.value,
        age_minutes=age,
        ttl_minutes=ttl,
        risk=risk,
    ), effective_count, queue_minutes


def _evaluate_one(
    hospital: Hospital,
    request: MatchRequest,
    pathway: PathwayConfig,
    required_static: Sequence[str],
    required_live: Sequence[str],
    config: EngineConfig,
    ledger: InboundLedger,
) -> Tuple[Optional[_EvaluatedCandidate], List[str]]:
    reasons: List[str] = []
    if hospital.hospital_id in request.excluded_hospital_ids:
        return None, ["Explicitly excluded for this matching pass."]
    pre_alert_state = request.pre_alerts.get(hospital.hospital_id)
    if pre_alert_state is not None and pre_alert_state.status.upper() == "DECLINED":
        return None, ["Hospital declined this incident."]
    if hospital.hospital_id not in request.eta_from_origin_minutes:
        return None, ["No route ETA available from incident location."]

    for capability in required_static:
        if hospital.static_capabilities.get(capability) is not True:
            reasons.append(f"Missing required static capability: {capability}")
    if reasons:
        return None, reasons

    statuses: List[RequirementStatus] = []
    risk_components: List[float] = []
    stale_essential = False
    scarce_essential = False
    serial_queue = 0.0

    for resource_id in required_live:
        definition = config.resources[resource_id]
        status, effective_count, queue_minutes = _resource_status_with_scoring(
            hospital, resource_id, definition, request, ledger, config.scoring
        )
        statuses.append(status)
        serial_queue += queue_minutes
        if status.state == "UNAVAILABLE":
            reasons.append(f"Required live resource unavailable: {resource_id} ({status.reason})")
        if status.state in {"STALE", "UNKNOWN"}:
            stale_essential = True
        risk_components.append(status.risk)
        scarce_threshold = int(config.scoring.get("scarce_consumable_threshold", 1))
        if definition.kind == "consumable" and effective_count is not None and 0 < effective_count <= scarce_threshold:
            scarce_essential = True

    if reasons:
        return None, reasons

    if scarce_essential:
        risk_components.append(float(config.scoring.get("scarce_consumable_risk_bump", 0.10)))

    pre_alert_state = request.pre_alerts.get(hospital.hospital_id)
    if pre_alert_state is not None and pre_alert_state.status.upper() == "TIMED_OUT":
        stale_essential = True
        risk_components.append(float(config.scoring.get("prealert_timeout_risk", 0.30)))

    readiness_risk = combine_noisy_or(risk_components)
    history = request.histories.get((hospital.hospital_id, pathway.pathway_id))
    historical_risk = beta_binomial_redirect_risk(history, config.scoring)
    if historical_risk is not None:
        readiness_risk = combine_noisy_or([readiness_risk, historical_risk])

    base_prep = float(hospital.prep_minutes_by_pathway.get(pathway.pathway_id, pathway.prep_minutes_default))
    pre_alert = request.pre_alerts.get(hospital.hospital_id)
    if pre_alert is not None:
        prep = pre_alert.remaining_minutes(base_prep, request.now)
    else:
        prep = base_prep
    prep += serial_queue

    eta = float(request.eta_from_origin_minutes[hospital.hospital_id])
    if eta < 0:
        return None, ["Invalid negative ETA."]
    return _EvaluatedCandidate(
        hospital=hospital,
        eta=eta,
        prep=prep,
        serial_queue=serial_queue,
        statuses=statuses,
        risk_components=risk_components,
        stale_essential=stale_essential,
        scarce_essential=scarce_essential,
        readiness_risk=readiness_risk,
    ), []


def _redirect_cost(
    candidate: _EvaluatedCandidate,
    candidates: Sequence[_EvaluatedCandidate],
    request: MatchRequest,
    scoring: Mapping[str, object],
) -> float:
    alternatives = []
    other_candidates = [
        item for item in candidates
        if item.hospital.hospital_id != candidate.hospital.hospital_id
    ]
    verified_alternatives = [item for item in other_candidates if not item.stale_essential]
    # Prefer a verified backup when one exists; stale candidates remain fallback
    # options only when no verified alternative is available.
    backup_pool = verified_alternatives or other_candidates
    for backup in backup_pool:
        route = request.inter_hospital_eta_minutes.get(
            (candidate.hospital.hospital_id, backup.hospital.hospital_id)
        )
        if route is None or route < 0:
            continue
        alternatives.append(float(route) + backup.prep - candidate.prep)
    turnaround = float(scoring.get("turnaround_minutes", 10.0))
    if not alternatives:
        return turnaround + float(scoring.get("no_backup_redirect_minutes", 30.0))
    incremental = min(alternatives)
    return max(0.0, turnaround + incremental)


def evaluate_match(
    hospitals: Iterable[Hospital],
    request: MatchRequest,
    config: EngineConfig,
    ledger: Optional[InboundLedger] = None,
) -> MatchResult:
    """Return explainable Plan A/B/C recommendations for one emergency.

    This is a decision-support prototype. It does not diagnose, make clinical
    decisions, reserve beds, or override dispatch/crew judgement.
    """
    if request.pathway_id not in config.pathways:
        raise KeyError(f"Unknown pathway: {request.pathway_id}")
    ledger = ledger or InboundLedger()
    pathway = config.pathways[request.pathway_id]
    flags = pathway.enabled_flags(request.intake_flags)
    required_static, required_live = _active_requirements(pathway, flags)

    evaluated: List[_EvaluatedCandidate] = []
    excluded: Dict[str, Tuple[str, ...]] = {}
    warnings: List[str] = []

    for hospital in hospitals:
        candidate, reasons = _evaluate_one(
            hospital, request, pathway, required_static, required_live, config, ledger
        )
        if candidate is None:
            excluded[hospital.hospital_id] = tuple(reasons)
        else:
            evaluated.append(candidate)

    if not evaluated:
        return MatchResult(
            incident_id=request.incident_id,
            pathway_id=request.pathway_id,
            plan_a=None,
            plan_b=None,
            plan_c=None,
            ranked_candidates=(),
            excluded=excluded,
            warnings=("No eligible facility found. Dispatcher/clinical escalation required.",),
        )

    # Redirect cost is candidate-specific and uses the travel time to the next
    # eligible facility, rather than a universal fixed penalty.
    scored: List[CandidateScore] = []
    for candidate in evaluated:
        redirect_cost = _redirect_cost(candidate, evaluated, request, config.scoring)
        readiness_risk = candidate.readiness_risk
        score = candidate.eta + candidate.prep + readiness_risk * redirect_cost
        statuses = tuple(candidate.statuses)
        explanation = _explain(candidate, readiness_risk, statuses)
        scored.append(
            CandidateScore(
                hospital_id=candidate.hospital.hospital_id,
                display_name=candidate.hospital.display_name,
                eta_minutes=candidate.eta,
                prep_minutes=candidate.prep,
                serial_queue_minutes=candidate.serial_queue,
                readiness_risk=readiness_risk,
                redirect_cost_minutes=redirect_cost,
                risk_adjusted_t2t_minutes=score,
                requirement_statuses=statuses,
                stale_essential=candidate.stale_essential,
                explanation=explanation,
            )
        )

    # Apply the stale-essential guardrail: for time-critical pathways, a stale
    # candidate cannot be Plan A when a fully verified eligible facility is no
    # more than X minutes slower by travel ETA. This X is a configurable policy
    # parameter to be tested, not a clinical standard.
    verified = [c for c in scored if not c.stale_essential]
    for score in scored:
        if not pathway.time_critical or not score.stale_essential or not verified:
            continue
        fastest_verified_eta = min(item.eta_minutes for item in verified)
        extra_eta = fastest_verified_eta - score.eta_minutes
        if 0 <= extra_eta <= pathway.stale_resource_eta_tolerance_minutes:
            score.plan_a_restricted = True
        elif extra_eta < 0:
            # Verified option is actually faster, so stale candidate cannot lead.
            score.plan_a_restricted = True

    scored.sort(
        key=lambda item: (
            item.plan_a_restricted,
            item.risk_adjusted_t2t_minutes,
            item.eta_minutes,
            item.hospital_id,
        )
    )
    for item in scored:
        if item.plan_a_restricted:
            item.explanation += (
                " Plan-A restricted by the stale-essential readiness guardrail; "
                "manual confirmation is required."
            )
            warnings.append(
                f"{item.hospital_id} retained as backup only: essential readiness is stale/unknown "
                "and a verified option is within the configured ETA tolerance."
            )

    return MatchResult(
        incident_id=request.incident_id,
        pathway_id=request.pathway_id,
        plan_a=scored[0] if scored else None,
        plan_b=scored[1] if len(scored) > 1 else None,
        plan_c=scored[2] if len(scored) > 2 else None,
        ranked_candidates=tuple(scored),
        excluded=excluded,
        warnings=tuple(warnings),
    )


def _explain(
    candidate: _EvaluatedCandidate,
    risk: float,
    statuses: Sequence[RequirementStatus],
) -> str:
    stale = [s.key for s in statuses if s.state in {"STALE", "UNKNOWN"}]
    queue = f" Serial queue adds {candidate.serial_queue:.0f} min." if candidate.serial_queue > 0 else ""
    if stale:
        freshness = "Unverified required resource(s): " + ", ".join(stale) + "."
    else:
        freshness = "Required live resources recently verified."
    return (
        f"ETA {candidate.eta:.0f} min + preparation {candidate.prep:.0f} min; "
        f"readiness-risk heuristic {risk:.2f}. {freshness}{queue}"
    )
