from __future__ import annotations

import inspect
from dataclasses import replace
from pathlib import Path

from simulator.__main__ import run_simulation_pipeline
from simulator.config import PresetConfig, SimParams, get_preset
from simulator.experiments.metrics import summarize_outcomes_by_strategy
from simulator.experiments.runner import (
    ExperimentRunner,
    build_scenario_tape,
    evaluate_tape_for_policy,
    load_engine_config,
)
from simulator.models.truth import is_hospital_ready_in_truth
from simulator.strategies.policies import (
    DecisionPolicy,
    ReadyReachPolicy,
    ablation_strategies,
    core_strategies,
    is_pathway_fresh,
)
from simulator.types import ObservedHospitalBundle


def test_truth_observation_isolation_contract():
    """No DecisionPolicy.select signature may accept TruthState, and ObservedBundle holds none."""
    sig = inspect.signature(DecisionPolicy.select)
    param_names = set(sig.parameters.keys())
    assert "truth" not in param_names
    assert "truth_state" not in param_names
    assert "observed" in param_names

    cfg = load_engine_config()
    tape = build_scenario_tape(200, "eval", 5, cfg, SimParams())
    obs = tape.incidents[0].observed
    assert isinstance(obs, ObservedHospitalBundle)
    for field_name in vars(obs):
        assert "truth" not in field_name.lower()


def test_policy_never_receives_truth_object_at_runtime():
    cfg = load_engine_config()
    tape = build_scenario_tape(201, "eval", 4, cfg, SimParams())
    seen_types = []

    class SpyPolicy(ReadyReachPolicy):
        def select(self, incident_id, pathway_id, intake_flags, dispatch_time, observed, ledger, config):
            seen_types.append(type(observed))
            assert not hasattr(observed, "truth_at_arrival")
            assert not hasattr(observed, "true_resources")
            return super().select(
                incident_id, pathway_id, intake_flags, dispatch_time, observed, ledger, config
            )

    outcomes = evaluate_tape_for_policy(tape, SpyPolicy(), cfg, SimParams())
    assert len(outcomes) == 4
    assert all(t is ObservedHospitalBundle for t in seen_types)


def test_determinism_and_identical_scenario_tapes_across_strategies():
    cfg = load_engine_config()
    p = SimParams()
    tape_a = build_scenario_tape(205, "eval", 8, cfg, p)
    tape_b = build_scenario_tape(205, "eval", 8, cfg, p)
    assert [i.incident_id for i in tape_a.incidents] == [i.incident_id for i in tape_b.incidents]
    assert [i.realised_origin_etas for i in tape_a.incidents] == [
        i.realised_origin_etas for i in tape_b.incidents
    ]

    runner = ExperimentRunner(cfg)
    strats = core_strategies()
    out1 = runner.run_policies([tape_a], strats, p)
    out2 = runner.run_policies([tape_b], strats, p)
    assert out1 == out2


def test_train_and_held_out_seed_separation():
    full = get_preset("full_eval")
    assert set(full.train_seeds).isdisjoint(set(full.eval_seeds))
    assert min(full.train_seeds) == 100 and max(full.train_seeds) == 119
    assert min(full.eval_seeds) == 200 and max(full.eval_seeds) == 249
    assert len(full.eval_seeds) * full.cases_per_seed == 1000


def test_ground_truth_arrival_redirection_and_backup_rejection():
    cfg = load_engine_config()
    # Force high outage & 100% backup rejection so redirection & escalation paths are exercised.
    p = SimParams(hospital_outage_rate=0.75, diversion_prob_base=0.5, backup_rejection_rate=1.0)
    tape = build_scenario_tape(202, "eval", 10, cfg, p)
    outcomes = evaluate_tape_for_policy(tape, core_strategies()[0], cfg, p)
    redirected = [o for o in outcomes if o.redirected]
    assert redirected, "Expected at least one redirection under high outage rate"
    for r in redirected:
        assert r.secondary_transfer_delay_minutes >= p.turnaround_minutes + p.no_backup_escalation_minutes
        assert r.backup_rejected is True


def test_background_arrivals_and_travel_time_noise():
    cfg = load_engine_config()
    low_bg = build_scenario_tape(203, "eval", 10, cfg, SimParams(background_demand_rate=0.05))
    high_bg = build_scenario_tape(203, "eval", 10, cfg, SimParams(background_demand_rate=1.20))

    low_q = sum(
        sum(h.background_serial_queue_minutes.values())
        for i in low_bg.incidents
        for h in i.truth_at_dispatch.hospitals.values()
    )
    high_q = sum(
        sum(h.background_serial_queue_minutes.values())
        for i in high_bg.incidents
        for h in i.truth_at_dispatch.hospitals.values()
    )
    assert high_q > low_q

    # Confirm realised travel times deviate from base scenario matrix due to noise.
    noisy = build_scenario_tape(204, "eval", 10, cfg, SimParams(eta_noise_std_fraction=0.25))
    diffs = sum(
        1
        for i in noisy.incidents
        if i.realised_origin_etas != i.observed.scenario_origin_etas
    )
    assert diffs > 0


