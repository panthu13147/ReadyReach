from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


def validate_flood_polygons(feature_collection: dict[str, Any]) -> None:
    """Validate GeoJSON FeatureCollection polygons use closed [lon, lat] rings."""
    if feature_collection.get("type") != "FeatureCollection":
        raise ValueError("Flood polygons must be a GeoJSON FeatureCollection")
    for feature in feature_collection.get("features", []):
        if feature.get("type") != "Feature":
            raise ValueError("Each flood polygon entry must be a GeoJSON Feature")
        geom = feature.get("geometry") or {}
        if geom.get("type") != "Polygon":
            raise ValueError("Flood polygon geometry type must be 'Polygon'")
        rings = geom.get("coordinates") or []
        if not rings:
            raise ValueError("Flood polygon must contain at least one linear ring")
        for ring in rings:
            if len(ring) < 4:
                raise ValueError("Flood polygon ring must contain at least 4 coordinates")
            for coord in ring:
                if len(coord) < 2:
                    raise ValueError("GeoJSON coordinate must be [lon, lat]")
                lon, lat = float(coord[0]), float(coord[1])
                if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                    raise ValueError(f"Coordinate out of [lon, lat] bounds: {coord}")
            if ring[0][0] != ring[-1][0] or ring[0][1] != ring[-1][1]:
                raise ValueError("Flood polygon linear ring must be closed (first == last)")


@dataclass(frozen=True)
class RouteResult:
    hospital_id: str
    eta_minutes: float
    eta_low: float
    eta_high: float
    basis_label: str
    route_variant: str  # normal | flood_avoid
    flooded_avoided: bool
    geometry: dict[str, Any]  # GeoJSON LineString
    provider: str
    fallback_active: bool = False


@dataclass(frozen=True)
class RoutingMatrix:
    eta_from_origin_minutes: dict[str, float]
    inter_hospital_eta_minutes: dict[tuple[str, str], float]
    routes: dict[str, RouteResult]
    active_flood_polygons: dict[str, Any]
    provider: str
    fallback_active: bool = False
    warning: str | None = None


class RouteProvider(ABC):
    provider_name: str

    @abstractmethod
    def get_routing_matrix(
        self,
        origin_id: str,
        origin_location: dict[str, float],
        hospitals: list[dict[str, Any]],
        traffic_scenario: str,
        flood_active: bool,
        flood_polygon_ids: list[str] | None = None,
    ) -> RoutingMatrix: ...

    @abstractmethod
    def get_available_flood_polygons(self) -> list[dict[str, str]]: ...

    @abstractmethod
    def get_active_flood_polygons(
        self,
        flood_active: bool,
        flood_polygon_ids: list[str] | None = None,
    ) -> dict[str, Any]: ...


