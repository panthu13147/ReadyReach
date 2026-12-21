from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from readyreach import HandoverHistory, Hospital


@dataclass(frozen=True)
class HospitalTruthSnapshot:
    """Hidden ground-truth state for ONE hospital at a single moment.

    MUST NEVER be passed to any DecisionPolicy.
    """

    hospital_id: str
    static_capabilities: Mapping[str, bool]
    true_resources: Mapping[str, bool | int]
    background_serial_queue_minutes: Mapping[str, float]
    base_prep_minutes: Mapping[str, float]
    true_diversion: bool


@dataclass(frozen=True)
class TruthState:
    """Complete hidden ground-truth state across all hospitals for a moment."""

    sim_time: datetime
    regime: str
    hospitals: Mapping[str, HospitalTruthSnapshot]


@dataclass(frozen=True)
class ObservedHospitalBundle:
    """Strictly observed information visible to decision policies at dispatch time."""

    observed_hospitals: tuple[Hospital, ...]
    fresh_resource_ratio: float
    # Pre-alert hospital acknowledgement availability (simulated delay/ack rate)
    ack_will_prepare: Mapping[str, bool]
    ack_confirmed_remaining_minutes: Mapping[str, float | None]
    # Observed normal route matrix vs scenario/flood route matrix
    normal_origin_etas: Mapping[str, float]
    normal_inter_etas: Mapping[tuple[str, str], float]
    scenario_origin_etas: Mapping[str, float]
    scenario_inter_etas: Mapping[tuple[str, str], float]
    histories: Mapping[tuple[str, str], HandoverHistory]
    fresh_observed_by_hospital: Mapping[str, bool]


@dataclass(frozen=True)
class IncidentRecord:
    """One immutable simulated emergency on a seed's scenario tape."""

    incident_id: str
    seed: int
    case_index: int
    dispatch_time: datetime
    regime: str
    origin_id: str
    pathway_id: str
    intake_flags: Mapping[str, bool]
    # Pre-generated hidden truth snapshots at dispatch and per-hospital arrival
    truth_at_dispatch: TruthState
    truth_at_arrival: Mapping[str, TruthState]
    truth_at_backup_arrival: Mapping[tuple[str, str], TruthState]
    # Hidden realised travel times (with noise + flood + traffic)
    realised_origin_etas: Mapping[str, float]
    realised_inter_etas: Mapping[tuple[str, str], float]
    # Hidden backup-rejection coin flips per (first_hid, backup_hid)
    backup_rejected_map: Mapping[tuple[str, str], bool]
    # Pre-generated noisy/delayed/missing observations (shared identically across all strategies!)
    observed: ObservedHospitalBundle


@dataclass(frozen=True)
class ScenarioTape:
    seed: int
    split: str  # "train" | "eval"
    incidents: tuple[IncidentRecord, ...]
    warmup_histories: Mapping[tuple[str, str], HandoverHistory] = field(default_factory=dict)


@dataclass(frozen=True)
class CaseOutcome:
    strategy: str
    seed: int
    incident_id: str
    regime: str
    pathway_id: str
    assigned_hospital_id: str | None
    backup_hospital_id: str | None
    no_eligible: bool
    ready_at_arrival: bool
    fresh_at_dispatch: bool
    redirected: bool
    backup_rejected: bool
    realised_eta_minutes: float
    secondary_transfer_delay_minutes: float
    serial_queue_minutes: float
    prep_minutes: float
    realised_t2t_minutes: float
