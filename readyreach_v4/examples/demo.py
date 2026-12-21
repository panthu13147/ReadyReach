from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import json

from readyreach import Hospital, MatchRequest, ResourceObservation, evaluate_match, load_config

ROOT = Path(__file__).resolve().parents[1]
CONFIG = load_config(ROOT / "configs/resources.yaml", ROOT / "configs/pathways.yaml")
NOW = datetime(2026, 12, 21, 13, 30, tzinfo=timezone.utc)


def observation(value, age_minutes: int) -> ResourceObservation:
    return ResourceObservation(
        value=value,
        source_tier="TIER_2",
        source="SIMULATED_HOSPITAL_PORTAL",
        observed_at=NOW - timedelta(minutes=age_minutes),
    )


def make_hospital(hospital_id: str, ct_value: int, ct_age: int, diversion: bool = False) -> Hospital:
    return Hospital(
        hospital_id=hospital_id,
        display_name=hospital_id,
        static_capabilities={
            "emergency_resuscitation": True,
            "ct_24x7": True,
            "acute_stroke_service": True,
        },
        resource_observations={
            "ct_scanner": observation(ct_value, ct_age),
            "stroke_team_available": observation(True, 2),
            "diversion_active": observation(diversion, 2),
        },
        prep_minutes_by_pathway={"STROKE": 10},
        static_registry_tier="TIER_3",
    )


def print_result(title, result):
    print(f"\n{title}")
    for label, candidate in (("Plan A", result.plan_a), ("Plan B", result.plan_b), ("Plan C", result.plan_c)):
        if candidate:
            print(
                f"{label}: {candidate.hospital_id} | "
                f"ETA {candidate.eta_minutes:.0f} + prep {candidate.prep_minutes:.0f} + "
                f"risk {candidate.readiness_risk:.2f} × redirect {candidate.redirect_cost_minutes:.0f} "
                f"= {candidate.risk_adjusted_t2t_minutes:.1f} min"
            )
            print(f"  {candidate.explanation}")
    if result.excluded:
        print("Excluded:", json.dumps(result.excluded, indent=2))
    for warning in result.warnings:
        print("Warning:", warning)


def main():
    hospitals = [
        make_hospital("H1", ct_value=1, ct_age=55),  # Stale; no response to confirmation ping.
        make_hospital("H2", ct_value=1, ct_age=2),   # Recently verified.
        make_hospital("H3", ct_value=1, ct_age=3),   # Verified backup.
    ]
    request = MatchRequest(
        incident_id="RR-DEMO-001",
        pathway_id="STROKE",
        now=NOW,
        eta_from_origin_minutes={"H1": 7, "H2": 17, "H3": 23},
        inter_hospital_eta_minutes={
            ("H1", "H2"): 8,
            ("H1", "H3"): 13,
            ("H2", "H1"): 8,
            ("H2", "H3"): 6,
            ("H3", "H2"): 6,
        },
    )
    result = evaluate_match(hospitals, request, CONFIG)
    print_result("SCENARIO 1 — H1 has stale CT status and does not respond", result)

    # The hospital confirmation ping returns an explicit current CT outage.
    hospitals[0].resource_observations["ct_scanner"] = observation(0, 1)
    result_down = evaluate_match(hospitals, request, CONFIG)
    print_result("SCENARIO 2 — H1 confirms CT scanner unavailable", result_down)


if __name__ == "__main__":
    main()
