from __future__ import annotations

import random
from datetime import timedelta

from readyreach import EngineConfig, HandoverHistory, Hospital, ResourceObservation

from ..config import SimParams
from ..types import ObservedHospitalBundle, TruthState
from .truth import SITE_LATENT_PROFILE


def generate_observations(
    truth: TruthState,
    config: EngineConfig,
    params: SimParams,
    normal_origin: dict[str, float],
    normal_inter: dict[tuple[str, str], float],
    scenario_origin: dict[str, float],
    scenario_inter: dict[tuple[str, str], float],
    histories: dict[tuple[str, str], HandoverHistory],
    rng: random.Random,
) -> ObservedHospitalBundle:
    """Create delayed, noisy, missing observations from hidden TruthState.

    The returned ObservedHospitalBundle contains ZERO references to TruthState.
    """
    observed_hospitals: list[Hospital] = []
    ack_will_prepare: dict[str, bool] = {}
    ack_confirmed_rem: dict[str, float | None] = {}
    fresh_by_hospital: dict[str, bool] = {}

    fresh_total = 0
    obs_total = 0

    for hid, snap in truth.hospitals.items():
        profile = SITE_LATENT_PROFILE.get(hid, {"outage_bias": 1.0})
        in_comm_outage = rng.random() < params.comm_outage_rate
        # H1 naturally experiences slightly more staleness in our illustrative fixture.
        stale_scale = 2.4 if hid == "H1" else 0.85
        observations: dict[str, ResourceObservation] = {}
        hospital_all_fresh = not in_comm_outage

        for res_id, true_val in snap.true_resources.items():
            definition = config.resources[res_id]
            obs_total += 1
            if rng.random() < params.missing_report_rate:
                hospital_all_fresh = False
                continue

            if in_comm_outage:
                # Outage preserves only an old last-known report (well beyond TTL).
                age_min = definition.default_ttl_minutes + rng.uniform(15.0, 55.0)
                source_tier = "TIER_3"
                source = "LAST_KNOWN_OUTAGE_CACHE"
            else:
                age_min = max(
                    0.5,
                    params.reporting_delay_minutes
                    + rng.expovariate(1.0 / max(1.0, params.report_interval_minutes * 0.5))
                    * stale_scale,
                )
                # Keep diversion_active slightly fresher unless outage hits.
                if res_id == "diversion_active":
                    age_min = min(age_min, params.reporting_delay_minutes + rng.uniform(0.5, 5.0))
                source_tier = "TIER_2" if rng.random() < 0.78 else "TIER_1"
                source = "SIMULATED_PORTAL" if source_tier == "TIER_2" else "SIMULATED_HMS_FEED"

            is_fresh = age_min <= definition.default_ttl_minutes
            if is_fresh:
                fresh_total += 1
            else:
                hospital_all_fresh = False

            # Apply false-positive / false-negative reporting noise.
            rep_val = _apply_noise(true_val, definition.kind, definition.available_boolean_value, params, rng)
            observed_at = truth.sim_time - timedelta(minutes=age_min)
            observations[res_id] = ResourceObservation(
                value=rep_val,
                source_tier=source_tier,
                source=source,
                observed_at=observed_at,
            )

        observed_hospitals.append(
            Hospital(
                hospital_id=hid,
                display_name=f"{hid} (SIMULATED)",
                static_capabilities=dict(snap.static_capabilities),
                resource_observations=observations,
                prep_minutes_by_pathway=dict(snap.base_prep_minutes),
                static_registry_tier="TIER_3",
            )
        )
        fresh_by_hospital[hid] = hospital_all_fresh
        will_prep = (not in_comm_outage) and (rng.random() < params.hospital_ack_rate)
        ack_will_prepare[hid] = will_prep
        ack_confirmed_rem[hid] = (
            round(max(2.0, rng.uniform(3.0, 7.0)), 1)
            if (will_prep and rng.random() < 0.45)
            else None
        )
        # Consume unused profile cleanly in case calibrated later
        _ = profile

    fresh_ratio = (fresh_total / obs_total) if obs_total > 0 else 0.0
    return ObservedHospitalBundle(
        observed_hospitals=tuple(observed_hospitals),
        fresh_resource_ratio=round(fresh_ratio, 4),
        ack_will_prepare=ack_will_prepare,
        ack_confirmed_remaining_minutes=ack_confirmed_rem,
        normal_origin_etas=dict(normal_origin),
        normal_inter_etas=dict(normal_inter),
        scenario_origin_etas=dict(scenario_origin),
        scenario_inter_etas=dict(scenario_inter),
        histories=dict(histories),
        fresh_observed_by_hospital=fresh_by_hospital,
    )


def _apply_noise(
    true_val: bool | int,
    kind: str,
    ok_bool: bool,
    params: SimParams,
    rng: random.Random,
) -> bool | int:
    if kind == "flag":
        truly_available = bool(true_val) == ok_bool
        if not truly_available and rng.random() < params.false_positive_rate:
            return ok_bool  # False positive: reports available while actually down!
        if truly_available and rng.random() < params.false_negative_rate:
            return not ok_bool  # False negative: reports unavailable while actually up!
        return bool(true_val)
    count = int(true_val)
    if count <= 0 and rng.random() < params.false_positive_rate:
        return 1  # False positive: reports 1 available unit/scanner while actually 0!
    if count > 0 and rng.random() < params.false_negative_rate:
        return 0  # False negative: reports 0 while actually available!
    return count
