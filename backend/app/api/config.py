from __future__ import annotations

from fastapi import APIRouter, Request

from ..schemas.common import RISK_HEURISTIC_NOTICE, SIMULATED_DISCLAIMER

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config")
def get_config(request: Request) -> dict:
    ctx = request.app.state.ctx
    config = ctx.config
    scenarios_doc = ctx.scenarios_doc
    return {
        "simulated": True,
        "watermark": "SIMULATED",
        "disclaimer": SIMULATED_DISCLAIMER,
        "risk_notice": RISK_HEURISTIC_NOTICE,
        "pathways": {
            pid: {
                "pathway_id": p.pathway_id,
                "time_critical": p.time_critical,
                "required_static": list(p.required_static),
                "required_live": list(p.required_live),
                "intake_flags": dict(p.intake_flags),
                "conditional_requirements": [
                    {
                        "type": c.requirement_type,
                        "key": c.key,
                        "when_flag": c.when_flag,
                    }
                    for c in p.conditional_requirements
                ],
                "prep_minutes_default": p.prep_minutes_default,
                "stale_resource_eta_tolerance_minutes": p.stale_resource_eta_tolerance_minutes,
            }
            for pid, p in config.pathways.items()
        },
        "resources": {
            rid: {
                "resource_id": r.resource_id,
                "value_type": r.value_type,
                "kind": r.kind,
                "default_ttl_minutes": r.default_ttl_minutes,
                "default_service_minutes": r.default_service_minutes,
                "available_boolean_value": r.available_boolean_value,
                "description": r.description,
            }
            for rid, r in config.resources.items()
        },
        "static_capabilities": dict(config.static_capabilities),
        "scoring_summary": dict(config.scoring),
        "demo_origins": dict(scenarios_doc["origins"]),
        "traffic_regimes": dict(scenarios_doc["traffic_regimes"]),
        "flood_polygons": ctx.route_provider.get_available_flood_polygons(),
        "scenarios": {
            sid: {
                "scenario_id": sid,
                "title": s["title"],
                "description": s["description"],
                "seed": s["seed"],
                "sim_start_utc": s["sim_start_utc"],
            }
            for sid, s in scenarios_doc["scenarios"].items()
        },
    }
