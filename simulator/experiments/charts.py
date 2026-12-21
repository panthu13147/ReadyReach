from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Dark-navy / gold / emerald / amber / rose palette aligned with ReadyReach UI.
BG = "#0b1220"
PANEL = "#131c2e"
GRID = "#223047"
TEXT = "#f8fafc"
MUTED = "#94a3b8"
GOLD = "#f0ca75"
GREEN = "#34d399"
BLUE = "#60a5fa"
AMBER = "#fbbf24"
RED = "#f87171"

STRAT_COLORS = {
    "Baseline A (Nearest)": RED,
    "Baseline B (Nearest Static)": AMBER,
    "Baseline C (Latest Report)": BLUE,
    "ReadyReach": GOLD,
    "ReadyReach (Full)": GOLD,
}


def _style_ax(ax) -> None:
    ax.set_facecolor(PANEL)
    ax.tick_params(colors=MUTED, labelsize=9)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    ax.xaxis.label.set_color(TEXT)
    ax.yaxis.label.set_color(TEXT)
    ax.title.set_color(TEXT)
    ax.grid(axis="y", color=GRID, linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)


def _stamp_simulated(fig, n_cases: int, seed_label: str) -> None:
    fig.text(
        0.99,
        0.985,
        f"SIMULATED RESULTS  •  n = {n_cases}  •  {seed_label}",
        ha="right",
        va="top",
        fontsize=8.5,
        fontweight="bold",
        color=GOLD,
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "#1d283d", "edgecolor": GOLD, "lw": 0.8},
    )
    fig.text(
        0.01,
        0.01,
        "Synthetic ground-truth simulation — illustrative only, not real hospital outcomes or clinical evidence.",
        ha="left",
        va="bottom",
        fontsize=7.5,
        color=MUTED,
    )


def generate_all_charts(
    out_dir: Path,
    strategy_rows: list[dict[str, Any]],
    ablation_rows: list[dict[str, Any]],
    regime_rows: list[dict[str, Any]],
    sensitivity_rows: list[dict[str, Any]],
    flip_grid: dict[str, Any],
    n_cases: int,
    seed_label: str,
    sweep_n_cases: int | None = None,
    sweep_seed_label: str | None = None,
) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    generated: list[str] = []

    # 1. Strategy T2T comparison with 95% bootstrap CIs
    p1 = out_dir / "strategy_t2t_comparison.png"
    _plot_strategy_t2t(p1, strategy_rows, n_cases, seed_label)
    generated.append(p1.name)

    # 2. Redirections per 100 cases & % ready at arrival
    p2 = out_dir / "redirections_comparison.png"
    _plot_redirections(p2, strategy_rows, n_cases, seed_label)
    generated.append(p2.name)

    # 3. Ablation results delta vs full ReadyReach
    if ablation_rows:
        p3 = out_dir / "ablation_results.png"
        _plot_ablations(p3, ablation_rows, n_cases, seed_label)
        generated.append(p3.name)

    # 4. Normal vs peak vs monsoon vs high_demand
    if regime_rows:
        p4 = out_dir / "normal_vs_monsoon.png"
        _plot_regimes(p4, regime_rows, n_cases, seed_label)
        generated.append(p4.name)

    # 5. Sensitivity analysis multi-panel grid
    if sensitivity_rows:
        p5 = out_dir / "sensitivity_sweeps.png"
        _plot_sensitivity(
            p5,
            sensitivity_rows,
            sweep_n_cases if sweep_n_cases is not None else n_cases,
            sweep_seed_label or seed_label,
        )
        generated.append(p5.name)

    # 6. Decision-flip heatmap (CT age vs extra ETA)
    p6 = out_dir / "decision_flip_heatmap.png"
    _plot_decision_flip(p6, flip_grid)
    generated.append(p6.name)

    return generated


