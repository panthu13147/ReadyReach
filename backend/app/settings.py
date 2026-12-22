from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env", override=False)


def parse_utc(value: str | datetime) -> datetime:
    """Parse an ISO-8601 timestamp and normalize it to timezone-aware UTC."""
    if isinstance(value, datetime):
        dt = value
    else:
        raw = value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc(dt: datetime) -> str:
    return parse_utc(dt).isoformat().replace("+00:00", "Z")


def _resolve(raw_path: str) -> Path:
    path = Path(raw_path)
    return path if path.is_absolute() else (REPO_ROOT / path)


@dataclass(frozen=True)
class Settings:
    app_env: str
    simulated_mode: bool
    db_path: str
    allowed_origins: tuple[str, ...]
    routing_provider: str
    graphhopper_url: str
    graphhopper_timeout_seconds: float
    resources_config_path: Path
    pathways_config_path: Path
    hospitals_fixture_path: Path
    scenarios_config_path: Path
    route_cache_path: Path
    sim_default_scenario: str
    sim_default_seed: int
    sim_start_utc: datetime
    serve_static: bool = False
    static_dir: Path = REPO_ROOT / "frontend" / "dist"


def load_settings() -> Settings:
    raw_origins = os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    origins = tuple(item.strip() for item in raw_origins.split(",") if item.strip())
    db_raw = os.getenv("DB_PATH", "data/readyreach.sqlite3")
    db_path = db_raw if db_raw == ":memory:" else str(_resolve(db_raw))
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        simulated_mode=os.getenv("SIMULATED_MODE", "true").lower() == "true",
        db_path=db_path,
        allowed_origins=origins,
        routing_provider=os.getenv("ROUTING_PROVIDER", "demo").strip().lower(),
        graphhopper_url=os.getenv("GRAPHHOPPER_URL", "http://localhost:8989").rstrip("/"),
        graphhopper_timeout_seconds=float(os.getenv("GRAPHHOPPER_TIMEOUT_SECONDS", "3.0")),
        resources_config_path=_resolve(
            os.getenv("RESOURCES_CONFIG_PATH", "readyreach_v4/configs/resources.yaml")
        ),
        pathways_config_path=_resolve(
            os.getenv("PATHWAYS_CONFIG_PATH", "readyreach_v4/configs/pathways.yaml")
        ),
        hospitals_fixture_path=_resolve(
            os.getenv("HOSPITALS_FIXTURE_PATH", "data/demo_hospitals.json")
        ),
        scenarios_config_path=_resolve(
            os.getenv("SCENARIOS_CONFIG_PATH", "data/demo_scenarios.yaml")
        ),
        route_cache_path=_resolve(
            os.getenv("ROUTE_CACHE_PATH", "data/route_cache/ghatkopar_routes.json")
        ),
        sim_default_scenario=os.getenv("SIM_DEFAULT_SCENARIO", "canonical_stroke_monsoon"),
        sim_default_seed=int(os.getenv("SIM_DEFAULT_SEED", "2026")),
        sim_start_utc=parse_utc(os.getenv("SIM_START_UTC", "2026-12-21T13:00:00Z")),
        serve_static=os.getenv("SERVE_STATIC", "false").lower() == "true",
        static_dir=_resolve(os.getenv("STATIC_DIR", "frontend/dist")),
    )
