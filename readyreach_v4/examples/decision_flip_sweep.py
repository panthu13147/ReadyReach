from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from readyreach import Hospital, MatchRequest, ResourceObservation, evaluate_match, load_config

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs"
OUTPUT.mkdir(exist_ok=True)
CONFIG = load_config(ROOT / "configs/resources.yaml", ROOT / "configs/pathways.yaml")
NOW = datetime(2026, 12, 21, 13, 30, tzinfo=timezone.utc)


def make_obs(value, age_minutes):
    return ResourceObservation(
        value=value,
        source_tier="TIER_2",
        source="SIMULATED_PORTAL",
        observed_at=NOW - timedelta(minutes=age_minutes),
    )


def build_hospital(hospital_id, ct_age):
    return Hospital(
        hospital_id=hospital_id,
        display_name=hospital_id,
        static_capabilities={
            "emergency_resuscitation": True,
            "ct_24x7": True,
            "acute_stroke_service": True,
        },
        resource_observations={
            "ct_scanner": make_obs(1, ct_age),
            "stroke_team_available": make_obs(True, 2),
            "diversion_active": make_obs(False, 2),
        },
        prep_minutes_by_pathway={"STROKE": 10},
    )


def main():
    ages = list(range(0, 181, 5))
    eta_gaps = list(range(0, 21, 1))
    records = []
    matrix = np.zeros((len(ages), len(eta_gaps)), dtype=int)

    for row, age in enumerate(ages):
        for col, gap in enumerate(eta_gaps):
            h1 = build_hospital("H1", age)
            h2 = build_hospital("H2", 2)
            request = MatchRequest(
                incident_id="RR-FLIP-SWEEP",
                pathway_id="STROKE",
                now=NOW,
                eta_from_origin_minutes={"H1": 7, "H2": 7 + gap},
                inter_hospital_eta_minutes={("H1", "H2"): 8, ("H2", "H1"): 8},
            )
            result = evaluate_match([h1, h2], request, CONFIG)
            winner = result.plan_a.hospital_id if result.plan_a else "NONE"
            matrix[row, col] = 1 if winner == "H1" else 2
            candidate_by_id = {c.hospital_id: c for c in result.ranked_candidates}
            h1_score = candidate_by_id.get("H1")
            h2_score = candidate_by_id.get("H2")
            records.append({
                "h1_ct_age_minutes": age,
                "h2_extra_eta_minutes": gap,
                "plan_a": winner,
                "h1_risk_adjusted_t2t": "" if h1_score is None else round(h1_score.risk_adjusted_t2t_minutes, 3),
                "h2_risk_adjusted_t2t": "" if h2_score is None else round(h2_score.risk_adjusted_t2t_minutes, 3),
                "h1_plan_a_restricted": "" if h1_score is None else h1_score.plan_a_restricted,
            })

    csv_path = OUTPUT / "decision_flip_sweep.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    fig, ax = plt.subplots(figsize=(10, 6))
    image = ax.imshow(
        matrix,
        origin="lower",
        aspect="auto",
        extent=[min(eta_gaps) - 0.5, max(eta_gaps) + 0.5, min(ages) - 2.5, max(ages) + 2.5],
        interpolation="nearest",
    )
    ax.set_xlabel("H2 extra ambulance ETA compared with H1 (minutes)")
    ax.set_ylabel("H1 CT report age (minutes)")
    ax.set_title("ReadyReach decision-flip sensitivity — simulated H1/H2 stroke case")
    colorbar = fig.colorbar(image, ax=ax, ticks=[1, 2])
    colorbar.ax.set_yticklabels(["H1 selected", "H2 selected"])
    ax.text(
        0.01,
        -0.20,
        "Illustrative prototype parameters only. The stale-essential ETA tolerance is a configurable policy, not a clinical standard.",
        transform=ax.transAxes,
        fontsize=8,
        wrap=True,
    )
    fig.tight_layout()
    png_path = OUTPUT / "decision_flip_sweep.png"
    fig.savefig(png_path, dpi=180, bbox_inches="tight")
    print(f"Wrote {csv_path}")
    print(f"Wrote {png_path}")


if __name__ == "__main__":
    main()
