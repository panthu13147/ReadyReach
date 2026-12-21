from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from readyreach import (
    EngineConfig,
    HandoverHistory,
    InboundCommitment,
    InboundLedger,
    load_config,
)

from ..config import (
    ALL_REGIMES,
    DEFAULT_PATHWAYS_YAML,
    DEFAULT_RESOURCES_YAML,
    REGIME_MODIFIERS,
    SimParams,
)
from ..models.observation import generate_observations
from ..models.routes import RouteScenario
from ..models.truth import (
    evolve_truth_for_arrival,
    is_hospital_ready_in_truth,
    load_hospital_fixtures,
    sample_truth_state,
    sample_warmup_histories,
)
from ..strategies.policies import DecisionPolicy, active_requirements
from ..types import CaseOutcome, IncidentRecord, ScenarioTape

PATHWAY_MIX: tuple[tuple[str, dict[str, bool], float], ...] = (
    ("STROKE", {}, 0.28),
    ("STROKE", {"neuro_intervention_selected": True}, 0.06),
    ("STEMI", {"primary_pci_selected": True}, 0.18),
    ("CARDIAC_ARREST", {"critical_care_required": True}, 0.16),
    ("TRAUMA", {"blood_support_required": True, "critical_care_required": True}, 0.14),
    ("OBSTETRIC", {"operative_delivery_required": True}, 0.10),
    ("PAEDIATRIC", {"picu_required": True}, 0.08),
)


def apply_engine_overrides(base_config: EngineConfig, params: SimParams) -> EngineConfig:
    """Return a shallow-copied EngineConfig with sweep overrides; never mutates YAML."""
    scoring = dict(base_config.scoring)
    pathways = dict(base_config.pathways)
    if params.age_risk_ceiling_override is not None:
        floor = float(scoring["age_risk_floor"])
        scoring["age_risk_ceiling"] = max(floor, min(1.0, float(params.age_risk_ceiling_override)))
    if params.stale_eta_tolerance_override is not None:
        tol = max(0.0, float(params.stale_eta_tolerance_override))
        pathways = {
            pid: replace(p, stale_resource_eta_tolerance_minutes=tol)
            for pid, p in pathways.items()
        }
    return EngineConfig(
        static_capabilities=base_config.static_capabilities,
        resources=base_config.resources,
        pathways=pathways,
        scoring=scoring,
    )


def load_engine_config() -> EngineConfig:
    return load_config(DEFAULT_RESOURCES_YAML, DEFAULT_PATHWAYS_YAML)


def _sample_pathway(rng: random.Random) -> tuple[str, dict[str, bool]]:
    r = rng.random()
    acc = 0.0
    for pid, flags, weight in PATHWAY_MIX:
        acc += weight
        if r <= acc:
            return pid, dict(flags)
    return PATHWAY_MIX[0][0], dict(PATHWAY_MIX[0][1])


