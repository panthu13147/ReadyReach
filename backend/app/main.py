from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from readyreach import EngineConfig

from .api import config as config_api
from .api import health as health_api
from .api import hospitals as hospitals_api
from .api import incidents as incidents_api
from .api import simulation as simulation_api
from .api import websocket as ws_api
from .errors import register_exception_handlers
from .repositories.sqlite_repo import SqliteRepository
from .services.config_validator import load_and_validate_all
from .services.routing_service import RouteProvider, build_route_provider
from .services.simulation_service import reset_to_scenario
from .services.ws_manager import WebSocketManager
from .settings import Settings, load_settings


@dataclass
class AppContext:
    settings: Settings
    config: EngineConfig
    hospitals_doc: dict[str, Any]
    scenarios_doc: dict[str, Any]
    repo: SqliteRepository
    route_provider: RouteProvider
    ws: WebSocketManager


def create_app(
    settings: Settings | None = None,
    route_provider_override: RouteProvider | None = None,
) -> FastAPI:
    cfg_settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Strict startup validation of YAML resources, pathways, scoring & fixtures.
        engine_config, hospitals_doc, scenarios_doc = load_and_validate_all(
            cfg_settings.resources_config_path,
            cfg_settings.pathways_config_path,
            cfg_settings.hospitals_fixture_path,
            cfg_settings.scenarios_config_path,
        )
        repo = SqliteRepository(cfg_settings.db_path)
        ws = WebSocketManager()
        route_provider = route_provider_override or build_route_provider(
            provider_name=cfg_settings.routing_provider,
            route_cache_path=cfg_settings.route_cache_path,
            scenarios_doc=scenarios_doc,
            graphhopper_url=cfg_settings.graphhopper_url,
            graphhopper_timeout_seconds=cfg_settings.graphhopper_timeout_seconds,
        )
        ctx = AppContext(
            settings=cfg_settings,
            config=engine_config,
            hospitals_doc=hospitals_doc,
            scenarios_doc=scenarios_doc,
            repo=repo,
            route_provider=route_provider,
            ws=ws,
        )
        app.state.ctx = ctx

        if repo.get_sim_state() is None:
            reset_to_scenario(
                repo,
                cfg_settings,
                engine_config,
                hospitals_doc,
                scenarios_doc,
                route_provider,
                ws,
            )

        try:
            yield
        finally:
            repo.close()

    app = FastAPI(
        title="ReadyReach Mumbai API (SIMULATED)",
        version="0.1.0",
        description=(
            "Advisory hackathon simulation backend wrapping readyreach_v4. "
            "All hospitals, patients, routes, and resource states are fictional."
        ),
        lifespan=lifespan,
    )
    allow_creds = "*" not in cfg_settings.allowed_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg_settings.allowed_origins),
        allow_credentials=allow_creds,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    app.include_router(health_api.router)
    app.include_router(config_api.router)
    app.include_router(hospitals_api.router)
    app.include_router(incidents_api.router)
    app.include_router(simulation_api.router)
    app.include_router(ws_api.router)

    # Optional single-container SPA serving (enabled when SERVE_STATIC=true).
    if cfg_settings.serve_static and cfg_settings.static_dir.is_dir():
        dist_dir: Path = cfg_settings.static_dir.resolve()
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            # Never swallow API, WebSocket, or OpenAPI documentation paths.
            if full_path.startswith(("api/", "ws/", "docs", "redoc", "openapi.json")):
                from fastapi import HTTPException

                raise HTTPException(status_code=404, detail="Not found")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(dist_dir):
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