def test_hidden_truth_checker_catches_diversion_and_depleted_consumables():
    cfg = load_engine_config()
    tape = build_scenario_tape(206, "eval", 1, cfg, SimParams())
    snap = tape.incidents[0].truth_at_dispatch.hospitals["H1"]
    diverted = replace(snap, true_diversion=True)
    ok, reason, _ = is_hospital_ready_in_truth(
        diverted, ["emergency_resuscitation"], ["ct_scanner"], cfg
    )
    assert ok is False and reason == "diversion_active"

    ok2, reason2, _ = is_hospital_ready_in_truth(
        replace(snap, true_diversion=False, true_resources={**snap.true_resources, "icu_beds": 1}),
        ["critical_care"],
        ["icu_beds"],
        cfg,
        consumable_used_by_concurrent={"icu_beds": 1},
    )
    assert ok2 is False and reason2 == "depleted:icu_beds"


def test_ablations_and_bootstrap_ci_generation():
    cfg = load_engine_config()
    p = SimParams(bootstrap_resamples=200)
    runner = ExperimentRunner(cfg)
    tapes = runner.build_tapes([200, 201, 202], "eval", 6, p)
    ab_out = runner.run_policies(tapes, ablation_strategies(), p)
    rows, seed_rows = summarize_outcomes_by_strategy(ab_out, bootstrap_resamples=200)
    names = {r["strategy"] for r in rows}
    assert names == {
        "ReadyReach (Full)",
        "no_freshness",
        "no_ledger",
        "no_prep_ack",
        "no_monsoon_routing",
        "no_reliability",
    }
    assert len(seed_rows) == 6 * 3
    for r in rows:
        assert r["mean_t2t_ci_low"] <= r["mean_t2t_min"] <= r["mean_t2t_ci_high"]


def test_pathway_freshness_checks_only_required_live_resources():
    from datetime import timedelta

    from readyreach import ResourceObservation

    cfg = load_engine_config()
    tape = build_scenario_tape(207, "eval", 1, cfg, SimParams())
    inc = tape.incidents[0]
    t0 = inc.dispatch_time
    # Build an observed bundle where H1 has fresh STROKE live resources,
    # even though unrelated resources are missing/stale.
    h1_base = inc.observed.observed_hospitals[0]
    h1_patched = replace(
        h1_base,
        resource_observations={
            "ct_scanner": ResourceObservation(1, "TIER_2", "SIM", t0 - timedelta(minutes=2)),
            "stroke_team_available": ResourceObservation(True, "TIER_2", "SIM", t0 - timedelta(minutes=2)),
            "diversion_active": ResourceObservation(False, "TIER_2", "SIM", t0 - timedelta(minutes=2)),
            "cath_lab": ResourceObservation(0, "TIER_3", "SIM", t0 - timedelta(minutes=90)),
        },
    )
    obs = replace(inc.observed, observed_hospitals=(h1_patched,))
    assert is_pathway_fresh(obs, h1_patched.hospital_id, "STROKE", {}, t0, cfg) is True
    assert is_pathway_fresh(obs, h1_patched.hospital_id, "STEMI", {}, t0, cfg) is False


def test_pipeline_exports_all_required_artifacts(tmp_path: Path):
    preset = PresetConfig(
        name="unit_tiny",
        train_seeds=[100, 101],
        eval_seeds=[200, 201],
        cases_per_seed=5,
        run_ablations=True,
        run_sweeps=True,
        params=SimParams(bootstrap_resamples=100),
    )
    out = tmp_path / "run_out"
    summary = run_simulation_pipeline(preset, out)
    assert summary["status"] == "COMPLETED"
    assert summary["label"] == "SIMULATED RESULTS"
    assert summary["total_held_out_cases"] == 10
    expected = {
        "simulation_summary.json",
        "scenario_parameters.yaml",
        "metrics_by_strategy.csv",
        "metrics_by_seed.csv",
        "ablation_results.csv",
        "sensitivity_results.csv",
        "strategy_t2t_comparison.png",
        "redirections_comparison.png",
        "ablation_results.png",
        "normal_vs_monsoon.png",
        "sensitivity_sweeps.png",
        "decision_flip_heatmap.png",
    }
    assert expected.issubset({p.name for p in out.iterdir()})
