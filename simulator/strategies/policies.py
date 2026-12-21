from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from readyreach import (
    EngineConfig,
    Hospital,
    InboundLedger,
    MatchRequest,
    PreAlertState,
    ResourceObservation,
    evaluate_match,
)

from ..types import ObservedHospitalBundle


def active_requirements(
    config: EngineConfig, pathway_id: str, intake_flags: Mapping[str, bool]
) -> tuple[list[str], list[str]]:
    pathway = config.pathways[pathway_id]
    flags = pathway.enabled_flags(intake_flags)
    static_keys = list(pathway.required_static)
    live_keys = list(pathway.required_live)
    for cond in pathway.conditional_requirements:
        if flags.get(cond.when_flag, False):
            (static_keys if cond.requirement_type == "static" else live_keys).append(cond.key)
    if "diversion_active" not in live_keys:
        live_keys.append("diversion_active")
    return list(dict.fromkeys(static_keys)), list(dict.fromkeys(live_keys))


def is_pathway_fresh(
    observed: ObservedHospitalBundle,
    hospital_id: str | None,
    pathway_id: str,
    intake_flags: Mapping[str, bool],
    dispatch_time: datetime,
    config: EngineConfig,
) -> bool:
    """True iff every active required live resource for the pathway is present and within TTL."""
    if not hospital_id:
        return False
    hosp = next((h for h in observed.observed_hospitals if h.hospital_id == hospital_id), None)
    if hosp is None:
        return False
    _, live_req = active_requirements(config, pathway_id, intake_flags)
    for res_id in live_req:
        obs = hosp.resource_observations.get(res_id)
        if obs is None:
            return False
        age_min = (dispatch_time - obs.observed_at).total_seconds() / 60.0
        if age_min > config.resources[res_id].default_ttl_minutes:
            return False
    return True


@dataclass(frozen=True)
class PolicyDecision:
    primary_hospital_id: str | None
    backup_hospital_id: str | None
    uses_prep_ack: bool
    uses_ledger: bool
    fresh_at_dispatch: bool


class DecisionPolicy(ABC):
    """Strict isolation contract: select() receives ONLY ObservedHospitalBundle."""

    name: str
    group: str = "baseline"  # "baseline" | "readyreach" | "ablation"

    @abstractmethod
    def select(
        self,
        incident_id: str,
        pathway_id: str,
        intake_flags: Mapping[str, bool],
        dispatch_time: datetime,
        observed: ObservedHospitalBundle,
        ledger: InboundLedger,
        config: EngineConfig,
    ) -> PolicyDecision: ...


class BaselineANearest(DecisionPolicy):
    name = "Baseline A (Nearest)"
    group = "baseline"

    def select(
        self,
        incident_id: str,
        pathway_id: str,
        intake_flags: Mapping[str, bool],
        dispatch_time: datetime,
        observed: ObservedHospitalBundle,
        ledger: InboundLedger,
        config: EngineConfig,
    ) -> PolicyDecision:
        _ = (incident_id, pathway_id, intake_flags, dispatch_time, ledger, config)
        ordered = sorted(
            observed.observed_hospitals,
            key=lambda h: (observed.normal_origin_etas.get(h.hospital_id, 9999.0), h.hospital_id),
        )
        primary = ordered[0].hospital_id if ordered else None
        backup = ordered[1].hospital_id if len(ordered) > 1 else None
        return PolicyDecision(
            primary_hospital_id=primary,
            backup_hospital_id=backup,
            uses_prep_ack=False,
            uses_ledger=False,
            fresh_at_dispatch=is_pathway_fresh(
                observed, primary, pathway_id, intake_flags, dispatch_time, config
            ),
        )


class BaselineBNearestStatic(DecisionPolicy):
    name = "Baseline B (Nearest Static)"
    group = "baseline"

    def select(
        self,
        incident_id: str,
        pathway_id: str,
        intake_flags: Mapping[str, bool],
        dispatch_time: datetime,
        observed: ObservedHospitalBundle,
        ledger: InboundLedger,
        config: EngineConfig,
    ) -> PolicyDecision:
        _ = (incident_id, dispatch_time, ledger)
        static_req, _ = active_requirements(config, pathway_id, intake_flags)
        eligible = [
            h
            for h in observed.observed_hospitals
            if all(h.static_capabilities.get(cap) is True for cap in static_req)
        ]
        ordered = sorted(
            eligible,
            key=lambda h: (observed.normal_origin_etas.get(h.hospital_id, 9999.0), h.hospital_id),
        )
        primary = ordered[0].hospital_id if ordered else None
        backup = ordered[1].hospital_id if len(ordered) > 1 else None
        return PolicyDecision(
            primary_hospital_id=primary,
            backup_hospital_id=backup,
            uses_prep_ack=False,
            uses_ledger=False,
            fresh_at_dispatch=is_pathway_fresh(
                observed, primary, pathway_id, intake_flags, dispatch_time, config
            ),
        )


