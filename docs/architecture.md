# ReadyReach Mumbai — Architecture

> **Status:** Hackathon prototype / decision-support simulation (`SIMULATED`).  
> Not a live dispatch platform, medical device, clinical triage authority, or bed-reservation system.

---

## 1. High-Level System Design

ReadyReach Mumbai is implemented as a **single-process modular monolith** preserving the original, untouched Python matching engine (`readyreach_v4/`):

```mermaid
flowchart LR
    subgraph UI["Frontend — React 19 + TS + Vite + Tailwind v4"]
        D["Dispatcher Console\n(Map + Plan A/B/C + Decision Basis)"]
        H["Hospital Console\n(Queue + Handover + Ledger)"]
        S["Simulation Control\n(Scenario Deck + Eval Results)"]
        OC["localStorage Cache &\nUUID Offline Queue"]
    end

    subgraph API["Backend — FastAPI Modular Monolith"]
        RT["REST Routers\n/health /config /hospitals /incidents /simulation"]
        WS["WebSocket Fan-out\nWS /ws/events (3s HTTP poll fallback)"]
        SVC["Services\nmatching / readiness / prealert / routing /\nsimulation / sim_runner / config_validator"]
        REPO["Repository Layer\nSQLite (default) or :memory: (tests)"]
        RP["RouteProvider Interface\nDemoRouteProvider (default)\nGraphHopperRouteProvider (optional)"]
    end

    subgraph CORE["Preserved Matching Engine (Untouched)"]
        RR["readyreach_v4\nconfig / models / risk / ledger / matching\n(19/19 original unit tests)"]
    end

    subgraph SIM["Independent Ground-Truth Simulator"]
        TS["TruthState\n(Hidden)"]
        OP["ObservationProcess\n(Lagged / Noisy / Missing)"]
        POL["Policies: A, B, C, ReadyReach\n+ 5 Ablations"]
        EXP["ExperimentRunner\nTrain 100-119 | Eval 200-249\n2,000 Bootstrap Resamples"]
    end

    UI <-->|JSON REST + WS| RT
    UI <--> WS
    UI --- OC
    RT --> SVC
    SVC --> REPO
    SVC --> RP
    SVC --> RR
    TS --> OP
    OP -->|ObservedHospitalBundle only| POL
    POL --> RR
    EXP --> TS
    EXP --> POL
```

---

## 2. Repository Structure & Ownership Boundaries

| Directory | Responsibility | Modification Rule |
| --- | --- | --- |
| `readyreach_v4/` | Core 3-stage matching engine, noisy-OR freshness risk heuristic, Beta-Binomial history adjustment, and in-memory `InboundLedger` | **Frozen / untouched** — installed editable (`pip install -e ./readyreach_v4`) |
| `backend/` | FastAPI integration layer, YAML startup validator, SQLite persistence, routing adapter, pre-alert state machine, WebSocket manager, background simulator runner | Modular monolith; zero matching logic duplicated |
| `frontend/` | React 19 + TypeScript + Vite + Tailwind v4 SPA (`Dispatcher`, `Hospital`, `Simulation Control`, `Evaluation Results`), Leaflet OSM map + local GeoJSON/SVG fallback | Calls backend as sole source of truth; zero scoring ported to TS |
| `simulator/` | Isolated ground-truth evaluation framework (`TruthState`, `ObservationProcess`, `RouteScenario`, policies, ablations, sweeps, matplotlib charts) | Zero `TruthState` access in any `DecisionPolicy` |
| `data/` | Fictional hospital fixtures (`demo_hospitals.json`), deterministic scenarios (`demo_scenarios.yaml`), and cached route variants (`route_cache/ghatkopar_routes.json`) | Permanently marked `SIMULATED` |
| `docs/` | Technical docs, demo script, limitations, tracked `docs/results/` snapshot, and presentation deck | Generated reproducibly from `full_eval` |

---

## 3. Core Architectural Decisions

1. **Preserve `readyreach_v4/` verbatim:** All integration, HTTP serialization, score-breakdown derivation (read-only), validation, and UI presentation live outside `readyreach_v4/`. Startup validation in `backend/app/services/config_validator.py` checks every pathway resource reference, conditional requirement type (`static`/`live`), intake flag, and scoring parameter before serving traffic.
2. **RouteProvider Abstraction (`backend/app/services/routing_service.py`):**
   - **`DemoRouteProvider` (default):** Deterministic ETA intervals and precomputed GeoJSON route variants (`normal`, `peak`, `heavy`, flood detour polygons around small segments).
   - **`GraphHopperRouteProvider` (optional):** Environment-configured HTTP adapter supporting GeoJSON custom-model flood avoidance with automatic cached fallback if GraphHopper is unreachable.
   - Local GraphHopper installation is deferred; no Java server is required to run the prototype or test suite.
3. **Real-Time & Offline Resilience:**
   - Mutations broadcast structured events over `WS /ws/events`; clients fall back automatically to `3s` HTTP polling if WebSockets disconnect.
   - Frontend caches the latest hospitals, incident recommendation, route geometry, and simulation state in `localStorage`.
   - Operator actions triggered in Simulated Offline Mode queue locally with UUIDs and reconcile via `SYNC_OFFLINE_QUEUE` with deduplication and `STALE_OFFLINE_CONFLICT` rejection so newer backend state is never silently overwritten.
