from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from ..config import DEFAULT_ROUTE_CACHE_JSON, REGIME_MODIFIERS


class RouteScenario:
    """Precomputed deterministic route matrices & noisy realised travel times.

    Zero live GraphHopper calls are made during batch simulation.
    """

    def __init__(self, route_cache_path: Path = DEFAULT_ROUTE_CACHE_JSON) -> None:
        self._cache: dict[str, Any] = json.loads(route_cache_path.read_text(encoding="utf-8"))
        self.origin_ids = tuple(self._cache["origin_to_hospital_eta_minutes"].keys())
        self._base_origin: dict[str, dict[str, float]] = {
            oid: {hid: float(v) for hid, v in hmap.items()}
            for oid, hmap in self._cache["origin_to_hospital_eta_minutes"].items()
        }
        self._base_inter: dict[tuple[str, str], float] = {}
        for key, val in self._cache["inter_hospital_eta_minutes"].items():
            src, dst = key.split("->")
            self._base_inter[(src, dst)] = float(val)
        self._flood_features = list(self._cache["flood_polygons"]["features"])

    def normal_matrices(
        self, origin_id: str
    ) -> tuple[dict[str, float], dict[tuple[str, str], float]]:
        return dict(self._base_origin[origin_id]), dict(self._base_inter)

    def scenario_matrices(
        self,
        origin_id: str,
        regime: str,
        traffic_multiplier: float,
        flood_severity_minutes: float,
    ) -> tuple[dict[str, float], dict[tuple[str, str], float]]:
        mod = REGIME_MODIFIERS[regime]
        mult = float(mod["traffic_mult"]) * float(traffic_multiplier)
        flood_on = bool(mod["flood_active"] > 0.5)

        origin_penalties: dict[str, float] = {}
        inter_penalties: dict[str, float] = {}
        if flood_on and flood_severity_minutes > 0:
            # Scale relative to Kurla base 4.0m penalty across all defined flood segments.
            scale = float(flood_severity_minutes) / 4.0
            for feat in self._flood_features:
                props = feat["properties"]
                for pair, raw_pen in (props.get("eta_penalty_minutes") or {}).items():
                    scaled = float(raw_pen) * scale
                    if pair in props.get("affected_origin_hospital_pairs", []):
                        origin_penalties[pair] = origin_penalties.get(pair, 0.0) + scaled
                    if pair in props.get("affected_inter_hospital_pairs", []):
                        inter_penalties[pair] = inter_penalties.get(pair, 0.0) + scaled

        origin_etas = {
            hid: round(base * mult + origin_penalties.get(f"{origin_id}->{hid}", 0.0), 2)
            for hid, base in self._base_origin[origin_id].items()
        }
        inter_etas = {
            (src, dst): round(base * mult + inter_penalties.get(f"{src}->{dst}", 0.0), 2)
            for (src, dst), base in self._base_inter.items()
        }
        return origin_etas, inter_etas

    def sample_realised_etas(
        self,
        origin_id: str,
        regime: str,
        traffic_multiplier: float,
        flood_severity_minutes: float,
        eta_noise_std_fraction: float,
        rng: random.Random,
    ) -> tuple[dict[str, float], dict[tuple[str, str], float]]:
        """Sample hidden realised travel times with bounded asymmetric congestion noise."""
        exp_origin, exp_inter = self.scenario_matrices(
            origin_id, regime, traffic_multiplier, flood_severity_minutes
        )
        # Congestion tails skew slightly upward in monsoon/peak.
        skew = 0.08 if regime in {"monsoon", "high_demand"} else 0.03

        def perturb(expected: float) -> float:
            sigma = max(0.3, expected * eta_noise_std_fraction)
            noise = rng.gauss(expected * skew, sigma)
            return round(max(1.0, min(expected * 1.9, expected + noise)), 2)

        real_origin = {hid: perturb(eta) for hid, eta in exp_origin.items()}
        real_inter = {pair: perturb(eta) for pair, eta in exp_inter.items()}
        return real_origin, real_inter