class DemoRouteProvider(RouteProvider):
    """Deterministic cached route provider for offline/repeatable hackathon demos."""

    provider_name = "demo_cached"

    def __init__(self, route_cache_path: Path, scenarios_doc: dict[str, Any]) -> None:
        self._cache = json.loads(route_cache_path.read_text(encoding="utf-8"))
        validate_flood_polygons(self._cache["flood_polygons"])
        self._traffic_regimes = scenarios_doc["traffic_regimes"]
        self._flood_extra_plus = float(
            scenarios_doc.get("flood_extra_plus_uncertainty_minutes", 2.0)
        )

    def get_available_flood_polygons(self) -> list[dict[str, str]]:
        return [
            {
                "polygon_id": feat["properties"]["polygon_id"],
                "label": str(feat["properties"].get("label", feat["properties"]["polygon_id"])),
            }
            for feat in self._cache["flood_polygons"]["features"]
        ]

    def get_active_flood_polygons(
        self,
        flood_active: bool,
        flood_polygon_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        if not flood_active:
            return {"type": "FeatureCollection", "features": []}
        if flood_polygon_ids:
            allowed = set(flood_polygon_ids)
        else:
            # Default unspecified flood toggle to the first primary corridor polygon
            # so enabling flooding activates a single short segment rather than all zones.
            first_id = self._cache["flood_polygons"]["features"][0]["properties"]["polygon_id"]
            allowed = {first_id}
        features = [
            feat
            for feat in self._cache["flood_polygons"]["features"]
            if feat["properties"]["polygon_id"] in allowed
        ]
        return {"type": "FeatureCollection", "features": features}

    def get_routing_matrix(
        self,
        origin_id: str,
        origin_location: dict[str, float],
        hospitals: list[dict[str, Any]],
        traffic_scenario: str,
        flood_active: bool,
        flood_polygon_ids: list[str] | None = None,
    ) -> RoutingMatrix:
        regime = self._traffic_regimes.get(traffic_scenario, self._traffic_regimes["normal"])
        mult = float(regime["multiplier"])
        minus_band = float(regime["interval_minus_minutes"])
        plus_band = float(regime["interval_plus_minutes"])
        basis_label = str(regime["basis_label"])

        base_origin_map = self._cache["origin_to_hospital_eta_minutes"].get(
            origin_id,
            self._cache["origin_to_hospital_eta_minutes"]["ghatkopar_west_corridor"],
        )
        active_fc = self.get_active_flood_polygons(flood_active, flood_polygon_ids)
        active_features = active_fc["features"]

        origin_penalties: dict[str, float] = {}
        inter_penalties: dict[str, float] = {}
        for feat in active_features:
            props = feat["properties"]
            for key, penalty in (props.get("eta_penalty_minutes") or {}).items():
                if key in props.get("affected_origin_hospital_pairs", []):
                    origin_penalties[key] = origin_penalties.get(key, 0.0) + float(penalty)
                if key in props.get("affected_inter_hospital_pairs", []):
                    inter_penalties[key] = inter_penalties.get(key, 0.0) + float(penalty)

        eta_from_origin: dict[str, float] = {}
        routes: dict[str, RouteResult] = {}
        route_table = self._cache["routes"]
        for hospital in hospitals:
            hid = hospital["hospital_id"]
            base_eta = float(base_origin_map[hid])
            pair_key = f"{origin_id}->{hid}"
            flood_penalty = origin_penalties.get(pair_key, 0.0)
            flooded_avoided = flood_penalty > 0.0
            eta = round(base_eta * mult + flood_penalty, 2)
            eta_from_origin[hid] = eta

            low = round(max(1.0, eta - minus_band), 2)
            high = round(
                eta + plus_band + (self._flood_extra_plus if flooded_avoided else 0.0), 2
            )
            variant = "flood_avoid" if flooded_avoided else "normal"
            coords = route_table.get(pair_key, {}).get(variant) or [
                [origin_location["lon"], origin_location["lat"]],
                [hospital["location"]["lon"], hospital["location"]["lat"]],
            ]
            routes[hid] = RouteResult(
                hospital_id=hid,
                eta_minutes=eta,
                eta_low=low,
                eta_high=high,
                basis_label=(
                    "Simulated monsoon flood-detour variance"
                    if flooded_avoided
                    else basis_label
                ),
                route_variant=variant,
                flooded_avoided=flooded_avoided,
                geometry={"type": "LineString", "coordinates": coords},
                provider=self.provider_name,
                fallback_active=False,
            )

        inter_matrix: dict[tuple[str, str], float] = {}
        for key, raw_eta in self._cache["inter_hospital_eta_minutes"].items():
            src, dst = key.split("->")
            penalty = inter_penalties.get(key, 0.0)
            inter_matrix[(src, dst)] = round(float(raw_eta) * mult + penalty, 2)

        return RoutingMatrix(
            eta_from_origin_minutes=eta_from_origin,
            inter_hospital_eta_minutes=inter_matrix,
            routes=routes,
            active_flood_polygons=active_fc,
            provider=self.provider_name,
            fallback_active=False,
        )


class GraphHopperRouteProvider(RouteProvider):
    """Optional HTTP adapter for a locally running GraphHopper instance.

    Falls back automatically to DemoRouteProvider if GraphHopper is unreachable,
    returns an error, or returns malformed data. Custom-model/block_area syntax
    must be verified against the exact GraphHopper version before live use.
    """

    provider_name = "graphhopper"

    def __init__(
        self,
        base_url: str,
        fallback: DemoRouteProvider,
        timeout_seconds: float = 3.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._fallback = fallback
        self._timeout = timeout_seconds
        self._client = client

    def get_available_flood_polygons(self) -> list[dict[str, str]]:
        return self._fallback.get_available_flood_polygons()

    def get_active_flood_polygons(
        self,
        flood_active: bool,
        flood_polygon_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        return self._fallback.get_active_flood_polygons(flood_active, flood_polygon_ids)

    def _query_leg(
        self,
        client: httpx.Client,
        start: dict[str, float],
        end: dict[str, float],
        flood_fc: dict[str, Any],
    ) -> tuple[float, dict[str, Any]]:
        payload: dict[str, Any] = {
            "points": [[start["lon"], start["lat"]], [end["lon"], end["lat"]]],
            "profile": "car",
            "points_encoded": False,
        }
        if flood_fc.get("features"):
            validate_flood_polygons(flood_fc)
            areas = {
                feat["properties"]["polygon_id"]: {
                    "type": "Feature",
                    "geometry": feat["geometry"],
                    "properties": {},
                }
                for feat in flood_fc["features"]
            }
            payload["custom_model"] = {
                "priority": [
                    {"if": f"in_{pid}", "multiply_by": "0"} for pid in areas
                ],
                "areas": {"type": "FeatureCollection", "features": list(areas.values())},
            }
            payload["ch.disable"] = True
        response = client.post(f"{self._base_url}/route", json=payload)
        response.raise_for_status()
        data = response.json()
        path = data["paths"][0]
        eta_min = round(float(path["time"]) / 60000.0, 2)
        geometry = path["points"]
        if not isinstance(geometry, dict) or geometry.get("type") != "LineString":
            raise ValueError("GraphHopper response missing GeoJSON LineString 'points'")
        return eta_min, geometry

    def get_routing_matrix(
        self,
        origin_id: str,
        origin_location: dict[str, float],
        hospitals: list[dict[str, Any]],
        traffic_scenario: str,
        flood_active: bool,
        flood_polygon_ids: list[str] | None = None,
    ) -> RoutingMatrix:
        baseline = self._fallback.get_routing_matrix(
            origin_id, origin_location, hospitals, traffic_scenario, flood_active, flood_polygon_ids
        )
        flood_fc = baseline.active_flood_polygons
        own_client = self._client is None
        client = self._client or httpx.Client(timeout=self._timeout)
        try:
            eta_from_origin: dict[str, float] = {}
            routes: dict[str, RouteResult] = {}
            for hospital in hospitals:
                hid = hospital["hospital_id"]
                eta, geometry = self._query_leg(
                    client, origin_location, hospital["location"], flood_fc
                )
                base_route = baseline.routes[hid]
                minus_delta = max(0.5, base_route.eta_minutes - base_route.eta_low)
                plus_delta = max(1.0, base_route.eta_high - base_route.eta_minutes)
                eta_from_origin[hid] = eta
                routes[hid] = RouteResult(
                    hospital_id=hid,
                    eta_minutes=eta,
                    eta_low=round(max(1.0, eta - minus_delta), 2),
                    eta_high=round(eta + plus_delta, 2),
                    basis_label=f"GraphHopper + {base_route.basis_label}",
                    route_variant="flood_avoid" if flood_active else "normal",
                    flooded_avoided=flood_active,
                    geometry=geometry,
                    provider=self.provider_name,
                    fallback_active=False,
                )

            inter_matrix: dict[tuple[str, str], float] = {}
            for src_h in hospitals:
                for dst_h in hospitals:
                    if src_h["hospital_id"] == dst_h["hospital_id"]:
                        continue
                    eta, _ = self._query_leg(
                        client, src_h["location"], dst_h["location"], flood_fc
                    )
                    inter_matrix[(src_h["hospital_id"], dst_h["hospital_id"])] = eta

            return RoutingMatrix(
                eta_from_origin_minutes=eta_from_origin,
                inter_hospital_eta_minutes=inter_matrix,
                routes=routes,
                active_flood_polygons=flood_fc,
                provider=self.provider_name,
                fallback_active=False,
            )
        except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError) as exc:
            warning = (
                f"GraphHopper unavailable ({exc.__class__.__name__}: {exc}); "
                "using deterministic cached DemoRouteProvider fallback."
            )
            fallback_routes = {
                hid: RouteResult(
                    hospital_id=r.hospital_id,
                    eta_minutes=r.eta_minutes,
                    eta_low=r.eta_low,
                    eta_high=r.eta_high,
                    basis_label=r.basis_label,
                    route_variant=r.route_variant,
                    flooded_avoided=r.flooded_avoided,
                    geometry=r.geometry,
                    provider=r.provider,
                    fallback_active=True,
                )
                for hid, r in baseline.routes.items()
            }
            return RoutingMatrix(
                eta_from_origin_minutes=baseline.eta_from_origin_minutes,
                inter_hospital_eta_minutes=baseline.inter_hospital_eta_minutes,
                routes=fallback_routes,
                active_flood_polygons=baseline.active_flood_polygons,
                provider=self._fallback.provider_name,
                fallback_active=True,
                warning=warning,
            )
        finally:
            if own_client:
                client.close()


def build_route_provider(
    provider_name: str,
    route_cache_path: Path,
    scenarios_doc: dict[str, Any],
    graphhopper_url: str,
    graphhopper_timeout_seconds: float,
) -> RouteProvider:
    demo = DemoRouteProvider(route_cache_path, scenarios_doc)
    if provider_name == "graphhopper":
        return GraphHopperRouteProvider(
            base_url=graphhopper_url,
            fallback=demo,
            timeout_seconds=graphhopper_timeout_seconds,
        )
    if provider_name != "demo":
        raise ValueError(f"Unsupported ROUTING_PROVIDER '{provider_name}'; use 'demo' or 'graphhopper'")
    return demo
