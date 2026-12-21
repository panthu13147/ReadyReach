from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from readyreach import Hospital, MatchRequest, ResourceObservation, evaluate_match

from ..config import SimParams
from ..strategies.policies import BaselineCLatestReport, ReadyReachPolicy
from .runner import ExperimentRunner, apply_engine_overrides

# All 10 requested sensitivity sweeps + explicit backup_rejection_rate assumption stress test.
SWEEP_SPECS: list[tuple[str, str, list[float]]] = [
    ("reporting_delay_minutes", "Reporting delay (min)", [0.0, 5.0, 15.0, 30.0]),
    ("missing_report_rate", "Missing-report rate", [0.0, 0.15, 0.35, 0.60]),
    ("false_positive_rate", "False-positive rate", [0.0, 0.08, 0.20, 0.35]),
    ("false_negative_rate", "False-negative rate", [0.0, 0.05, 0.15, 0.25]),
    ("hospital_outage_rate", "Hospital outage rate", [0.05, 0.18, 0.30, 0.45]),
    ("traffic_multiplier", "Traffic multiplier", [0.9, 1.15, 1.4, 1.7]),
    ("flood_severity_minutes", "Flood severity (min)", [0.0, 4.0, 10.0, 18.0]),
    ("background_demand_rate", "Background demand (/min)", [0.10, 0.35, 0.65, 1.00]),
    ("resource_scarcity_scale", "Resource capacity scale", [0.5, 0.75, 1.0, 1.5]),
    ("age_risk_ceiling_override", "Risk weight ceiling", [0.15, 0.30, 0.45, 0.75]),
    ("stale_eta_tolerance_override", "Stale ETA tolerance (min)", [0.0, 6.0, 12.0, 20.0]),
    ("backup_rejection_rate", "Backup rejection rate", [0.0, 0.10, 0.25]),
]


def run_sensitivity_sweeps(
    runner: ExperimentRunner,
    sweep_seeds: Sequence[int],
    cases_per_seed: int,
    base_params: SimParams,
) -> list[dict[str, Any]]:
    """Run one-at-a-time parameter sweeps comparing ReadyReach vs Latest-Report Dashboard."""
    policies = [BaselineCLatestReport(), ReadyReachPolicy()]
    rows: list[dict[str, Any]] = []

    for field_name, label, values in SWEEP_SPECS:
        for val in values:
            p = replace(base_params, **{field_name: val})
            tapes = runner.build_tapes(sweep_seeds, "sweep", cases_per_seed, p)
            outcomes = runner.run_policies(tapes, policies, p)
            for pol in policies:
                sub = [o for o in outcomes if o.strategy == pol.name]
                t2ts = np.asarray([o.realised_t2t_minutes for o in sub], dtype=float)
                rows.append(
                    {
                        "parameter": field_name,
                        "parameter_label": label,
                        "value": val,
                        "strategy": pol.name,
                        "n_cases": len(sub),
                        "mean_t2t_min": round(float(np.mean(t2ts)), 2),
                        "p90_t2t_min": round(float(np.percentile(t2ts, 90)), 2),
                        "redirections_per_100": round(
                            100.0 * sum(1 for o in sub if o.redirected) / len(sub), 2
                        ),
                        "pct_ready_at_arrival": round(
                            100.0 * sum(1 for o in sub if o.ready_at_arrival) / len(sub), 2
                        ),
                    }
                )
    return rows


def run_decision_flip_grid(runner: ExperimentRunner, params: SimParams) -> dict[str, Any]:
    """Sweep H1 CT report age vs H2 extra ETA using untouched readyreach_v4.evaluate_match."""
    cfg = apply_engine_overrides(runner.base_config, params)
    now = datetime(2026, 12, 21, 13, 0, tzinfo=UTC)
    ages = list(range(0, 121, 5))
    eta_gaps = list(range(0, 21, 1))
    matrix = np.zeros((len(ages), len(eta_gaps)), dtype=int)

    for r, age in enumerate(ages):
        for c, gap in enumerate(eta_gaps):
            h1 = Hospital(
                hospital_id="H1",
                display_name="H1",
                static_capabilities={
                    "emergency_resuscitation": True,
                    "ct_24x7": True,
                    "acute_stroke_service": True,
                },
                resource_observations={
                    "ct_scanner": ResourceObservation(1, "TIER_2", "SIM", now - timedelta(minutes=age)),
                    "stroke_team_available": ResourceObservation(True, "TIER_2", "SIM", now - timedelta(minutes=2)),
                    "diversion_active": ResourceObservation(False, "TIER_2", "SIM", now - timedelta(minutes=2)),
                },
                prep_minutes_by_pathway={"STROKE": 10},
            )
            h2 = Hospital(
                hospital_id="H2",
                display_name="H2",
                static_capabilities=dict(h1.static_capabilities),
                resource_observations={
                    "ct_scanner": ResourceObservation(1, "TIER_2", "SIM", now - timedelta(minutes=2)),
                    "stroke_team_available": ResourceObservation(True, "TIER_2", "SIM", now - timedelta(minutes=2)),
                    "diversion_active": ResourceObservation(False, "TIER_2", "SIM", now - timedelta(minutes=2)),
                },
                prep_minutes_by_pathway={"STROKE": 10},
            )
            req = MatchRequest(
                incident_id="FLIP-GRID",
                pathway_id="STROKE",
                now=now,
                eta_from_origin_minutes={"H1": 7.0, "H2": 7.0 + gap},
                inter_hospital_eta_minutes={("H1", "H2"): 8.0, ("H2", "H1"): 8.0},
            )
            res = evaluate_match([h1, h2], req, cfg)
            matrix[r, c] = 1 if (res.plan_a and res.plan_a.hospital_id == "H1") else 2

    return {"ages": ages, "eta_gaps": eta_gaps, "matrix": matrix}
