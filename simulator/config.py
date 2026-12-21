from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESOURCES_YAML = REPO_ROOT / "readyreach_v4" / "configs" / "resources.yaml"
DEFAULT_PATHWAYS_YAML = REPO_ROOT / "readyreach_v4" / "configs" / "pathways.yaml"
DEFAULT_HOSPITALS_JSON = REPO_ROOT / "data" / "demo_hospitals.json"
DEFAULT_SCENARIOS_YAML = REPO_ROOT / "data" / "demo_scenarios.yaml"
DEFAULT_ROUTE_CACHE_JSON = REPO_ROOT / "data" / "route_cache" / "ghatkopar_routes.json"
DEFAULT_OUTPUT_ROOT = REPO_ROOT / "simulator" / "outputs"

ALL_REGIMES = ("normal", "peak", "monsoon", "high_demand")


@dataclass(frozen=True)
class SimParams:
    """All simulation assumptions (clearly synthetic / configurable)."""

    # Reporting / observation imperfections
    report_interval_minutes: float = 12.0
    reporting_delay_minutes: float = 4.0
    missing_report_rate: float = 0.14
    false_positive_rate: float = 0.08   # Reports available when hidden truth is unavailable
    false_negative_rate: float = 0.03   # Reports unavailable when hidden truth is available
    comm_outage_rate: float = 0.10      # Probability a hospital experiences a temporary reporting outage
    portal_response_delay_minutes: float = 2.0
    hospital_ack_rate: float = 0.78     # Probability hospital sends PREPARING/READY ack when alerted

    # Hidden truth dynamics
    hospital_outage_rate: float = 0.18
    diversion_prob_base: float = 0.10
    background_demand_rate: float = 0.35  # Background arrivals per minute per hospital
    resource_scarcity_scale: float = 1.0  # < 1.0 makes consumables scarcer
    mid_drive_flip_prob: float = 0.09     # Probability a resource flips during ambulance drive

    # Routing / flood / ETA noise
    traffic_multiplier: float = 1.0
    flood_severity_minutes: float = 4.0
    eta_noise_std_fraction: float = 0.12
    backup_rejection_rate: float = 0.0    # Sensitivity parameter; 0.0 = backup accepts if capable

    # Engine tuning overrides (applied ONLY to copied EngineConfig — never mutates YAML)
    age_risk_ceiling_override: float | None = None
    stale_eta_tolerance_override: float | None = None

    # Warmup handover history for Beta-Binomial reliability (>= 10 obs/hospital/pathway)
    include_warmup_history: bool = True
    warmup_cases_per_hospital: int = 12

    # Inter-arrival spacing inside each seed (tighter -> concurrent overlapping ambulances!)
    mean_interarrival_minutes: float = 7.0

    # Secondary transfer fallback assumption (disclosed explicitly)
    no_backup_escalation_minutes: float = 30.0
    turnaround_minutes: float = 10.0

    # Bootstrap CI config
    bootstrap_resamples: int = 2000


@dataclass(frozen=True)
class PresetConfig:
    name: str
    train_seeds: list[int] = field(default_factory=lambda: list(range(100, 120)))
    eval_seeds: list[int] = field(default_factory=lambda: list(range(200, 250)))
    cases_per_seed: int = 20
    run_ablations: bool = True
    run_sweeps: bool = True
    params: SimParams = field(default_factory=SimParams)


def get_preset(name: str, cases_per_seed_override: int | None = None) -> PresetConfig:
    if name == "full_eval":
        cfg = PresetConfig(
            name="full_eval",
            train_seeds=list(range(100, 120)),   # 20 seeds (tuning only)
            eval_seeds=list(range(200, 250)),    # 50 held-out seeds * 20 = 1,000 incidents
            cases_per_seed=cases_per_seed_override or 20,
            run_ablations=True,
            run_sweeps=True,
        )
    elif name == "quick_demo":
        cfg = PresetConfig(
            name="quick_demo",
            train_seeds=list(range(100, 105)),
            eval_seeds=list(range(200, 210)),    # 10 held-out seeds * 20 = 200 incidents
            cases_per_seed=cases_per_seed_override or 20,
            run_ablations=True,
            run_sweeps=True,
        )
    else:
        raise ValueError(f"Unknown preset '{name}'; choose 'quick_demo' or 'full_eval'")
    return cfg


REGIME_MODIFIERS: dict[str, dict[str, float]] = {
    "normal": {
        "traffic_mult": 1.0,
        "flood_active": 0.0,
        "outage_mult": 0.85,
        "diversion_mult": 0.80,
        "demand_mult": 0.80,
        "interarrival_mult": 1.15,
    },
    "peak": {
        "traffic_mult": 1.25,
        "flood_active": 0.0,
        "outage_mult": 1.0,
        "diversion_mult": 1.15,
        "demand_mult": 1.15,
        "interarrival_mult": 0.90,
    },
    "monsoon": {
        "traffic_mult": 1.40,
        "flood_active": 1.0,
        "outage_mult": 1.30,
        "diversion_mult": 1.35,
        "demand_mult": 1.25,
        "interarrival_mult": 0.85,
    },
    "high_demand": {
        "traffic_mult": 1.20,
        "flood_active": 0.0,
        "outage_mult": 1.35,
        "diversion_mult": 1.75,
        "demand_mult": 1.75,
        "interarrival_mult": 0.55,
    },
}
