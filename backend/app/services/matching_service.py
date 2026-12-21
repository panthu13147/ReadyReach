from __future__ import annotations

from datetime import datetime
from typing import Any

from readyreach import (
    EngineConfig,
    HandoverHistory,
    Hospital,
    InboundCommitment,
    InboundLedger,
    MatchRequest,
    PreAlertState,
    ResourceObservation,
    evaluate_match,
)

from ..repositories.base import StateRepository
from ..schemas.common import RISK_HEURISTIC_NOTICE, SIMULATED_DISCLAIMER
from ..settings import format_utc, parse_utc
from .routing_service import RouteProvider, RoutingMatrix


def build_ledger(repo: StateRepository) -> InboundLedger:
    """Hydrate readyreach.InboundLedger from persisted commitments."""
    items = [
        InboundCommitment(
            event_id=row["event_id"],
            incident_id=row["incident_id"],
            hospital_id=row["hospital_id"],
            created_at=parse_utc(row["created_at"]),
            status=row["status"],
            consumable_demands=row["consumable_demands"],
            serial_service_minutes=row["serial_service_minutes"],
        )
        for row in repo.list_commitments()
    ]
    return InboundLedger(items)


def build_engine_hospitals(repo: StateRepository) -> list[Hospital]:
    hospitals: list[Hospital] = []
    for row in repo.list_hospitals():
        obs_rows = repo.get_observations(row["hospital_id"])
        observations = {
            res_id: ResourceObservation(
                value=obs["value"],
                source_tier=obs["source_tier"],
                source=obs["source"],
                observed_at=parse_utc(obs["observed_at"]),
            )
            for res_id, obs in obs_rows.items()
        }
        hospitals.append(
            Hospital(
                hospital_id=row["hospital_id"],
                display_name=row["display_name"],
                static_capabilities=dict(row["static_capabilities"]),
                resource_observations=observations,
                prep_minutes_by_pathway=dict(row["prep_minutes_by_pathway"]),
                location={
                    "lat": float(row["location"]["lat"]),
                    "lon": float(row["location"]["lon"]),
                },
                static_registry_tier=row["static_registry_tier"],
            )
        )
    return hospitals


def build_prealert_states(repo: StateRepository, incident_id: str) -> dict[str, PreAlertState]:
    states: dict[str, PreAlertState] = {}
    for row in repo.list_prealerts_for_incident(incident_id):
        status = row["status"].upper()
        if status == "SENT":
            # readyreach treats SENT the same as NONE (no prep decay, not declined/timed out).
            mapped_status = "NONE"
        else:
            mapped_status = status
        states[row["hospital_id"]] = PreAlertState(
            status=mapped_status,
            updated_at=parse_utc(row["updated_at"]) if row.get("updated_at") else None,
            preparation_started_at=(
                parse_utc(row["preparation_started_at"])
                if row.get("preparation_started_at")
                else None
            ),
            initial_remaining_minutes=row.get("initial_remaining_minutes"),
            confirmed_remaining_minutes=row.get("confirmed_remaining_minutes"),
        )
    return states


def build_handover_histories(repo: StateRepository) -> dict[tuple[str, str], HandoverHistory]:
    histories: dict[tuple[str, str], HandoverHistory] = {}
    for row in repo.list_hospitals():
        hid = row["hospital_id"]
        for pathway_id, counts in (row.get("handover_history") or {}).items():
            histories[(hid, pathway_id)] = HandoverHistory(
                hospital_id=hid,
                pathway_id=pathway_id,
                successful_handovers=int(counts.get("successful_handovers", 0)),
                redirects=int(counts.get("redirects", 0)),
            )
    return histories


def _origin_location(incident: dict[str, Any], scenarios_doc: dict[str, Any]) -> dict[str, float]:
    if incident.get("origin_location"):
        return {
            "lat": float(incident["origin_location"]["lat"]),
            "lon": float(incident["origin_location"]["lon"]),
        }
    origin = scenarios_doc["origins"][incident["origin_id"]]
    return {"lat": float(origin["lat"]), "lon": float(origin["lon"])}


def _enrich_candidate(
    cand_dict: dict[str, Any],
    route_matrix: RoutingMatrix,
    prealert_status_map: dict[str, str],
    config: EngineConfig,
    histories: dict[tuple[str, str], HandoverHistory],
    pathway_id: str,
) -> dict[str, Any]:
    hid = cand_dict["hospital_id"]
    route = route_matrix.routes.get(hid)
    per_res_risks = {req["key"]: req["risk"] for req in cand_dict["requirements"]}
    min_obs = int(config.scoring["reliability_min_observations"])
    history = histories.get((hid, pathway_id))
    beta_used = bool(history is not None and history.total >= min_obs)
    scarce_bump = any(
        "Only one uncommitted unit remains" in req["reason"]
        for req in cand_dict["requirements"]
    )
    timeout_applied = prealert_status_map.get(hid, "").upper() == "TIMED_OUT"

    enriched = dict(cand_dict)
    enriched["eta_interval"] = (
        {
            "low": route.eta_low,
            "expected": route.eta_minutes,
            "high": route.eta_high,
            "basis_label": route.basis_label,
            "simulated_estimate": True,
        }
        if route
        else None
    )
    enriched["manual_confirmation_required"] = bool(
        cand_dict["stale_essential"] or cand_dict["plan_a_restricted"]
    )
    enriched["prealert_status"] = prealert_status_map.get(hid)
    enriched["score_components"] = {
        "base_eta_minutes": cand_dict["eta_minutes"],
        "prep_and_queue_minutes": cand_dict["prep_minutes"],
        "serial_queue_minutes": cand_dict["serial_queue_minutes"],
        "readiness_risk_heuristic": cand_dict["readiness_risk_heuristic"],
        "redirect_cost_minutes": cand_dict["redirect_cost_minutes"],
        "weighted_redirect_penalty_minutes": round(
            cand_dict["readiness_risk_heuristic"] * cand_dict["redirect_cost_minutes"], 2
        ),
        "per_resource_risks": per_res_risks,
        "scarce_consumable_bump_applied": scarce_bump,
        "prealert_timeout_risk_applied": timeout_applied,
        "beta_binomial_history_used": beta_used,
        "heuristic_note": RISK_HEURISTIC_NOTICE,
    }
    return enriched


