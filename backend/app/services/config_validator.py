from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from readyreach import EngineConfig, load_config

ALLOWED_SOURCE_TIERS = {"TIER_1", "TIER_2", "TIER_3", "TIER_4"}
ALLOWED_COMBINATIONS = {"noisy_or"}


def _require_unit_interval(scoring: dict[str, Any], key: str) -> None:
    if key not in scoring:
        raise ValueError(f"Missing scoring parameter: {key}")
    value = float(scoring[key])
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"Scoring parameter '{key}' must be in [0, 1], got {value}")


def _require_non_negative(scoring: dict[str, Any], key: str) -> None:
    if key not in scoring:
        raise ValueError(f"Missing scoring parameter: {key}")
    value = float(scoring[key])
    if value < 0.0:
        raise ValueError(f"Scoring parameter '{key}' must be >= 0, got {value}")


def validate_scoring_extended(config: EngineConfig) -> None:
    """Supplemental startup validation outside untouched readyreach_v4/."""
    scoring = dict(config.scoring)
    _require_non_negative(scoring, "turnaround_minutes")
    _require_non_negative(scoring, "no_backup_redirect_minutes")
    _require_unit_interval(scoring, "missing_observation_risk")
    _require_unit_interval(scoring, "unknown_static_only_risk")
    _require_unit_interval(scoring, "age_risk_floor")
    _require_unit_interval(scoring, "age_risk_ceiling")
    _require_unit_interval(scoring, "scarce_consumable_risk_bump")
    _require_unit_interval(scoring, "prealert_timeout_risk")

    if float(scoring["age_risk_floor"]) > float(scoring["age_risk_ceiling"]):
        raise ValueError("age_risk_floor cannot exceed age_risk_ceiling")
    if float(scoring["age_risk_ramp_ttl_multiplier"]) < 1.0:
        raise ValueError("age_risk_ramp_ttl_multiplier must be >= 1.0")
    if int(scoring.get("scarce_consumable_threshold", 0)) < 0:
        raise ValueError("scarce_consumable_threshold must be >= 0")

    min_obs = int(scoring["reliability_min_observations"])
    if min_obs < 1:
        raise ValueError("reliability_min_observations must be >= 1")
    if float(scoring["reliability_prior_redirects"]) < 0:
        raise ValueError("reliability_prior_redirects must be >= 0")
    if float(scoring["reliability_prior_non_redirects"]) < 0:
        raise ValueError("reliability_prior_non_redirects must be >= 0")
    if (
        float(scoring["reliability_prior_redirects"])
        + float(scoring["reliability_prior_non_redirects"])
        <= 0
    ):
        raise ValueError("Beta-Binomial prior sum must be > 0")

    combination = scoring.get("reliability_combination", "noisy_or")
    if combination not in ALLOWED_COMBINATIONS:
        raise ValueError(f"Unsupported reliability_combination: {combination}")

    tier_adj = scoring.get("source_tier_risk_adjustment")
    if not isinstance(tier_adj, dict) or not tier_adj:
        raise ValueError("source_tier_risk_adjustment must be a non-empty mapping")
    for tier, adj in tier_adj.items():
        if tier not in ALLOWED_SOURCE_TIERS:
            raise ValueError(f"Unknown source tier in scoring config: {tier}")
        if not 0.0 <= float(adj) <= 1.0:
            raise ValueError(f"source_tier_risk_adjustment[{tier}] must be in [0, 1]")


def validate_resource_value(
    resource_id: str, value: Any, config: EngineConfig
) -> bool | int:
    if resource_id not in config.resources:
        raise ValueError(f"Unknown resource_id: '{resource_id}'")
    definition = config.resources[resource_id]
    if definition.value_type == "boolean":
        if not isinstance(value, bool):
            raise ValueError(f"Resource '{resource_id}' requires a boolean value")
        return value
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"Resource '{resource_id}' requires a non-negative integer count")
    return value


