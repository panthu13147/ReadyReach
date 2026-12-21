from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from readyreach import load_config

from app.services.config_validator import (
    load_and_validate_all,
    validate_hospitals_fixture,
    validate_resource_value,
    validate_scoring_extended,
)
from app.settings import load_settings


def test_real_configs_and_fixtures_validate_cleanly():
    s = load_settings()
    cfg, hdoc, sdoc = load_and_validate_all(
        s.resources_config_path,
        s.pathways_config_path,
        s.hospitals_fixture_path,
        s.scenarios_config_path,
    )
    assert len(hdoc["hospitals"]) == 4
    assert {h["hospital_id"] for h in hdoc["hospitals"]} == {"H1", "H2", "H3", "H4"}
    assert cfg.pathways["STROKE"].stale_resource_eta_tolerance_minutes == 12.0
    assert sdoc["scenarios"]["canonical_stroke_monsoon"]["sim_start_utc"] == "2026-12-21T13:00:00Z"


def test_invalid_scoring_parameter_fails_extended_validation(tmp_path: Path):
    s = load_settings()
    pdoc = yaml.safe_load(s.pathways_config_path.read_text(encoding="utf-8"))
    pdoc["scoring"]["prealert_timeout_risk"] = 1.5
    bad_pathways = tmp_path / "pathways.yaml"
    bad_pathways.write_text(yaml.safe_dump(pdoc), encoding="utf-8")
    cfg = load_config(s.resources_config_path, bad_pathways)
    with pytest.raises(ValueError, match="prealert_timeout_risk"):
        validate_scoring_extended(cfg)


def test_invalid_source_tier_in_scoring_fails_validation(tmp_path: Path):
    s = load_settings()
    pdoc = yaml.safe_load(s.pathways_config_path.read_text(encoding="utf-8"))
    pdoc["scoring"]["source_tier_risk_adjustment"]["TIER_99"] = 0.2
    bad_pathways = tmp_path / "pathways.yaml"
    bad_pathways.write_text(yaml.safe_dump(pdoc), encoding="utf-8")
    cfg = load_config(s.resources_config_path, bad_pathways)
    with pytest.raises(ValueError, match="TIER_99"):
        validate_scoring_extended(cfg)


def test_negative_no_backup_redirect_fails_validation(tmp_path: Path):
    s = load_settings()
    pdoc = yaml.safe_load(s.pathways_config_path.read_text(encoding="utf-8"))
    pdoc["scoring"]["no_backup_redirect_minutes"] = -5
    bad_pathways = tmp_path / "pathways.yaml"
    bad_pathways.write_text(yaml.safe_dump(pdoc), encoding="utf-8")
    cfg = load_config(s.resources_config_path, bad_pathways)
    with pytest.raises(ValueError, match="no_backup_redirect_minutes"):
        validate_scoring_extended(cfg)


def test_unknown_resource_reference_in_pathway_fails_startup(tmp_path: Path):
    s = load_settings()
    pdoc = yaml.safe_load(s.pathways_config_path.read_text(encoding="utf-8"))
    pdoc["pathways"]["STROKE"]["required_live"].append("nonexistent_scanner")
    bad_pathways = tmp_path / "pathways.yaml"
    bad_pathways.write_text(yaml.safe_dump(pdoc), encoding="utf-8")
    with pytest.raises(ValueError, match="undefined live resource"):
        load_and_validate_all(
            s.resources_config_path,
            bad_pathways,
            s.hospitals_fixture_path,
            s.scenarios_config_path,
        )


def test_invalid_conditional_type_fails_startup(tmp_path: Path):
    s = load_settings()
    pdoc = yaml.safe_load(s.pathways_config_path.read_text(encoding="utf-8"))
    pdoc["pathways"]["STROKE"]["conditional_requirements"][0]["type"] = "bogus"
    bad_pathways = tmp_path / "pathways.yaml"
    bad_pathways.write_text(yaml.safe_dump(pdoc), encoding="utf-8")
    with pytest.raises(ValueError, match="static or live"):
        load_and_validate_all(
            s.resources_config_path,
            bad_pathways,
            s.hospitals_fixture_path,
            s.scenarios_config_path,
        )


def test_undeclared_intake_flag_fails_startup(tmp_path: Path):
    s = load_settings()
    pdoc = yaml.safe_load(s.pathways_config_path.read_text(encoding="utf-8"))
    pdoc["pathways"]["STROKE"]["conditional_requirements"][0]["when_flag"] = "undeclared_flag"
    bad_pathways = tmp_path / "pathways.yaml"
    bad_pathways.write_text(yaml.safe_dump(pdoc), encoding="utf-8")
    with pytest.raises(ValueError, match="undeclared intake flag"):
        load_and_validate_all(
            s.resources_config_path,
            bad_pathways,
            s.hospitals_fixture_path,
            s.scenarios_config_path,
        )


def test_resource_value_type_checks():
    s = load_settings()
    cfg = load_config(s.resources_config_path, s.pathways_config_path)
    assert validate_resource_value("ct_scanner", 1, cfg) == 1
    assert validate_resource_value("diversion_active", False, cfg) is False
    with pytest.raises(ValueError, match="non-negative integer"):
        validate_resource_value("ct_scanner", True, cfg)
    with pytest.raises(ValueError, match="boolean"):
        validate_resource_value("diversion_active", 0, cfg)
    with pytest.raises(ValueError, match="Unknown resource_id"):
        validate_resource_value("made_up", 1, cfg)


def test_hospital_fixture_requires_synthetic_flag():
    s = load_settings()
    cfg, hdoc, _ = load_and_validate_all(
        s.resources_config_path,
        s.pathways_config_path,
        s.hospitals_fixture_path,
        s.scenarios_config_path,
    )
    hdoc["hospitals"][0]["synthetic"] = False
    with pytest.raises(ValueError, match="synthetic=true"):
        validate_hospitals_fixture(hdoc, cfg)
