from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Tuple

import yaml

from .models import ConditionalRequirement, PathwayConfig, ResourceDefinition


@dataclass(frozen=True)
class EngineConfig:
    static_capabilities: Mapping[str, Mapping[str, Any]]
    resources: Mapping[str, ResourceDefinition]
    pathways: Mapping[str, PathwayConfig]
    scoring: Mapping[str, Any]


def _read_yaml(path: str | Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Configuration root must be a YAML object: {path}")
    return data


def load_config(resources_path: str | Path, pathways_path: str | Path) -> EngineConfig:
    resource_doc = _read_yaml(resources_path)
    pathway_doc = _read_yaml(pathways_path)

    static_caps = resource_doc.get("static_capabilities", {})
    raw_resources = resource_doc.get("resources", {})
    if not static_caps or not raw_resources:
        raise ValueError("resources.yaml must define static_capabilities and resources")

    resources: Dict[str, ResourceDefinition] = {}
    for resource_id, raw in raw_resources.items():
        value_type = raw.get("value_type")
        kind = raw.get("kind")
        if value_type not in {"boolean", "count"}:
            raise ValueError(f"Resource '{resource_id}' has invalid value_type '{value_type}'")
        if kind not in {"flag", "consumable", "serial"}:
            raise ValueError(f"Resource '{resource_id}' has invalid kind '{kind}'")
        if (kind == "flag") != (value_type == "boolean"):
            raise ValueError(
                f"Resource '{resource_id}': flag resources must be boolean; consumable/serial must be count"
            )
        ttl = float(raw.get("default_ttl_minutes", 0))
        service = float(raw.get("default_service_minutes", 0))
        if ttl <= 0:
            raise ValueError(f"Resource '{resource_id}' must have a positive TTL")
        if kind == "serial" and service <= 0:
            raise ValueError(f"Serial resource '{resource_id}' needs positive default_service_minutes")
        available_boolean_value = raw.get("available_boolean_value", True)
        if not isinstance(available_boolean_value, bool):
            raise ValueError(f"Resource '{resource_id}' available_boolean_value must be boolean")
        resources[resource_id] = ResourceDefinition(
            resource_id=resource_id,
            value_type=value_type,
            kind=kind,
            default_ttl_minutes=ttl,
            default_service_minutes=service,
            available_boolean_value=available_boolean_value,
            description=str(raw.get("description", "")),
        )

    pathways: Dict[str, PathwayConfig] = {}
    raw_pathways = pathway_doc.get("pathways", {})
    if not raw_pathways:
        raise ValueError("pathways.yaml must define at least one pathway")

    for pathway_id, raw in raw_pathways.items():
        required_static = tuple(raw.get("required_static", []))
        required_live = tuple(raw.get("required_live", []))
        flags = raw.get("intake_flags", {})
        if any(not isinstance(value, bool) for value in flags.values()):
            raise ValueError(f"All intake flag defaults for {pathway_id} must be boolean")

        unknown_static = set(required_static) - set(static_caps)
        unknown_live = set(required_live) - set(resources)
        if unknown_static:
            raise ValueError(
                f"Pathway {pathway_id} references undefined static capability(s): {sorted(unknown_static)}"
            )
        if unknown_live:
            raise ValueError(
                f"Pathway {pathway_id} references undefined live resource(s): {sorted(unknown_live)}"
            )

        conditionals = []
        for item in raw.get("conditional_requirements", []):
            req_type = item.get("type")
            key = item.get("key")
            when_flag = item.get("when_flag")
            if req_type not in {"static", "live"}:
                raise ValueError(f"{pathway_id}: conditional requirement type must be static or live")
            if when_flag not in flags:
                raise ValueError(
                    f"{pathway_id}: conditional '{key}' references undeclared intake flag '{when_flag}'"
                )
            if req_type == "static" and key not in static_caps:
                raise ValueError(f"{pathway_id}: unknown conditional static capability '{key}'")
            if req_type == "live" and key not in resources:
                raise ValueError(f"{pathway_id}: unknown conditional live resource '{key}'")
            conditionals.append(ConditionalRequirement(req_type, key, when_flag))

        prep = float(raw.get("prep_minutes_default", 0))
        tolerance = float(raw.get("stale_resource_eta_tolerance_minutes", 0))
        if prep < 0 or tolerance < 0:
            raise ValueError(f"{pathway_id}: prep and stale tolerance cannot be negative")
        pathways[pathway_id] = PathwayConfig(
            pathway_id=pathway_id,
            time_critical=bool(raw.get("time_critical", False)),
            required_static=required_static,
            required_live=required_live,
            intake_flags=dict(flags),
            conditional_requirements=tuple(conditionals),
            prep_minutes_default=prep,
            stale_resource_eta_tolerance_minutes=tolerance,
        )

    scoring = pathway_doc.get("scoring", {})
    _validate_scoring(scoring)
    return EngineConfig(static_caps, resources, pathways, scoring)


def _validate_scoring(scoring: Mapping[str, Any]) -> None:
    for key in (
        "turnaround_minutes",
        "missing_observation_risk",
        "unknown_static_only_risk",
        "age_risk_floor",
        "age_risk_ceiling",
        "age_risk_ramp_ttl_multiplier",
        "reliability_min_observations",
        "reliability_prior_redirects",
        "reliability_prior_non_redirects",
    ):
        if key not in scoring:
            raise ValueError(f"Missing scoring configuration: {key}")
    if not 0 <= float(scoring["age_risk_floor"]) <= float(scoring["age_risk_ceiling"]) <= 1:
        raise ValueError("Age risk floor/ceiling must satisfy 0 <= floor <= ceiling <= 1")
    for key in ("missing_observation_risk", "unknown_static_only_risk"):
        if not 0 <= float(scoring[key]) <= 1:
            raise ValueError(f"{key} must be between 0 and 1")