def _plot_strategy_t2t(path: Path, rows: list[dict[str, Any]], n_cases: int, seed_label: str) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 5.8), facecolor=BG)
    _style_ax(ax)
    labels = [r["strategy"].replace(" (", "\n(") for r in rows]
    x = np.arange(len(rows))
    w = 0.26

    means = [r["mean_t2t_min"] for r in rows]
    err_low = [max(0.0, r["mean_t2t_min"] - r["mean_t2t_ci_low"]) for r in rows]
    err_high = [max(0.0, r["mean_t2t_ci_high"] - r["mean_t2t_min"]) for r in rows]
    medians = [r["median_t2t_min"] for r in rows]
    p90s = [r["p90_t2t_min"] for r in rows]

    b1 = ax.bar(x - w, means, width=w, color=GOLD, yerr=[err_low, err_high], capsize=4, ecolor=TEXT, label="Mean T2T (95% bootstrap CI)")
    b2 = ax.bar(x, medians, width=w, color=GREEN, label="Median T2T")
    b3 = ax.bar(x + w, p90s, width=w, color=RED, label="P90 T2T")

    for i, bar in enumerate(b1):
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + err_high[i] + 1.0, f"{h:.1f}", ha="center", va="bottom", fontsize=7.5, color=TEXT)
    for bars in (b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.0, f"{h:.1f}", ha="center", va="bottom", fontsize=7.5, color=TEXT)

    top_val = max(
        max((m + e for m, e in zip(means, err_high)), default=0.0),
        max(medians, default=0.0),
        max(p90s, default=0.0),
    )
    ax.set_ylim(0, max(10.0, top_val * 1.18))
    ax.set_xticks(x)
    ax.set_xticklabels(labels, color=TEXT, fontsize=9)
    ax.set_ylabel("Realised Time-to-Treatment (minutes)", fontsize=10)
    ax.set_title("Strategy Comparison — Realised T2T (Lower is Better)", fontsize=13, fontweight="bold", pad=32)
    ax.legend(
        facecolor=PANEL,
        edgecolor=GRID,
        labelcolor=TEXT,
        fontsize=8.5,
        ncol=3,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
    )
    _stamp_simulated(fig, n_cases, seed_label)
    fig.tight_layout(rect=[0, 0.03, 1, 0.93])
    fig.savefig(path, dpi=160, facecolor=BG)
    plt.close(fig)


def _plot_redirections(path: Path, rows: list[dict[str, Any]], n_cases: int, seed_label: str) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 5.1), facecolor=BG)
    labels = [r["strategy"].replace(" (", "\n(") for r in rows]
    x = np.arange(len(rows))
    colors = [STRAT_COLORS.get(r["strategy"], BLUE) for r in rows]

    _style_ax(ax1)
    redir = [r["redirections_per_100"] for r in rows]
    el = [max(0.0, r["redirections_per_100"] - r["redirections_ci_low"]) for r in rows]
    eh = [max(0.0, r["redirections_ci_high"] - r["redirections_per_100"]) for r in rows]
    bars1 = ax1.bar(x, redir, color=colors, yerr=[el, eh], capsize=4, ecolor=TEXT)
    for i, b in enumerate(bars1):
        ax1.text(
            b.get_x() + b.get_width() / 2,
            b.get_height() + eh[i] + 1.8,
            f"{b.get_height():.1f}",
            ha="center",
            va="bottom",
            fontsize=8.2,
            color=TEXT,
        )
    ax1.set_ylim(0, max(15.0, max((r + e for r, e in zip(redir, eh)), default=0.0) * 1.18))
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8, color=TEXT)
    ax1.set_ylabel("Redirections per 100 incidents")
    ax1.set_title("Redirection Rate (Lower is Better)", fontsize=11.5, fontweight="bold")

    _style_ax(ax2)
    ready = [r["pct_ready_at_arrival"] for r in rows]
    bars2 = ax2.bar(x, ready, color=colors)
    for b in bars2:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=8.2, color=TEXT)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8, color=TEXT)
    ax2.set_ylim(0, 108)
    ax2.set_ylabel("% Ready on Arrival (Hidden Truth)")
    ax2.set_title("First-Choice Readiness Accuracy", fontsize=11.5, fontweight="bold")

    _stamp_simulated(fig, n_cases, seed_label)
    fig.tight_layout(rect=[0, 0.03, 1, 0.93])
    fig.savefig(path, dpi=160, facecolor=BG)
    plt.close(fig)