def build_scenario_tape(
    seed: int,
    split: str,
    cases_per_seed: int,
    config: EngineConfig,
    params: SimParams,
    route_scenario: RouteScenario | None = None,
    regime_override: str | None = None,
) -> ScenarioTape:
    """Build an immutable deterministic tape shared identically by all strategies."""
    rng = random.Random(seed)
    routes = route_scenario or RouteScenario()
    hospitals = load_hospital_fixtures()
    warmup = sample_warmup_histories(hospitals, config, params, rng)

    t = datetime(2026, 12, 21, 13, 0, tzinfo=UTC)
    # Assign balanced regimes across the seed unless overridden for a regime test.
    incidents: list[IncidentRecord] = []

    for idx in range(cases_per_seed):
        regime = regime_override or ALL_REGIMES[(seed + idx) % len(ALL_REGIMES)]
        mod = REGIME_MODIFIERS[regime]
        step_min = max(1.5, rng.expovariate(1.0 / max(1.0, params.mean_interarrival_minutes * mod["interarrival_mult"])))
        if idx > 0:
            t = t + timedelta(minutes=step_min)

        origin_id = rng.choice(routes.origin_ids)
        pathway_id, intake_flags = _sample_pathway(rng)

        norm_o, norm_i = routes.normal_matrices(origin_id)
        scen_o, scen_i = routes.scenario_matrices(
            origin_id, regime, params.traffic_multiplier, params.flood_severity_minutes
        )
        real_o, real_i = routes.sample_realised_etas(
            origin_id,
            regime,
            params.traffic_multiplier,
            params.flood_severity_minutes,
            params.eta_noise_std_fraction,
            rng,
        )

        truth_d = sample_truth_state(t, regime, hospitals, config, params, rng)
        truth_arr = {
            hid: evolve_truth_for_arrival(
                truth_d, t + timedelta(minutes=real_o[hid]), config, params, rng
            )
            for hid in truth_d.hospitals
        }
        truth_bak = {
            (src, dst): evolve_truth_for_arrival(
                truth_arr[src],
                t + timedelta(minutes=real_o[src] + params.turnaround_minutes + real_i[(src, dst)]),
                config,
                params,
                rng,
            )
            for (src, dst) in real_i
        }
        backup_rejected = {
            pair: (rng.random() < params.backup_rejection_rate) for pair in real_i
        }

        obs = generate_observations(
            truth=truth_d,
            config=config,
            params=params,
            normal_origin=norm_o,
            normal_inter=norm_i,
            scenario_origin=scen_o,
            scenario_inter=scen_i,
            histories=warmup,
            rng=rng,
        )

        incidents.append(
            IncidentRecord(
                incident_id=f"S{seed}-C{idx + 1:03d}",
                seed=seed,
                case_index=idx,
                dispatch_time=t,
                regime=regime,
                origin_id=origin_id,
                pathway_id=pathway_id,
                intake_flags=intake_flags,
                truth_at_dispatch=truth_d,
                truth_at_arrival=truth_arr,
                truth_at_backup_arrival=truth_bak,
                realised_origin_etas=real_o,
                realised_inter_etas=real_i,
                backup_rejected_map=backup_rejected,
                observed=obs,
            )
        )

    return ScenarioTape(
        seed=seed,
        split=split,
        incidents=tuple(incidents),
        warmup_histories=warmup,
    )


def _derive_demands(
    config: EngineConfig, pathway_id: str, intake_flags: Mapping[str, bool]
) -> tuple[dict[str, int], dict[str, float]]:
    _, live_keys = active_requirements(config, pathway_id, intake_flags)
    cons: dict[str, int] = {}
    serials: dict[str, float] = {}
    for rid in live_keys:
        if rid == "diversion_active":
            continue
        d = config.resources[rid]
        if d.kind == "consumable":
            cons[rid] = 1
        elif d.kind == "serial":
            serials[rid] = d.default_service_minutes
    return cons, serials


