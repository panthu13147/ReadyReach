# ReadyReach Mumbai

**Singularity 2.0 Hackathon** — *The right hospital, with the right resources, at the right time.*

Advisory readiness-aware ambulance-to-hospital coordination & Shadow Plan B prototype for Mumbai-style emergency scenarios.

> **SIMULATED PROTOTYPE:** All hospital locations (`H1–H4`), capabilities, ICU/CT/team capacities, patient handover cards, flood polygons, traffic multipliers, and 1,000-case simulation metrics are **fictional and synthetic**. ReadyReach is advisory decision support only — not a live 108/BMC dispatch platform, medical device, diagnostic tool, or guaranteed bed-reservation system.

---

## Core Capabilities

- **Preserved Python Matching Engine (`readyreach_v4/`):** Untouched 3-stage matching engine (Classify → Filter → Rank) with config-driven YAML pathways (`STROKE`, `STEMI`, `CARDIAC_ARREST`, `TRAUMA`, `OBSTETRIC`, `PAEDIATRIC`), smooth TTL freshness risk heuristic `R_h ∈ [0, 1]`, stale-essential guardrails, serial queue wait (`CT`, `OT`), and post-snapshot consumable demand ledger (`ICU`, ventilators, O-neg blood).
- **Three Connected Operations Consoles (`frontend/`):**
  1. **Dispatcher Console:** Corridor Map (Leaflet OSM + local GeoJSON/SVG fallback), Plan A/B/C hairline matrix, Reserve/Excluded strips, Score Breakdown (`RA-T2T`), live resource TTL ledger, Audit Timeline, Pre-Alerts, and logged manual overrides.
  2. **Hospital Console:** Scoped demo-role desk (`H1–H4`), incoming emergency queue, pseudonymous handover card, strict pre-alert workflow (`RECEIVED → ACCEPTED → PREPARING → READY`; terminal `DECLINED` / `TIMED_OUT` and locked `READY → DECLINED` return `409`), separate stale-resource confirmation inbox, and tabular Resource Availability Ledger.
  3. **Simulation Control & Evaluation Results:** Deterministic scenario reset, Kurla/Hindmata flood polygons, traffic regimes, outages, timeouts, diversion, clock stepping, reporting lag, offline UUID queue/conflict sync, simultaneous-incident herding checks, and an interactive report viewer for `full_eval` (`n = 1,000`).
- **Independent Ground-Truth Simulator (`simulator/`):** Strict `TruthState` / `ObservationProcess` isolation comparing Baselines A/B/C vs ReadyReach, 5 ablations, 12 sensitivity sweeps, and paired cluster-bootstrap 95% CIs across 50 shared held-out seeds (`200–249`).

---

## Quickstart (Local Windows PowerShell)

```powershell
# 1. Python environment (one-time)
python -m venv .venv
.\.venv\Scripts\pip.exe install -e .\readyreach_v4 -r backend\requirements.txt numpy pandas matplotlib pytest ruff python-pptx

# 2. Backend (Terminal 1 — fresh in-memory state)
cd backend
$env:DB_PATH=":memory:"
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --workers 1

# 3. Frontend (Terminal 2)
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **http://127.0.0.1:5173** (API docs: **http://127.0.0.1:8000/docs**). Copy `.env.example` to `.env` if configuring optional GraphHopper routing (`ROUTING_PROVIDER=graphhopper`).

---

## Reproduce Evaluation & Verification Suites

```powershell
# Original matching engine (19 tests, untouched)
.\.venv\Scripts\python.exe -m unittest discover -s readyreach_v4\tests -v

# Backend API, config validation, workflow & routing fallback tests
cd backend; ..\.venv\Scripts\python.exe -m pytest -q; cd ..

# Isolated ground-truth simulator tests & 1,000-case evaluation
.\.venv\Scripts\python.exe -m pytest simulator\tests -v
.\.venv\Scripts\python.exe -m simulator --preset full_eval --out simulator\outputs\full_eval

# Python lint
.\.venv\Scripts\ruff.exe check backend simulator

# Frontend typecheck, lint, tests & production build
cd frontend; npm run typecheck; npm run lint; npm run test -- --run; npm run build; cd ..
```

---

## Held-Out Simulation Snapshot (`SIMULATED RESULTS`, `n = 1,000`, seeds `200–249`)

| Strategy | Mean T2T (95% CI) | Median | P90 | Redir / 100 | Ready @ Arr. | Fresh @ Disp. | No Elig. |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline A (Nearest) | `36.50m [35.79, 37.17]` | `39.09m` | **`48.68m`** | `74.3` | `25.7%` | `20.9%` | `0.0%` |
| Baseline B (Nearest Static) | `36.94m [36.09, 37.73]` | `38.83m` | `52.15m` | `68.8` | `31.2%` | `28.4%` | `0.0%` |
| Baseline C (Latest Report) | `39.24m [38.33, 40.16]` | `37.12m` | `60.41m` | **`41.7`** | **`58.3%`** | `30.0%` | `9.5%` |
| **ReadyReach** | **`35.85m [34.87, 36.77]`** | **`35.55m`** | `59.66m` | `46.7` | `53.3%` | **`36.4%`** | `5.4%` |

*(Honest disclosure: Mean T2T CI overlaps Baselines A/B; Baseline A achieves lower P90 and edges ReadyReach in `monsoon` and `high_demand` due to ReadyReach's `5.4%` `no_eligible` `40m` escalation penalty. Full paired seed CIs, ablations, and charts in [`docs/results/`](docs/results/).)*

---

## Documentation & Deliverables

- [`docs/architecture.md`](docs/architecture.md) — System design, RouteProvider, WebSocket/offline resilience, API surface
- [`docs/data_dictionary.md`](docs/data_dictionary.md) — Real vs. simulated table, H1–H4 fixtures, 6 YAML pathways, 18 resources
- [`docs/simulation_methodology.md`](docs/simulation_methodology.md) — Ground-truth isolation, paired seed CIs, ablations, honest trade-offs
- [`docs/demo_script.md`](docs/demo_script.md) — 60–90-second rehearsable judge demonstration script
- [`docs/limitations.md`](docs/limitations.md) — Safety, heuristic risk, infrastructure, privacy & template notes
- [`docs/results/`](docs/results/) — Tracked `full_eval` CSV/JSON/YAML outputs & 6 `SIMULATED RESULTS` PNG charts
- [`docs/ReadyReach_Mumbai_Final_Presentation.pptx`](docs/ReadyReach_Mumbai_Final_Presentation.pptx) — Editable 12-slide final presentation draft (built by `docs/build_presentation.py`; transfer to official Singularity 2.0 template master if supplied)

## License

Licensed under the [MIT License](LICENSE).