def _plot_ablations(path: Path, rows: list[dict[str, Any]], n_cases: int, seed_label: str) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 5.1), facecolor=BG)
    full = next((r for r in rows if "Full" in r["strategy"]), rows[0])
    names = [r["strategy"] for r in rows]
    deltas = [round(r["mean_t2t_min"] - full["mean_t2t_min"], 2) for r in rows]
    r_deltas = [round(r["redirections_per_100"] - full["redirections_per_100"], 2) for r in rows]
    y = np.arange(len(rows))

    _style_ax(ax1)
    ax1.grid(axis="x", color=GRID, linewidth=0.7)
    ax1.grid(axis="y", visible=False)
    c1 = [GOLD if "Full" in n else (RED if d > 0 else GREEN) for n, d in zip(names, deltas)]
    ax1.barh(y, deltas, color=c1)
    ax1.axvline(0, color=MUTED, linewidth=1)
    d_lo, d_hi = min(deltas), max(deltas)
    d_span = max(abs(d_lo), abs(d_hi), 0.5)
    d_pad = d_span * 0.28 + 0.12
    ax1.set_xlim(min(0.0, d_lo) - d_pad * 0.9, max(0.0, d_hi) + d_pad)
    for yi, d in zip(y, deltas):
        offset = d_span * 0.035 + 0.04
        ax1.text(
            d + (offset if d >= 0 else -offset),
            yi,
            f"{d:+.2f}m",
            va="center",
            ha="left" if d >= 0 else "right",
            fontsize=8,
            color=TEXT,
        )
    ax1.set_yticks(y)
    ax1.set_yticklabels(names, color=TEXT, fontsize=8.5)
    ax1.set_xlabel("Δ Mean T2T vs Full ReadyReach (min)")
    ax1.set_title("Ablation Impact on Mean T2T (+ = worse)", fontsize=11, fontweight="bold")

    _style_ax(ax2)
    ax2.grid(axis="x", color=GRID, linewidth=0.7)
    ax2.grid(axis="y", visible=False)
    c2 = [GOLD if "Full" in n else (RED if d > 0 else GREEN) for n, d in zip(names, r_deltas)]
    ax2.barh(y, r_deltas, color=c2)
    ax2.axvline(0, color=MUTED, linewidth=1)
    r_lo, r_hi = min(r_deltas), max(r_deltas)
    r_span = max(abs(r_lo), abs(r_hi), 1.0)
    r_pad = r_span * 0.30 + 0.8
    ax2.set_xlim(min(0.0, r_lo) - r_pad, max(0.0, r_hi) + r_pad)
    for yi, d in zip(y, r_deltas):
        offset = r_span * 0.035 + 0.15
        ax2.text(
            d + (offset if d >= 0 else -offset),
            yi,
            f"{d:+.1f}",
            va="center",
            ha="left" if d >= 0 else "right",
            fontsize=8,
            color=TEXT,
        )
    ax2.set_yticks(y)
    ax2.set_yticklabels(names, color=TEXT, fontsize=8.5)
    ax2.set_xlabel("Δ Redirections / 100 vs Full ReadyReach")
    ax2.set_title("Ablation Impact on Redirections (+ = worse)", fontsize=11, fontweight="bold")

    _stamp_simulated(fig, n_cases, seed_label)
    fig.tight_layout(rect=[0, 0.03, 1, 0.93])
    fig.savefig(path, dpi=160, facecolor=BG)
    plt.close(fig)


def _plot_regimes(path: Path, regime_rows: list[dict[str, Any]], n_cases: int, seed_label: str) -> None:
    regimes = ["normal", "peak", "monsoon", "high_demand"]
    strategies = [
        "Baseline A (Nearest)",
        "Baseline B (Nearest Static)",
        "Baseline C (Latest Report)",
        "ReadyReach",
    ]
    lookup = {(r["regime"], r["strategy"]): r["mean_t2t_min"] for r in regime_rows}

    fig, ax = plt.subplots(figsize=(10.5, 5.2), facecolor=BG)
    _style_ax(ax)
    x = np.arange(len(regimes))
    w = 0.19
    for idx, strat in enumerate(strategies):
        vals = [lookup.get((reg, strat), 0.0) for reg in regimes]
        offset = (idx - 1.5) * w
        bars = ax.bar(x + offset, vals, width=w, label=strat, color=STRAT_COLORS.get(strat, BLUE))
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.5, f"{b.get_height():.1f}", ha="center", fontsize=6.8, color=TEXT)

    ax.set_xticks(x)
    ax.set_xticklabels([r.replace("_", " ").upper() for r in regimes], color=TEXT, fontsize=9.5)
    ax.set_ylabel("Mean Realised T2T (minutes)")
    ax.set_title("Scenario Breakdown — Normal vs Peak vs Monsoon vs High Demand", fontsize=12.5, fontweight="bold", pad=14)
    ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT, fontsize=8.5, ncol=2)
    _stamp_simulated(fig, n_cases, seed_label)
    fig.tight_layout(rect=[0, 0.03, 1, 0.93])
    fig.savefig(path, dpi=160, facecolor=BG)
    plt.close(fig)