def validate_hospitals_fixture(fixture: dict[str, Any], config: EngineConfig) -> None:
    hospitals = fixture.get("hospitals")
    if not isinstance(hospitals, list) or not hospitals:
        raise ValueError("demo_hospitals.json must define a non-empty 'hospitals' list")
    seen_ids: set[str] = set()
    for hospital in hospitals:
        hid = hospital.get("hospital_id")
        if not hid or hid in seen_ids:
            raise ValueError(f"Invalid or duplicate hospital_id in fixture: {hid}")
        seen_ids.add(hid)
        if not hospital.get("synthetic", False):
            raise ValueError(f"Hospital '{hid}' must be explicitly marked synthetic=true")
        loc = hospital.get("location") or {}
        if not (-90 <= float(loc.get("lat", 999)) <= 90 and -180 <= float(loc.get("lon", 999)) <= 180):
            raise ValueError(f"Hospital '{hid}' has invalid coordinates")
        for cap_key, cap_val in (hospital.get("static_capabilities") or {}).items():
            if cap_key not in config.static_capabilities:
                raise ValueError(f"Hospital '{hid}' references unknown static capability '{cap_key}'")
            if not isinstance(cap_val, bool):
                raise TypeError(f"Hospital '{hid}' static capability '{cap_key}' must be boolean")
        for pathway_id, prep in (hospital.get("prep_minutes_by_pathway") or {}).items():
            if pathway_id not in config.pathways:
                raise ValueError(f"Hospital '{hid}' references unknown pathway '{pathway_id}'")
            if float(prep) < 0:
                raise ValueError(f"Hospital '{hid}' prep minutes for '{pathway_id}' must be >= 0")
        for res_id, obs in (hospital.get("default_observations") or {}).items():
            validate_resource_value(res_id, obs.get("value"), config)
            if obs.get("source_tier") not in ALLOWED_SOURCE_TIERS:
                raise ValueError(f"Hospital '{hid}' observation '{res_id}' has invalid source_tier")
            if float(obs.get("age_minutes", -1)) < 0:
                raise ValueError(f"Hospital '{hid}' observation '{res_id}' age_minutes must be >= 0")


def validate_scenarios_doc(scenarios_doc: dict[str, Any], config: EngineConfig) -> None:
    if not scenarios_doc.get("origins"):
        raise ValueError("demo_scenarios.yaml must define origins")
    if not scenarios_doc.get("traffic_regimes"):
        raise ValueError("demo_scenarios.yaml must define traffic_regimes")
    scenarios = scenarios_doc.get("scenarios") or {}
    default_id = scenarios_doc.get("default_scenario")
    if default_id not in scenarios:
        raise ValueError(f"default_scenario '{default_id}' not found in scenarios")
    for sid, scenario in scenarios.items():
        if scenario.get("default_origin_id") not in scenarios_doc["origins"]:
            raise ValueError(f"Scenario '{sid}' references unknown default_origin_id")
        if scenario.get("default_traffic") not in scenarios_doc["traffic_regimes"]:
            raise ValueError(f"Scenario '{sid}' references unknown default_traffic")
        for res_map in (scenario.get("hospital_overrides") or {}).values():
            for res_id, obs in res_map.items():
                validate_resource_value(res_id, obs.get("value"), config)
                if obs.get("source_tier") not in ALLOWED_SOURCE_TIERS:
                    raise ValueError(f"Scenario '{sid}' override '{res_id}' has invalid source_tier")


def load_and_validate_all(
    resources_path: Path,
    pathways_path: Path,
    hospitals_fixture_path: Path,
    scenarios_config_path: Path,
) -> tuple[EngineConfig, dict[str, Any], dict[str, Any]]:
    config = load_config(resources_path, pathways_path)
    validate_scoring_extended(config)
    hospitals_doc = json.loads(hospitals_fixture_path.read_text(encoding="utf-8"))
    validate_hospitals_fixture(hospitals_doc, config)
    scenarios_doc = yaml.safe_load(scenarios_config_path.read_text(encoding="utf-8")) or {}
    validate_scenarios_doc(scenarios_doc, config)
    return config, hospitals_doc, scenarios_doc