def evaluate_incident(
    repo: StateRepository,
    config: EngineConfig,
    route_provider: RouteProvider,
    scenarios_doc: dict[str, Any],
    incident_id: str,
) -> dict[str, Any]:
    """Run readyreach_v4.evaluate_match for one incident and attach route/UI metadata."""
    with repo.lock:
        incident = repo.get_incident(incident_id)
        if incident is None:
            raise KeyError(f"Unknown incident: {incident_id}")
        sim_state = repo.get_sim_state()
        assert sim_state is not None
        now: datetime = parse_utc(sim_state["sim_now"])
        hospital_rows = repo.list_hospitals()
        engine_hospitals = build_engine_hospitals(repo)
        ledger = build_ledger(repo)
        prealert_rows = repo.list_prealerts_for_incident(incident_id)
        prealert_status_map = {row["hospital_id"]: row["status"] for row in prealert_rows}
        prealert_states = build_prealert_states(repo, incident_id)
        histories = build_handover_histories(repo)

        origin_loc = _origin_location(incident, scenarios_doc)
        route_matrix = route_provider.get_routing_matrix(
            origin_id=incident["origin_id"],
            origin_location=origin_loc,
            hospitals=hospital_rows,
            traffic_scenario=sim_state["traffic_scenario"],
            flood_active=bool(sim_state["flood_active"]),
            flood_polygon_ids=sim_state.get("flood_polygon_ids") or None,
        )

        request = MatchRequest(
            incident_id=incident_id,
            pathway_id=incident["pathway_id"],
            now=now,
            eta_from_origin_minutes=route_matrix.eta_from_origin_minutes,
            inter_hospital_eta_minutes=route_matrix.inter_hospital_eta_minutes,
            intake_flags=incident.get("intake_flags", {}),
            pre_alerts=prealert_states,
            histories=histories,
        )
        result = evaluate_match(engine_hospitals, request, config, ledger=ledger)
        raw = result.as_dict()

        enriched_candidates = [
            _enrich_candidate(
                c, route_matrix, prealert_status_map, config, histories, incident["pathway_id"]
            )
            for c in raw["ranked_candidates"]
        ]
        by_id = {c["hospital_id"]: c for c in enriched_candidates}

        plan_a = by_id[raw["plan_a"]["hospital_id"]] if raw["plan_a"] else None
        plan_b = by_id[raw["plan_b"]["hospital_id"]] if raw["plan_b"] else None
        plan_c = by_id[raw["plan_c"]["hospital_id"]] if raw["plan_c"] else None

        warnings = list(raw["warnings"])
        if route_matrix.warning:
            warnings.append(route_matrix.warning)

        manual_review = False
        manual_reason: str | None = None
        if plan_a is None:
            manual_review = True
            manual_reason = (
                "No eligible facility found. Immediate manual dispatcher/clinical escalation required."
            )
        elif plan_a["stale_essential"] or plan_a["plan_a_restricted"]:
            manual_review = True
            manual_reason = (
                f"Top candidate {plan_a['hospital_id']} has stale/unverified essential readiness "
                "(stale-resource guardrail tolerance exceeded or no verified alternative available). "
                "Manual dispatcher review required — never silently auto-dispatch."
            )
            warnings.append(manual_reason)

        routes_payload = {
            hid: {
                "hospital_id": r.hospital_id,
                "provider": r.provider,
                "fallback_active": r.fallback_active,
                "route_variant": r.route_variant,
                "flooded_avoided": r.flooded_avoided,
                "eta_interval": {
                    "low": r.eta_low,
                    "expected": r.eta_minutes,
                    "high": r.eta_high,
                    "basis_label": r.basis_label,
                    "simulated_estimate": True,
                },
                "geometry": r.geometry,
            }
            for hid, r in route_matrix.routes.items()
        }

        return {
            "incident_id": incident_id,
            "pathway_id": incident["pathway_id"],
            "sim_now": format_utc(now),
            "plan_a": plan_a,
            "plan_b": plan_b,
            "plan_c": plan_c,
            "ranked_candidates": enriched_candidates,
            "excluded": raw["excluded"],
            "warnings": warnings,
            "manual_dispatcher_review_required": manual_review,
            "manual_review_reason": manual_reason,
            "routes": routes_payload,
            "active_flood_polygons": route_matrix.active_flood_polygons,
            "routing_provider": route_matrix.provider,
            "routing_fallback_active": route_matrix.fallback_active,
            "simulated": True,
            "disclaimer": SIMULATED_DISCLAIMER,
            "risk_notice": RISK_HEURISTIC_NOTICE,
        }


def active_requirements_for_incident(
    config: EngineConfig, pathway_id: str, intake_flags: dict[str, bool]
) -> tuple[list[str], list[str]]:
    """Derive active static/live resource keys strictly from YAML pathway config."""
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