def evaluate_tape_for_policy(
    tape: ScenarioTape,
    policy: DecisionPolicy,
    config: EngineConfig,
    params: SimParams,
) -> list[CaseOutcome]:
    """Replay one immutable ScenarioTape under one DecisionPolicy and evaluate vs hidden truth."""
    ledger = InboundLedger()
    # Active in-flight cases keyed by event_id -> (arrival_time, hid, cons_demands)
    in_flight_ledger: list[tuple[datetime, str]] = []
    in_flight_truth: list[tuple[datetime, str, dict[str, int]]] = []
    live_histories: dict[tuple[str, str], HandoverHistory] = dict(tape.warmup_histories)
    outcomes: list[CaseOutcome] = []

    for inc in tape.incidents:
        # Retire completed commitments before dispatch.
        still_ledger: list[tuple[datetime, str]] = []
        for arr_t, ev_id in in_flight_ledger:
            if arr_t <= inc.dispatch_time:
                ledger.update_status(ev_id, "ARRIVED")
            else:
                still_ledger.append((arr_t, ev_id))
        in_flight_ledger = still_ledger
        in_flight_truth = [
            item for item in in_flight_truth if item[0] > inc.dispatch_time
        ]

        # Build isolated observed bundle with live accumulated history (still zero truth!).
        obs_for_call = replace(inc.observed, histories=dict(live_histories))
        decision = policy.select(
            incident_id=inc.incident_id,
            pathway_id=inc.pathway_id,
            intake_flags=inc.intake_flags,
            dispatch_time=inc.dispatch_time,
            observed=obs_for_call,
            ledger=ledger,
            config=config,
        )

        static_req, live_req = active_requirements(config, inc.pathway_id, inc.intake_flags)
        cons_demands, serial_demands = _derive_demands(config, inc.pathway_id, inc.intake_flags)
        base_prep = float(config.pathways[inc.pathway_id].prep_minutes_default)

        primary = decision.primary_hospital_id
        backup = decision.backup_hospital_id

        if primary is None:
            # No eligible hospital returned -> explicit escalation fallback penalty.
            nearest_hid = min(inc.realised_origin_etas, key=inc.realised_origin_etas.get)
            eta = inc.realised_origin_etas[nearest_hid]
            sec_delay = params.turnaround_minutes + params.no_backup_escalation_minutes
            outcomes.append(
                CaseOutcome(
                    strategy=policy.name,
                    seed=tape.seed,
                    incident_id=inc.incident_id,
                    regime=inc.regime,
                    pathway_id=inc.pathway_id,
                    assigned_hospital_id=None,
                    backup_hospital_id=None,
                    no_eligible=True,
                    ready_at_arrival=False,
                    fresh_at_dispatch=False,
                    redirected=True,
                    backup_rejected=False,
                    realised_eta_minutes=round(eta, 2),
                    secondary_transfer_delay_minutes=round(sec_delay, 2),
                    serial_queue_minutes=0.0,
                    prep_minutes=round(base_prep, 2),
                    realised_t2t_minutes=round(eta + sec_delay + base_prep, 2),
                )
            )
            continue

        eta = inc.realised_origin_etas[primary]
        arrival_time = inc.dispatch_time + timedelta(minutes=eta)

        # Register inbound demand on ledger for overlapping subsequent ambulances.
        if decision.uses_ledger:
            ev_id = f"CMT-{policy.name}-{inc.incident_id}"
            ledger.add(
                InboundCommitment(
                    event_id=ev_id,
                    incident_id=inc.incident_id,
                    hospital_id=primary,
                    created_at=inc.dispatch_time,
                    status="ACCEPTED",
                    consumable_demands=cons_demands,
                    serial_service_minutes=serial_demands,
                )
            )
            in_flight_ledger.append((arrival_time, ev_id))

        # Check concurrent true consumable usage heading to primary.
        concurrent_used: dict[str, int] = {}
        for item_arr, item_hid, item_cons in in_flight_truth:
            if item_hid == primary and item_arr <= arrival_time:
                for rid, qty in item_cons.items():
                    concurrent_used[rid] = concurrent_used.get(rid, 0) + qty

        truth_snap = inc.truth_at_arrival[primary].hospitals[primary]
        ready, _reason, true_q = is_hospital_ready_in_truth(
            truth_snap, static_req, live_req, config, consumable_used_by_concurrent=concurrent_used
        )

        # Update observed handover history (for subsequent incidents in this seed).
        hkey = (primary, inc.pathway_id)
        prev_h = live_histories.get(hkey, HandoverHistory(primary, inc.pathway_id, 0, 0))
        live_histories[hkey] = HandoverHistory(
            hospital_id=primary,
            pathway_id=inc.pathway_id,
            successful_handovers=prev_h.successful_handovers + (1 if ready else 0),
            redirects=prev_h.redirects + (0 if ready else 1),
        )

        if ready:
            in_flight_truth.append((arrival_time, primary, cons_demands))
            if decision.uses_prep_ack and inc.observed.ack_will_prepare.get(primary, False):
                init_rem = inc.observed.ack_confirmed_remaining_minutes.get(primary)
                rem_start = base_prep if init_rem is None else float(init_rem)
                prep = max(0.0, rem_start - eta)
            else:
                prep = base_prep
            total_t2t = eta + prep + true_q
            outcomes.append(
                CaseOutcome(
                    strategy=policy.name,
                    seed=tape.seed,
                    incident_id=inc.incident_id,
                    regime=inc.regime,
                    pathway_id=inc.pathway_id,
                    assigned_hospital_id=primary,
                    backup_hospital_id=backup,
                    no_eligible=False,
                    ready_at_arrival=True,
                    fresh_at_dispatch=decision.fresh_at_dispatch,
                    redirected=False,
                    backup_rejected=False,
                    realised_eta_minutes=round(eta, 2),
                    secondary_transfer_delay_minutes=0.0,
                    serial_queue_minutes=round(true_q, 2),
                    prep_minutes=round(prep, 2),
                    realised_t2t_minutes=round(total_t2t, 2),
                )
            )
        else:
            # Redirection! Pick explicit backup or closest alternative.
            if backup is None or backup == primary:
                candidates = [
                    hid for hid in inc.realised_origin_etas if hid != primary
                ]
                chosen_bak = min(
                    candidates, key=lambda h: inc.realised_inter_etas.get((primary, h), 9999.0)
                )
            else:
                chosen_bak = backup

            inter_eta = inc.realised_inter_etas.get((primary, chosen_bak), params.no_backup_escalation_minutes)
            bak_rejected = bool(inc.backup_rejected_map.get((primary, chosen_bak), False))
            bak_snap = inc.truth_at_backup_arrival[(primary, chosen_bak)].hospitals[chosen_bak]
            bak_q = 0.0
            for rid in live_req:
                if rid in bak_snap.background_serial_queue_minutes:
                    bak_q += bak_snap.background_serial_queue_minutes[rid]

            extra_escalation = params.no_backup_escalation_minutes if bak_rejected else 0.0
            sec_delay = params.turnaround_minutes + inter_eta + extra_escalation
            prep = base_prep
            total_t2t = eta + sec_delay + prep + bak_q
            outcomes.append(
                CaseOutcome(
                    strategy=policy.name,
                    seed=tape.seed,
                    incident_id=inc.incident_id,
                    regime=inc.regime,
                    pathway_id=inc.pathway_id,
                    assigned_hospital_id=primary,
                    backup_hospital_id=chosen_bak,
                    no_eligible=False,
                    ready_at_arrival=False,
                    fresh_at_dispatch=decision.fresh_at_dispatch,
                    redirected=True,
                    backup_rejected=bak_rejected,
                    realised_eta_minutes=round(eta, 2),
                    secondary_transfer_delay_minutes=round(sec_delay, 2),
                    serial_queue_minutes=round(bak_q, 2),
                    prep_minutes=round(prep, 2),
                    realised_t2t_minutes=round(total_t2t, 2),
                )
            )

    return outcomes


class ExperimentRunner:
    """Executes identical scenario tapes across strategies and ablations."""

    def __init__(self, base_config: EngineConfig | None = None) -> None:
        self.base_config = base_config or load_engine_config()
        self.route_scenario = RouteScenario()

    def build_tapes(
        self,
        seeds: Sequence[int],
        split: str,
        cases_per_seed: int,
        params: SimParams,
        regime_override: str | None = None,
    ) -> list[ScenarioTape]:
        cfg = apply_engine_overrides(self.base_config, params)
        return [
            build_scenario_tape(
                seed=seed,
                split=split,
                cases_per_seed=cases_per_seed,
                config=cfg,
                params=params,
                route_scenario=self.route_scenario,
                regime_override=regime_override,
            )
            for seed in seeds
        ]

    def run_policies(
        self,
        tapes: Sequence[ScenarioTape],
        policies: Sequence[DecisionPolicy],
        params: SimParams,
    ) -> list[CaseOutcome]:
        cfg = apply_engine_overrides(self.base_config, params)
        all_outcomes: list[CaseOutcome] = []
        for tape in tapes:
            for policy in policies:
                all_outcomes.extend(evaluate_tape_for_policy(tape, policy, cfg, params))
        return all_outcomes
