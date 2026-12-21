from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Any

import numpy as np

from ..types import CaseOutcome


def _bootstrap_mean_ci(
    seed_means: Sequence[float],
    resamples: int = 2000,
    rng_seed: int = 42,
) -> tuple[float, float]:
    """Deterministic cluster bootstrap across seeds (95% percentile interval)."""
    arr = np.asarray(seed_means, dtype=float)
    if arr.size == 0:
        return 0.0, 0.0
    if arr.size == 1:
        return round(float(arr[0]), 2), round(float(arr[0]), 2)
    rng = np.random.default_rng(rng_seed)
    idx = rng.integers(0, arr.size, size=(resamples, arr.size))
    boot_means = arr[idx].mean(axis=1)
    low, high = np.percentile(boot_means, [2.5, 97.5])
    return round(float(low), 2), round(float(high), 2)


def summarize_outcomes_by_strategy(
    outcomes: Sequence[CaseOutcome],
    bootstrap_resamples: int = 2000,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (metrics_by_strategy, metrics_by_seed) rows."""
    by_strat: dict[str, list[CaseOutcome]] = defaultdict(list)
    by_strat_seed: dict[tuple[str, int], list[CaseOutcome]] = defaultdict(list)
    for row in outcomes:
        by_strat[row.strategy].append(row)
        by_strat_seed[(row.strategy, row.seed)].append(row)

    strategy_rows: list[dict[str, Any]] = []
    seed_rows: list[dict[str, Any]] = []

    for strat, items in by_strat.items():
        n = len(items)
        t2ts = np.asarray([x.realised_t2t_minutes for x in items], dtype=float)
        redirects = sum(1 for x in items if x.redirected)
        sec_delays = [x.secondary_transfer_delay_minutes for x in items]
        ready_cnt = sum(1 for x in items if x.ready_at_arrival)
        fresh_cnt = sum(1 for x in items if x.fresh_at_dispatch)
        no_elig_cnt = sum(1 for x in items if x.no_eligible)
        bak_rej_cnt = sum(1 for x in items if x.backup_rejected)
        avg_q = float(np.mean([x.serial_queue_minutes for x in items]))

        seed_means: list[float] = []
        for (s_name, seed), s_items in sorted(by_strat_seed.items()):
            if s_name != strat:
                continue
            s_t2ts = np.asarray([x.realised_t2t_minutes for x in s_items], dtype=float)
            s_mean = float(np.mean(s_t2ts))
            seed_means.append(s_mean)
            seed_rows.append(
                {
                    "strategy": strat,
                    "seed": seed,
                    "n_cases": len(s_items),
                    "mean_t2t_min": round(s_mean, 2),
                    "median_t2t_min": round(float(np.median(s_t2ts)), 2),
                    "p90_t2t_min": round(float(np.percentile(s_t2ts, 90)), 2),
                    "redirections_per_100": round(
                        100.0 * sum(1 for x in s_items if x.redirected) / len(s_items), 2
                    ),
                    "pct_ready_at_arrival": round(
                        100.0 * sum(1 for x in s_items if x.ready_at_arrival) / len(s_items), 2
                    ),
                }
            )

        ci_low, ci_high = _bootstrap_mean_ci(seed_means, resamples=bootstrap_resamples)
        redir_rate_per_seed = [
            100.0 * sum(1 for x in s_items if x.redirected) / len(s_items)
            for (s_name, _), s_items in sorted(by_strat_seed.items())
            if s_name == strat
        ]
        rci_low, rci_high = _bootstrap_mean_ci(redir_rate_per_seed, resamples=bootstrap_resamples)

        strategy_rows.append(
            {
                "strategy": strat,
                "n_cases": n,
                "n_seeds": len(seed_means),
                "mean_t2t_min": round(float(np.mean(t2ts)), 2),
                "mean_t2t_ci_low": ci_low,
                "mean_t2t_ci_high": ci_high,
                "median_t2t_min": round(float(np.median(t2ts)), 2),
                "p90_t2t_min": round(float(np.percentile(t2ts, 90)), 2),
                "redirections_per_100": round(100.0 * redirects / n, 2),
                "redirections_ci_low": rci_low,
                "redirections_ci_high": rci_high,
                "total_secondary_delay_min": round(float(sum(sec_delays)), 2),
                "mean_secondary_delay_min": round(float(np.mean(sec_delays)), 2),
                "pct_ready_at_arrival": round(100.0 * ready_cnt / n, 2),
                "pct_fresh_at_dispatch": round(100.0 * fresh_cnt / n, 2),
                "no_eligible_rate_pct": round(100.0 * no_elig_cnt / n, 2),
                "backup_rejected_count": bak_rej_cnt,
                "avg_serial_queue_min": round(avg_q, 2),
            }
        )

    return strategy_rows, seed_rows


def summarize_by_regime(outcomes: Sequence[CaseOutcome]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[CaseOutcome]] = defaultdict(list)
    for row in outcomes:
        grouped[(row.regime, row.strategy)].append(row)
    rows: list[dict[str, Any]] = []
    for (regime, strat), items in sorted(grouped.items()):
        t2ts = np.asarray([x.realised_t2t_minutes for x in items], dtype=float)
        rows.append(
            {
                "regime": regime,
                "strategy": strat,
                "n_cases": len(items),
                "mean_t2t_min": round(float(np.mean(t2ts)), 2),
                "p90_t2t_min": round(float(np.percentile(t2ts, 90)), 2),
                "redirections_per_100": round(
                    100.0 * sum(1 for x in items if x.redirected) / len(items), 2
                ),
                "pct_ready_at_arrival": round(
                    100.0 * sum(1 for x in items if x.ready_at_arrival) / len(items), 2
                ),
            }
        )
    return rows
