from __future__ import annotations

import json

import httpx
import pytest
import yaml

from app.services.routing_service import (
    DemoRouteProvider,
    GraphHopperRouteProvider,
    validate_flood_polygons,
)
from app.settings import load_settings


def _load_fixture_inputs():
    s = load_settings()
    hdoc = json.loads(s.hospitals_fixture_path.read_text(encoding="utf-8"))
    sdoc = yaml.safe_load(s.scenarios_config_path.read_text(encoding="utf-8"))
    demo = DemoRouteProvider(s.route_cache_path, sdoc)
    origin = sdoc["origins"]["ghatkopar_west_corridor"]
    return demo, hdoc["hospitals"], {"lat": origin["lat"], "lon": origin["lon"]}


def test_demo_route_provider_base_etas_and_scenario_intervals():
    demo, hospitals, origin = _load_fixture_inputs()
    normal = demo.get_routing_matrix(
        "ghatkopar_west_corridor", origin, hospitals, "normal", flood_active=False
    )
    assert normal.eta_from_origin_minutes == {"H1": 7.0, "H2": 17.0, "H3": 18.0, "H4": 27.0}
    assert len(normal.inter_hospital_eta_minutes) == 12

    heavy = demo.get_routing_matrix(
        "ghatkopar_west_corridor", origin, hospitals, "heavy", flood_active=False
    )
    assert heavy.eta_from_origin_minutes["H2"] > normal.eta_from_origin_minutes["H2"]
    # Uncertainty bands must differ by scenario (not a single hardcoded multiplier).
    normal_span = normal.routes["H2"].eta_high - normal.routes["H2"].eta_low
    heavy_span = heavy.routes["H2"].eta_high - heavy.routes["H2"].eta_low
    assert heavy_span > normal_span


def test_demo_route_provider_flood_avoid_changes_route_and_eta():
    demo, hospitals, origin = _load_fixture_inputs()
    normal = demo.get_routing_matrix(
        "ghatkopar_west_corridor", origin, hospitals, "normal", flood_active=False
    )
    flooded = demo.get_routing_matrix(
        "ghatkopar_west_corridor", origin, hospitals, "normal", flood_active=True
    )
    assert flooded.routes["H2"].flooded_avoided is True
    assert flooded.routes["H2"].route_variant == "flood_avoid"
    assert flooded.eta_from_origin_minutes["H2"] > normal.eta_from_origin_minutes["H2"]
    assert flooded.routes["H2"].geometry != normal.routes["H2"].geometry
    assert len(flooded.active_flood_polygons["features"]) == 1


def test_flood_polygon_validation_rejects_unclosed_ring():
    bad = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"polygon_id": "bad"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[72.9, 19.07], [72.91, 19.07], [72.91, 19.08], [72.9, 19.08]]],
                },
            }
        ],
    }
    with pytest.raises(ValueError, match="closed"):
        validate_flood_polygons(bad)


def test_graphhopper_provider_mocked_success():
    demo, hospitals, origin = _load_fixture_inputs()
    captured_payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_payloads.append(body)
        return httpx.Response(
            200,
            json={
                "paths": [
                    {
                        "time": 600000,  # 10 min
                        "points": {
                            "type": "LineString",
                            "coordinates": body["points"],
                        },
                    }
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gh = GraphHopperRouteProvider("http://mock-gh:8989", demo, client=client)
    matrix = gh.get_routing_matrix(
        "ghatkopar_west_corridor", origin, hospitals, "normal", flood_active=True
    )
    client.close()

    assert matrix.provider == "graphhopper"
    assert matrix.fallback_active is False
    assert matrix.eta_from_origin_minutes["H1"] == 10.0
    assert captured_payloads[0]["ch.disable"] is True
    assert "custom_model" in captured_payloads[0]


def test_graphhopper_provider_falls_back_to_demo_cache_when_offline():
    demo, hospitals, origin = _load_fixture_inputs()

    def failing_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    client = httpx.Client(transport=httpx.MockTransport(failing_handler))
    gh = GraphHopperRouteProvider("http://mock-gh:8989", demo, client=client)
    matrix = gh.get_routing_matrix(
        "ghatkopar_west_corridor", origin, hospitals, "normal", flood_active=False
    )
    client.close()

    assert matrix.provider == "demo_cached"
    assert matrix.fallback_active is True
    assert matrix.warning and "GraphHopper unavailable" in matrix.warning
    assert matrix.eta_from_origin_minutes == {"H1": 7.0, "H2": 17.0, "H3": 18.0, "H4": 27.0}