def _plot_sensitivity(path: Path, rows: list[dict[str, Any]], n_cases: int, seed_label: str) -> None:
    params_to_plot = [
        "reporting_delay_minutes",
        "false_positive_rate",
        "hospital_outage_rate",
        "flood_severity_minutes",
        "background_demand_rate",
        "backup_rejection_rate",
    ]
    fig, axes = plt.subplots(2, 3, figsize=(13.2, 7.2), facecolor=BG)
    for ax, param in zip(axes.flat, params_to_plot):
        _style_ax(ax)
        sub = [r for r in rows if r["parameter"] == param]
        if not sub:
            ax.set_visible(False)
            continue
        label = sub[0]["parameter_label"]
        for strat, color in [("Baseline C (Latest Report)", BLUE), ("ReadyReach", GOLD)]:
            pts = sorted([(r["value"], r["mean_t2t_min"]) for r in sub if r["strategy"] == strat])
            if pts:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", linewidth=2, color=color, label=strat)
        ax.set_title(label, fontsize=10, fontweight="bold")
        ax.set_ylabel("Mean T2T (m)", fontsize=8.5)
        ax.tick_params(labelsize=8)
    axes.flat[0].legend(facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT, fontsize=7.5)
    fig.suptitle(
        "Sensitivity Sweeps — ReadyReach vs Latest-Report Dashboard",
        fontsize=12.5,
        fontweight="bold",
        color=TEXT,
        x=0.02,
        y=0.96,
        ha="left",
    )
    _stamp_simulated(fig, n_cases, seed_label)
    fig.tight_layout(rect=[0, 0.03, 1, 0.905])
    fig.savefig(path, dpi=150, facecolor=BG)
    plt.close(fig)


def _plot_decision_flip(path: Path, flip_grid: dict[str, Any]) -> None:
    ages = flip_grid["ages"]
    gaps = flip_grid["eta_gaps"]
    matrix = flip_grid["matrix"]

    fig, ax = plt.subplots(figsize=(9.6, 5.3), facecolor=BG)
    _style_ax(ax)
    im = ax.imshow(
        matrix,
        origin="lower",
        aspect="auto",
        extent=[min(gaps) - 0.5, max(gaps) + 0.5, min(ages) - 2.5, max(ages) + 2.5],
        interpolation="nearest",
        vmin=0.5,
        vmax=2.5,
        cmap=matplotlib.colors.ListedColormap(["#2563eb", GOLD]),
    )
    cbar = fig.colorbar(im, ax=ax, ticks=[1, 2])
    cbar.ax.set_yticklabels(["H1 Selected\n(7m, aging CT)", "H2 Selected\n(7m + ΔETA, fresh)"], color=TEXT, fontsize=8.5)
    cbar.outline.set_edgecolor(GRID)
    ax.set_xlabel("H2 extra ambulance ETA vs H1 (minutes)")
    ax.set_ylabel("H1 CT report age (minutes)")
    ax.set_title("Decision-Flip Policy Sensitivity — H1 CT Age vs H2 Extra ETA", fontsize=12, fontweight="bold", pad=12)
    _stamp_simulated(fig, len(ages) * len(gaps), "deterministic H1/H2 policy grid")
    fig.tight_layout(rect=[0, 0.03, 1, 0.93])
    fig.savefig(path, dpi=160, facecolor=BG)
    plt.close(fig)
