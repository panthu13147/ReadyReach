from __future__ import annotations

import json
import random
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from readyreach import EngineConfig, HandoverHistory

from ..config import DEFAULT_HOSPITALS_JSON, REGIME_MODIFIERS, SimParams
from ..types import HospitalTruthSnapshot, TruthState

# Fictional baseline latent volatility per site (no claims about real facilities).
SITE_LATENT_PROFILE: dict[str, dict[str, float]] = {
    "H1": {"outage_bias": 1.65, "diversion_bias": 1.45, "warmup_redirect_rate": 0.42},
    "H2": {"outage_bias": 0.70, "diversion_bias": 0.70, "warmup_redirect_rate": 0.08},
    "H3": {"outage_bias": 0.85, "diversion_bias": 0.85, "warmup_redirect_rate": 0.12},
    "H4": {"outage_bias": 0.90, "diversion_bias": 0.80, "warmup_redirect_rate": 0.15},
}


def load_hospital_fixtures(path: Path = DEFAULT_HOSPITALS_JSON) -> list[dict[str, Any]]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    return list(doc["hospitals"])


def sample_warmup_histories(
    hospitals: list[dict[str, Any]],
    config: EngineConfig,
    params: SimParams,
    rng: random.Random,
) -> dict[tuple[str, str], HandoverHistory]:
    """Optional synthetic prior handover outcomes (>= 10 obs) for reliability ablation."""
    if not params.include_warmup_history:
        return {}
    histories: dict[tuple[str, str], HandoverHistory] = {}
    n = max(0, int(params.warmup_cases_per_hospital))
    for h in hospitals:
        hid = h["hospital_id"]
        rate = SITE_LATENT_PROFILE.get(hid, {"warmup_redirect_rate": 0.15})["warmup_redirect_rate"]
        for pid in config.pathways:
            redirects = sum(1 for _ in range(n) if rng.random() < rate)
            histories[(hid, pid)] = HandoverHistory(
                hospital_id=hid,
                pathway_id=pid,
                successful_handovers=n - redirects,
                redirects=redirects,
            )
    return histories


def sample_truth_state(
    sim_time: datetime,
    regime: str,
    hospitals: list[dict[str, Any]],
    config: EngineConfig,
    params: SimParams,
    rng: random.Random,
) -> TruthState:
    """Generate one hidden ground-truth snapshot across all hospitals."""
    mod = REGIME_MODIFIERS[regime]
    outage_base = params.hospital_outage_rate * mod["outage_mult"]
    diversion_base = params.diversion_prob_base * mod["diversion_mult"]
    bg_lambda = params.background_demand_rate * mod["demand_mult"]
    scarcity = max(0.25, float(params.resource_scarcity_scale))

    snapshots: dict[str, HospitalTruthSnapshot] = {}
    for h in hospitals:
        hid = h["hospital_id"]
        profile = SITE_LATENT_PROFILE.get(hid, {"outage_bias": 1.0, "diversion_bias": 1.0})
        diverting = rng.random() < min(0.85, diversion_base * profile["diversion_bias"])
        outage_p = min(0.85, outage_base * profile["outage_bias"])

        defaults = h.get("default_observations") or {}
        true_res: dict[str, bool | int] = {"diversion_active": diverting}
        bg_queues: dict[str, float] = {}

        # Background arrivals consume capacity & queue serial scanners independently of ReadyReach.
        bg_arrivals = _poisson(bg_lambda * 4.0, rng)  # Arrivals in current ~4-min service window

        for res_id, definition in config.resources.items():
            if res_id == "diversion_active":
                continue
            raw = defaults.get(res_id)
            if raw is None:
                continue
            if definition.kind == "flag":
                ok_val = definition.available_boolean_value
                is_up = rng.random() >= outage_p
                true_res[res_id] = ok_val if is_up else (not ok_val)
            elif definition.kind == "consumable":
                base_cap = round(max(0.0, float(raw["value"]) * scarcity))
                # Background demand competes for ICU / vents / blood units.
                consumed = _poisson(max(0.1, bg_arrivals * 0.45), rng)
                remaining = max(0, base_cap - consumed)
                true_res[res_id] = remaining
            elif definition.kind == "serial":
                base_servers = int(raw["value"])
                servers_up = 0 if (rng.random() < outage_p) else base_servers
                true_res[res_id] = servers_up
                if servers_up > 0:
                    bg_jobs = _poisson(bg_lambda * 1.4, rng)
                    bg_queues[res_id] = round(
                        (bg_jobs * definition.default_service_minutes * 0.5) / servers_up, 2
                    )
                else:
                    bg_queues[res_id] = 0.0

        snapshots[hid] = HospitalTruthSnapshot(
            hospital_id=hid,
            static_capabilities=dict(h["static_capabilities"]),
            true_resources=true_res,
            background_serial_queue_minutes=bg_queues,
            base_prep_minutes=dict(h.get("prep_minutes_by_pathway", {})),
            true_diversion=diverting,
        )

    return TruthState(sim_time=sim_time, regime=regime, hospitals=snapshots)