class BaselineCLatestReport(DecisionPolicy):
    """Face-value dashboard: filters reported unavailable values, ignores age/risk/ledger/flood."""

    name = "Baseline C (Latest Report)"
    group = "baseline"

    def select(
        self,
        incident_id: str,
        pathway_id: str,
        intake_flags: Mapping[str, bool],
        dispatch_time: datetime,
        observed: ObservedHospitalBundle,
        ledger: InboundLedger,
        config: EngineConfig,
    ) -> PolicyDecision:
        _ = (incident_id, dispatch_time, ledger)
        static_req, live_req = active_requirements(config, pathway_id, intake_flags)
        eligible: list[Hospital] = []
        for h in observed.observed_hospitals:
            if not all(h.static_capabilities.get(cap) is True for cap in static_req):
                continue
            ok = True
            for res_id in live_req:
                obs = h.resource_observations.get(res_id)
                if obs is None:
                    # Conventional dashboard strawman treats missing feed as "not known down".
                    continue
                definition = config.resources[res_id]
                if definition.kind == "flag":
                    if bool(obs.value) != definition.available_boolean_value:
                        ok = False
                        break
                elif int(obs.value) <= 0:
                    ok = False
                    break
            if ok:
                eligible.append(h)

        ordered = sorted(
            eligible,
            key=lambda h: (observed.normal_origin_etas.get(h.hospital_id, 9999.0), h.hospital_id),
        )
        primary = ordered[0].hospital_id if ordered else None
        backup = ordered[1].hospital_id if len(ordered) > 1 else None
        return PolicyDecision(
            primary_hospital_id=primary,
            backup_hospital_id=backup,
            uses_prep_ack=False,
            uses_ledger=False,
            fresh_at_dispatch=is_pathway_fresh(
                observed, primary, pathway_id, intake_flags, dispatch_time, config
            ),
        )


class ReadyReachPolicy(DecisionPolicy):
    """Wraps untouched readyreach_v4.evaluate_match with optional ablation flags."""

    def __init__(
        self,
        name: str = "ReadyReach",
        group: str = "readyreach",
        use_freshness: bool = True,
        use_ledger: bool = True,
        use_prep_ack: bool = True,
        use_monsoon_routing: bool = True,
        use_reliability: bool = True,
    ) -> None:
        self.name = name
        self.group = group
        self.use_freshness = use_freshness
        self.use_ledger = use_ledger
        self.use_prep_ack = use_prep_ack
        self.use_monsoon_routing = use_monsoon_routing
        self.use_reliability = use_reliability

    def select(
        self,
        incident_id: str,
        pathway_id: str,
        intake_flags: Mapping[str, bool],
        dispatch_time: datetime,
        observed: ObservedHospitalBundle,
        ledger: InboundLedger,
        config: EngineConfig,
    ) -> PolicyDecision:
        if self.use_freshness:
            hospitals = list(observed.observed_hospitals)
        else:
            # Ablation: zero out report age so freshness risk & stale guardrail are disabled.
            hospitals = [
                Hospital(
                    hospital_id=h.hospital_id,
                    display_name=h.display_name,
                    static_capabilities=dict(h.static_capabilities),
                    resource_observations={
                        rid: ResourceObservation(
                            value=obs.value,
                            source_tier=obs.source_tier,
                            source=obs.source,
                            observed_at=dispatch_time,
                        )
                        for rid, obs in h.resource_observations.items()
                    },
                    prep_minutes_by_pathway=dict(h.prep_minutes_by_pathway),
                    static_registry_tier=h.static_registry_tier,
                )
                for h in observed.observed_hospitals
            ]

        pre_alerts: dict[str, PreAlertState] = {}
        if self.use_prep_ack:
            for h in hospitals:
                hid = h.hospital_id
                if observed.ack_will_prepare.get(hid, False):
                    pre_alerts[hid] = PreAlertState(
                        status="PREPARING",
                        updated_at=dispatch_time,
                        preparation_started_at=dispatch_time,
                        initial_remaining_minutes=float(
                            h.prep_minutes_by_pathway.get(
                                pathway_id, config.pathways[pathway_id].prep_minutes_default
                            )
                        ),
                        confirmed_remaining_minutes=observed.ack_confirmed_remaining_minutes.get(hid),
                    )

        origin_etas = (
            observed.scenario_origin_etas
            if self.use_monsoon_routing
            else observed.normal_origin_etas
        )
        inter_etas = (
            observed.scenario_inter_etas
            if self.use_monsoon_routing
            else observed.normal_inter_etas
        )

        request = MatchRequest(
            incident_id=incident_id,
            pathway_id=pathway_id,
            now=dispatch_time,
            eta_from_origin_minutes=origin_etas,
            inter_hospital_eta_minutes=inter_etas,
            intake_flags=intake_flags,
            pre_alerts=pre_alerts,
            histories=observed.histories if self.use_reliability else {},
        )
        result = evaluate_match(
            hospitals,
            request,
            config,
            ledger=ledger if self.use_ledger else InboundLedger(),
        )
        primary = result.plan_a.hospital_id if result.plan_a else None
        backup = result.plan_b.hospital_id if result.plan_b else None
        return PolicyDecision(
            primary_hospital_id=primary,
            backup_hospital_id=backup,
            uses_prep_ack=self.use_prep_ack,
            uses_ledger=self.use_ledger,
            fresh_at_dispatch=is_pathway_fresh(
                observed, primary, pathway_id, intake_flags, dispatch_time, config
            ),
        )


def core_strategies() -> list[DecisionPolicy]:
    return [
        BaselineANearest(),
        BaselineBNearestStatic(),
        BaselineCLatestReport(),
        ReadyReachPolicy(),
    ]


def ablation_strategies() -> list[DecisionPolicy]:
    return [
        ReadyReachPolicy(name="ReadyReach (Full)", group="ablation"),
        ReadyReachPolicy(name="no_freshness", group="ablation", use_freshness=False),
        ReadyReachPolicy(name="no_ledger", group="ablation", use_ledger=False),
        ReadyReachPolicy(name="no_prep_ack", group="ablation", use_prep_ack=False),
        ReadyReachPolicy(name="no_monsoon_routing", group="ablation", use_monsoon_routing=False),
        ReadyReachPolicy(name="no_reliability", group="ablation", use_reliability=False),
    ]
