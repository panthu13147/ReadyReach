"""Export the exact 1,000 held-out synthetic incidents to CSV.

Replays the immutable held-out evaluation tapes (seeds 200-249, 20 cases/seed)
and cross-checks aggregated outcomes against docs/results/metrics_by_strategy.csv
before writing docs/datasets/synthetic_incidents_1000.csv.

All records are strictly SYNTHETIC / SIMULATED with zero real patient data.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .config import REGIME_MODIFIERS, get_preset
from .experiments.metrics import summarize_outcomes_by_strategy
from .experiments.runner import ExperimentRunner
from .strategies.policies import core_strategies

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_CSV = REPO_ROOT / "docs" / "results" / "metrics_by_strategy.csv"
OUT_CSV = REPO_ROOT / "docs" / "datasets" / "synthetic_incidents_1000.csv"

STRAT_PREFIX = {
    "Baseline A (Nearest)": "base_a",
    "Baseline B (Nearest Static)": "base_b",
    "Baseline C (Latest Report)": "base_c",
    "ReadyReach": "rr",
}


def export_held_out_dataset(out_csv: Path = OUT_CSV) -> Path:
    preset = get_preset("full_eval")
    params = preset.params
    runner = ExperimentRunner()

    eval_tapes = runner.build_tapes(
        preset.eval_seeds, "eval", preset.cases_per_seed, params
    )
    outcomes = runner.run_policies(eval_tapes, core_strategies(), params)

    # Cross-check against tracked docs/results/metrics_by_strategy.csv
    summary_rows, _ = summarize_outcomes_by_strategy(
        outcomes, bootstrap_resamples=params.bootstrap_resamples
    )
    if RESULTS_CSV.exists():
        with RESULTS_CSV.open("r", encoding="utf-8") as fh:
            expected = {row["strategy"]: row for row in csv.DictReader(fh)}
        for row in summary_rows:
            exp = expected[row["strategy"]]
            assert int(row["n_cases"]) == int(exp["n_cases"]) == 1000, row["strategy"]
            for col in (
                "mean_t2t_min",
                "median_t2t_min",
                "p90_t2t_min",
                "redirections_per_100",
                "pct_ready_at_arrival",
                "pct_fresh_at_dispatch",
                "no_eligible_rate_pct",
            ):
                got_v = float(row[col])
                exp_v = float(exp[col])
                assert abs(got_v - exp_v) <= 0.01, (
                    f"Mismatch for {row['strategy']} {col}: got {got_v}, expected {exp_v}"
                )

    # Index outcomes by (incident_id, strategy)
    by_inc: dict[str, dict[str, object]] = {}
    for oc in outcomes:
        by_inc.setdefault(oc.incident_id, {})[oc.strategy] = oc

    rows: list[dict[str, object]] = []
    for tape in eval_tapes:
        for inc in tape.incidents:
            obs_map = {h.hospital_id: h for h in inc.observed.observed_hospitals}
            truth_d = inc.truth_at_dispatch.hospitals
            reg_mod = REGIME_MODIFIERS[inc.regime]

            rec: dict[str, object] = {
                "dataset_label": "SYNTHETIC DATASET - SIMULATED ONLY",
                "split": tape.split,
                "incident_id": inc.incident_id,
                "seed": inc.seed,
                "case_index": inc.case_index,
                "dispatch_time_utc": inc.dispatch_time.isoformat().replace("+00:00", "Z"),
                "regime": inc.regime,
                "origin_id": inc.origin_id,
                "pathway_id": inc.pathway_id,
                "intake_flags_json": json.dumps(dict(inc.intake_flags), sort_keys=True),
                # Scenario parameters active for this case
                "param_regime_traffic_mult": reg_mod["traffic_mult"],
                "param_flood_active": bool(reg_mod["flood_active"] > 0),
                "param_flood_severity_min": params.flood_severity_minutes if reg_mod["flood_active"] > 0 else 0.0,
                "param_reporting_delay_min": params.reporting_delay_minutes,
                "param_missing_report_rate": params.missing_report_rate,
                "param_false_positive_rate": params.false_positive_rate,
                "param_false_negative_rate": params.false_negative_rate,
                "param_hospital_outage_rate": params.hospital_outage_rate,
                "param_eta_noise_std_frac": params.eta_noise_std_fraction,
                "param_backup_rejection_rate": params.backup_rejection_rate,
                # Observed readiness summary (visible to policies)
                "obs_fresh_resource_ratio": round(inc.observed.fresh_resource_ratio, 4),
            }

            for hid in ("H1", "H2", "H3", "H4"):
                hkey = hid.lower()
                hobs = obs_map.get(hid)
                ct_obs = hobs.resource_observations.get("ct_scanner") if hobs else None
                div_obs = hobs.resource_observations.get("diversion_active") if hobs else None
                rec[f"{hkey}_obs_fresh_flag"] = bool(inc.observed.fresh_observed_by_hospital.get(hid, False))
                rec[f"{hkey}_obs_ct_value"] = ct_obs.value if ct_obs is not None else ""
                rec[f"{hkey}_obs_ct_age_min"] = (
                    round((inc.dispatch_time - ct_obs.observed_at).total_seconds() / 60.0, 2)
                    if ct_obs is not None
                    else ""
                )
                rec[f"{hkey}_obs_diversion"] = div_obs.value if div_obs is not None else ""
                rec[f"{hkey}_scenario_eta_min"] = round(inc.observed.scenario_origin_etas[hid], 2)
                # Hidden ground-truth snapshot fields (NEVER shown to policies)
                rec[f"{hkey}_truth_diversion_dispatch"] = bool(truth_d[hid].true_diversion)
                rec[f"{hkey}_truth_realised_eta_min"] = round(inc.realised_origin_etas[hid], 2)

            # Strategy decisions & ground-truth arrival outcomes
            for strat_name, prefix in STRAT_PREFIX.items():
                oc = by_inc[inc.incident_id][strat_name]
                rec[f"{prefix}_assigned_hospital"] = oc.assigned_hospital_id or "NONE"
                rec[f"{prefix}_backup_hospital"] = oc.backup_hospital_id or "NONE"
                rec[f"{prefix}_no_eligible"] = oc.no_eligible
                rec[f"{prefix}_fresh_at_dispatch"] = oc.fresh_at_dispatch
                rec[f"{prefix}_ready_at_arrival"] = oc.ready_at_arrival
                rec[f"{prefix}_redirected"] = oc.redirected
                rec[f"{prefix}_secondary_delay_min"] = oc.secondary_transfer_delay_minutes
                rec[f"{prefix}_serial_queue_min"] = oc.serial_queue_minutes
                rec[f"{prefix}_prep_min"] = oc.prep_minutes
                rec[f"{prefix}_realised_t2t_min"] = oc.realised_t2t_minutes

            rows.append(rec)

    assert len(rows) == 1000, f"Expected exactly 1,000 rows, got {len(rows)}"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return out_csv


if __name__ == "__main__":
    p = export_held_out_dataset()
    print(f"Exported verified 1,000-row dataset to {p} ({p.stat().st_size:,} bytes)")
