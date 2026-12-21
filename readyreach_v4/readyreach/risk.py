from __future__ import annotations

from typing import Mapping, Optional

from .models import HandoverHistory, ResourceDefinition, ResourceObservation


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def combine_noisy_or(risks: list[float]) -> float:
    """Combine independent risk indicators without summing beyond 1."""
    survival = 1.0
    for risk in risks:
        survival *= 1.0 - _clamp(float(risk))
    return _clamp(1.0 - survival)


def smooth_freshness_risk(
    observation: Optional[ResourceObservation],
    definition: ResourceDefinition,
    now,
    scoring: Mapping[str, object],
) -> float:
    """A smooth age-risk ramp avoids ranking cliffs at the TTL boundary.

    Freshness status still changes at TTL for display/guardrail purposes, but
    the numeric risk changes continuously over a configurable age interval.
    """
    if observation is None:
        return float(scoring["missing_observation_risk"])

    age_minutes = max(0.0, (now - observation.observed_at).total_seconds() / 60.0)
    ttl = max(1e-6, float(definition.default_ttl_minutes))
    ramp_multiplier = max(1.0, float(scoring["age_risk_ramp_ttl_multiplier"]))
    t = _clamp(age_minutes / (ttl * ramp_multiplier))
    smooth = t * t * (3.0 - 2.0 * t)  # smoothstep
    floor = float(scoring["age_risk_floor"])
    ceiling = float(scoring["age_risk_ceiling"])
    age_risk = floor + (ceiling - floor) * smooth

    tier_adjustments = scoring.get("source_tier_risk_adjustment", {})
    tier_adjustment = float(tier_adjustments.get(observation.source_tier, 0.0))
    return combine_noisy_or([age_risk, tier_adjustment])


def beta_binomial_redirect_risk(
    history: Optional[HandoverHistory],
    scoring: Mapping[str, object],
) -> Optional[float]:
    """Return a smoothed redirect-risk estimate after enough observations.

    This is a calibration hook. The prototype uses it only after the configured
    minimum sample count; otherwise readiness freshness remains the main signal.
    """
    if history is None or history.total < int(scoring["reliability_min_observations"]):
        return None
    alpha = float(scoring["reliability_prior_redirects"]) + history.redirects
    beta = float(scoring["reliability_prior_non_redirects"]) + history.successful_handovers
    return _clamp(alpha / (alpha + beta))
