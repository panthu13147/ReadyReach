from __future__ import annotations

import argparse
import csv
import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from .config import DEFAULT_OUTPUT_ROOT, PresetConfig, get_preset
from .experiments.charts import generate_all_charts
from .experiments.metrics import summarize_by_regime, summarize_outcomes_by_strategy
from .experiments.runner import ExperimentRunner
from .experiments.sweeps import run_decision_flip_grid, run_sensitivity_sweeps
from .strategies.policies import ablation_strategies, core_strategies


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_simulation_pipeline(
    preset: PresetConfig,
    out_dir: Path,
    run_id: str | None = None,
    progress_cb: Callable[[str, int], None] | None = None,
) -> dict[str, Any]:
    """Execute the full reproducible ground-truth evaluation pipeline."""
    out_dir.mkdir(parents=True, exist_ok=True)
    effective_run_id = run_id or out_dir.name
    runner = ExperimentRunner()

    def report(stage: str, pct: int) -> None:
        if progress_cb:
            progress_cb(stage, pct)

    report("Building held-out scenario tapes", 10)
    eval_tapes = runner.build_tapes(
        preset.eval_seeds, "eval", preset.cases_per_seed, preset.params
    )
    n_cases = len(eval_tapes) * preset.cases_per_seed
    seed_label = f"eval seeds {min(preset.eval_seeds)}–{max(preset.eval_seeds)}"

    report("Evaluating Baselines A/B/C and ReadyReach", 30)
    core_outcomes = runner.run_policies(eval_tapes, core_strategies(), preset.params)
    strategy_rows, seed_rows = summarize_outcomes_by_strategy(
        core_outcomes, bootstrap_resamples=preset.params.bootstrap_resamples
    )
    regime_rows = summarize_by_regime(core_outcomes)

    ablation_rows: list[dict[str, Any]] = []
    if preset.run_ablations:
        report("Running 5 ablation configurations", 55)
        ab_outcomes = runner.run_policies(eval_tapes, ablation_strategies(), preset.params)
        ablation_rows, _ = summarize_outcomes_by_strategy(
            ab_outcomes, bootstrap_resamples=preset.params.bootstrap_resamples
        )

    sensitivity_rows: list[dict[str, Any]] = []
    sweep_n_cases: int | None = None
    sweep_seed_label: str | None = None
    if preset.run_sweeps:
        report("Running parameter sensitivity sweeps", 72)
        # Keep sweeps fast & strictly separate from held-out tuning: use training seeds!
        sweep_seeds = preset.train_seeds[: min(8, len(preset.train_seeds))]
        sweep_cases = min(15, preset.cases_per_seed)
        sweep_n_cases = len(sweep_seeds) * sweep_cases
        sweep_seed_label = f"train seeds {min(sweep_seeds)}–{max(sweep_seeds)} (per pt)"
        sensitivity_rows = run_sensitivity_sweeps(
            runner, sweep_seeds, sweep_cases, preset.params
        )

    report("Generating decision-flip grid & PNG charts", 88)
    flip_grid = run_decision_flip_grid(runner, preset.params)
    chart_files = generate_all_charts(
        out_dir=out_dir,
        strategy_rows=strategy_rows,
        ablation_rows=ablation_rows,
        regime_rows=regime_rows,
        sensitivity_rows=sensitivity_rows,
        flip_grid=flip_grid,
        n_cases=n_cases,
        seed_label=seed_label,
        sweep_n_cases=sweep_n_cases,
        sweep_seed_label=sweep_seed_label,
    )

    _write_csv(out_dir / "metrics_by_strategy.csv", strategy_rows)
    _write_csv(out_dir / "metrics_by_seed.csv", seed_rows)
    _write_csv(out_dir / "ablation_results.csv", ablation_rows)
    _write_csv(out_dir / "sensitivity_results.csv", sensitivity_rows)

    params_doc = {
        "simulated": True,
        "run_id": effective_run_id,
        "preset": preset.name,
        "train_seeds": preset.train_seeds,
        "eval_seeds": preset.eval_seeds,
        "cases_per_seed": preset.cases_per_seed,
        "total_held_out_cases": n_cases,
        "backup_assumption": (
            "Backup hospital is assumed to accept unless backup_rejection_rate > 0 "
            "(tested explicitly in sensitivity_results.csv)."
        ),
        "tuning_discipline": (
            "readyreach_v4 scoring parameters were NOT tuned on held-out evaluation seeds 200–249."
        ),
        "parameters": asdict(preset.params),
    }
    (out_dir / "scenario_parameters.yaml").write_text(
        yaml.safe_dump(params_doc, sort_keys=False), encoding="utf-8"
    )

    summary = {
        "run_id": effective_run_id,
        "preset": preset.name,
        "status": "COMPLETED",
        "simulated": True,
        "label": "SIMULATED RESULTS",
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "train_seeds_range": f"{min(preset.train_seeds)}–{max(preset.train_seeds)}",
        "eval_seeds_range": f"{min(preset.eval_seeds)}–{max(preset.eval_seeds)}",
        "n_eval_seeds": len(preset.eval_seeds),
        "cases_per_seed": preset.cases_per_seed,
        "total_held_out_cases": n_cases,
        "bootstrap_resamples": preset.params.bootstrap_resamples,
        "assumptions": [
            "All hospitals H1–H4, capabilities, outages, background demand, and routes are synthetic.",
            "Decision policies receive ONLY lagged/noisy/missing ObservationProcess outputs; never TruthState.",
            "Backup hospital is assumed to accept on secondary transfer by default (backup_rejection_rate sweep included).",
            "Readiness risk R_h is a heuristic, not a calibrated probability.",
            "readyreach_v4 scoring weights were kept frozen and NOT tuned on held-out evaluation seeds.",
        ],
        "metrics_by_strategy": strategy_rows,
        "metrics_by_regime": regime_rows,
        "ablation_results": ablation_rows,
        "sensitivity_results_count": len(sensitivity_rows),
        "charts": chart_files,
        "artifacts": [
            "simulation_summary.json",
            "scenario_parameters.yaml",
            "metrics_by_strategy.csv",
            "metrics_by_seed.csv",
            "ablation_results.csv",
            "sensitivity_results.csv",
            *chart_files,
        ],
    }
    (out_dir / "simulation_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    report("Completed", 100)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="ReadyReach Mumbai ground-truth simulator (SIMULATED RESULTS)")
    parser.add_argument("--preset", choices=["quick_demo", "full_eval"], default="full_eval")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--cases-per-seed", type=int, default=None)
    args = parser.parse_args()

    preset = get_preset(args.preset, cases_per_seed_override=args.cases_per_seed)
    out_dir = args.out or (DEFAULT_OUTPUT_ROOT / args.preset)
    summary = run_simulation_pipeline(preset, out_dir)
    print(f"Completed {summary['run_id']}: {summary['total_held_out_cases']} held-out cases -> {out_dir}")
    for row in summary["metrics_by_strategy"]:
        print(
            f"  {row['strategy']:28s} | mean={row['mean_t2t_min']:5.2f}m "
            f"[{row['mean_t2t_ci_low']:.2f}, {row['mean_t2t_ci_high']:.2f}] "
            f"| p90={row['p90_t2t_min']:5.2f}m | redir={row['redirections_per_100']:5.1f}/100 "
            f"| ready={row['pct_ready_at_arrival']:5.1f}%"
        )


if __name__ == "__main__":
    main()