def evolve_truth_for_arrival(
    dispatch_truth: TruthState,
    arrival_time: datetime,
    config: EngineConfig,
    params: SimParams,
    rng: random.Random,
) -> TruthState:
    """Evolve hidden ground truth during ambulance drive (mid-drive flips & background load)."""
    mod = REGIME_MODIFIERS[dispatch_truth.regime]
    flip_p = min(0.65, params.mid_drive_flip_prob * mod["outage_mult"])
    bg_lambda = params.background_demand_rate * mod["demand_mult"]
    elapsed_min = max(1.0, (arrival_time - dispatch_truth.sim_time).total_seconds() / 60.0)

    evolved: dict[str, HospitalTruthSnapshot] = {}
    for hid, snap in dispatch_truth.hospitals.items():
        next_res: dict[str, bool | int] = dict(snap.true_resources)
        next_q: dict[str, float] = dict(snap.background_serial_queue_minutes)
        diverting = snap.true_diversion
        if rng.random() < flip_p * 0.5:
            diverting = not diverting
            next_res["diversion_active"] = diverting

        for res_id, val in list(next_res.items()):
            if res_id == "diversion_active":
                continue
            definition = config.resources[res_id]
            if definition.kind == "flag":
                if rng.random() < flip_p * 0.65:
                    next_res[res_id] = not bool(val)
            elif definition.kind == "consumable":
                # New background arrivals during transit can take the last bed/unit.
                extra_used = 1 if (int(val) > 0 and rng.random() < min(0.6, bg_lambda * elapsed_min * 0.08)) else 0
                next_res[res_id] = max(0, int(val) - extra_used)
            elif definition.kind == "serial":
                if rng.random() < flip_p * 0.5:
                    next_res[res_id] = 0 if int(val) > 0 else 1
                if int(next_res[res_id]) > 0:
                    drift = rng.uniform(-3.0, 6.0)
                    next_q[res_id] = round(max(0.0, next_q.get(res_id, 0.0) + drift), 2)
                else:
                    next_q[res_id] = 0.0

        evolved[hid] = HospitalTruthSnapshot(
            hospital_id=hid,
            static_capabilities=snap.static_capabilities,
            true_resources=next_res,
            background_serial_queue_minutes=next_q,
            base_prep_minutes=snap.base_prep_minutes,
            true_diversion=diverting,
        )

    return TruthState(sim_time=arrival_time, regime=dispatch_truth.regime, hospitals=evolved)


def is_hospital_ready_in_truth(
    snap: HospitalTruthSnapshot,
    required_static: Mapping[str, bool] | list[str] | tuple[str, ...],
    required_live: list[str] | tuple[str, ...],
    config: EngineConfig,
    consumable_used_by_concurrent: Mapping[str, int] | None = None,
) -> tuple[bool, str, float]:
    """Check hidden truth at ambulance arrival. Returns (ready, reason, true_queue_wait)."""
    for cap in required_static:
        if snap.static_capabilities.get(cap) is not True:
            return False, f"missing_static:{cap}", 0.0

    if snap.true_diversion or snap.true_resources.get("diversion_active") is True:
        return False, "diversion_active", 0.0

    used_map = consumable_used_by_concurrent or {}
    queue_wait = 0.0
    for res_id in required_live:
        if res_id == "diversion_active":
            continue
        definition = config.resources[res_id]
        val = snap.true_resources.get(res_id)
        if val is None:
            return False, f"missing_truth:{res_id}", 0.0
        if definition.kind == "flag":
            if bool(val) != definition.available_boolean_value:
                return False, f"unavailable:{res_id}", 0.0
        elif definition.kind == "consumable":
            if int(val) - int(used_map.get(res_id, 0)) <= 0:
                return False, f"depleted:{res_id}", 0.0
        elif definition.kind == "serial":
            if int(val) <= 0:
                return False, f"unavailable:{res_id}", 0.0
            queue_wait += float(snap.background_serial_queue_minutes.get(res_id, 0.0))

    return True, "ready", round(queue_wait, 2)


def _poisson(lam: float, rng: random.Random) -> int:
    if lam <= 0:
        return 0
    # Knuth exact algorithm (fast for small lambda <= 15).
    import math

    limit = math.exp(-lam)
    k = 0
    p = 1.0
    while p > limit:
        k += 1
        p *= rng.random()
    return k - 1