4. **Pre-Alert Lifecycle Guard:**
   - Strict transitions via `ALLOWED_PREALERT_TRANSITIONS`: `SENT → RECEIVED → ACCEPTED → PREPARING → READY` (plus `DECLINED` / `TIMED_OUT` prior to `READY`).
   - `ACCEPTED` never reduces preparation time and never guarantees a bed reservation.
   - Direct `READY → DECLINED` returns HTTP `409 INVALID_PREALERT_TRANSITION`. Post-`READY` unavailability must flow through hospital **Diversion** or a **resource outage** event, triggering re-evaluation and `PLAN_B_PROMOTED`.
5. **Ground-Truth Isolation:**
   - `simulator/` enforces a strict interface boundary: `DecisionPolicy.select()` receives only `ObservedHospitalBundle` and never receives `TruthState`. Automated pytest contracts verify both signature and runtime isolation.

---

## 4. API Surface Summary

| Group | Method & Path | Purpose |
| --- | --- | --- |
| System | `GET /api/health` | Engine version, simulated clock, active route provider & fallback flag |
| Config | `GET /api/config` | Validated YAML pathways, resources, capabilities, origins, traffic regimes, scenarios |
| Hospitals | `GET /api/hospitals` | List all fictional sites (`H1–H4`) with freshness & inbound demand |
| Hospitals | `GET /api/hospitals/{hospital_id}` | Scoped hospital desk view (queue, confirmations, resources) |
| Hospitals | `PATCH /api/hospitals/{hospital_id}/resources/{resource_id}` | Update live resource observation & re-evaluate active incidents |
| Hospitals | `POST /api/hospitals/{hospital_id}/diversion` | Activate/clear hospital diversion & promote Plan B where applicable |
| Hospitals | `POST /api/hospitals/{hospital_id}/confirmations/{request_id}/respond` | `CONFIRM_AVAILABLE`, `REPORT_UNAVAILABLE`, or `NO_RESPONSE_TIMEOUT` |
| Incidents | `GET /api/incidents`, `POST /api/incidents` | List or create synthetic emergency incident (6 pathways) |
| Incidents | `GET /api/incidents/{incident_id}` | Full detail: handover card, pre-alerts, confirmations, overrides, timeline, recommendation |
| Incidents | `GET /api/incidents/{incident_id}/recommendations` | Re-read ranked Plan A/B/C, score components, exclusions, routes, flood polygons |
| Incidents | `POST /api/incidents/{incident_id}/prealerts` | Dispatch structured pre-alert & stale-resource confirmation pings |
| Incidents | `POST /api/incidents/{incident_id}/hospital-response` | Advance pre-alert state (`RECEIVED`, `ACCEPTED`, `PREPARING`, `READY`, `DECLINED`, `TIMED_OUT`) |
| Incidents | `POST /api/incidents/{incident_id}/reevaluate` | Trigger explicit re-evaluation against current state |
| Incidents | `POST /api/incidents/{incident_id}/override` | Log auditable manual dispatcher override (preserves engine Plan A) |
| Simulation | `GET /api/simulation/state` | Current scenario, seed, clock, traffic, flood polygons, offline state |
| Simulation | `POST /api/simulation/reset` | Deterministic reset to configured scenario seed & clock |
| Simulation | `POST /api/simulation/events` | Apply `SET_RESOURCE`, `SET_DIVERSION`, `TRIGGER_NO_RESPONSE`, `TOGGLE_FLOOD`, `SET_TRAFFIC`, `SET_OFFLINE`, `SET_REPORTING_DELAY`, `ADVANCE_CLOCK`, `SPAWN_SECOND_INCIDENT`, `SYNC_OFFLINE_QUEUE` |
| Simulation | `POST /api/simulation/run` | Launch background batch simulator run (`202 Accepted`) |
| Simulation | `GET /api/simulation/results` | List completed & active simulation runs |
| Simulation | `GET /api/simulation/results/{run_id}` | Summary, strategy/regime/ablation/sensitivity rows & artifact links |
| Simulation | `GET /api/simulation/results/{run_id}/artifacts/{filename}` | Download CSV/JSON/YAML/PNG outputs (allowlisted extensions, path-traversal guarded) |
| Realtime | `WS /ws/events` | Live event stream (`hospital_updated`, `incident_updated`, `prealert_updated`, `confirmation_updated`, `sim_updated`, `sim_run_completed`) |

---

## 5. Production Upgrade Path (Out of MVP Scope)

- Replace SQLite + in-memory `InboundLedger` with PostgreSQL/PostGIS atomic transactions (`SELECT ... FOR UPDATE`) to eliminate cross-process race conditions.
- Replace the simulated demo role selector with hospital SSO/OIDC RBAC and encrypted audit logging.
- Attach a locally hosted GraphHopper instance with a clipped, verified Mumbai Metropolitan Region OSM extract and authorised live traffic/flood feeds (BMC/MCGM or traffic partners).
- Calibrate heuristic `R_h` against authorised historical handover-redirection datasets before claiming expected-value clinical utility.
