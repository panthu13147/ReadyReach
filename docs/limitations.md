# ReadyReach Mumbai — Limitations, Safety & Governance

> **Scope Statement:** ReadyReach Mumbai is an advisory hackathon decision-support simulation (`SIMULATED`). It is **not** a live emergency dispatch system, medical device, clinically validated triage protocol, or guaranteed bed-reservation platform.

---

## 1. Clinical & Operational Safety Boundaries

- **No diagnosis & no autonomous dispatch:** The system never diagnoses conditions and never dispatches an ambulance autonomously. Human dispatchers and clinicians retain full decision authority and can log manual overrides (engine Plan A remains visible in the audit log).
- **Do not delay ambulance movement:** Real-world crews must never wait on-scene for a hospital portal confirmation; existing emergency protocols govern movement when feeds are stale or unreachable.
- **No guaranteed bed reservation:** `ACCEPTED` reflects intent/acknowledgement only. It does **not** lock a bed or reduce baseline preparation time until `PREPARING` starts.
- **Terminal pre-alert states & confirmation separation:** `DECLINED` and `TIMED_OUT` are terminal for that pre-alert attempt (progression buttons lock and direct transitions return `409 INVALID_PREALERT_TRANSITION`); retrying requires a distinct resent/new pre-alert event. `READY → DECLINED` is likewise blocked — post-`READY` unavailability must flow through a separate diversion or resource-outage event. Stale-resource confirmation pings remain distinct from full patient handover pre-alerts.
- **Illustrative pathways:** The six YAML pathways (`STROKE`, `STEMI`, `CARDIAC_ARREST`, `TRAUMA`, `OBSTETRIC`, `PAEDIATRIC`) are engineering fixtures requiring emergency-physician and ambulance medical-director sign-off before real use.

---

## 2. Modeling & Matching-Engine Limitations

- **Heuristic readiness risk (`R_h`):** `R_h ∈ [0, 1]` combines smooth age-ramp TTL decay, tier adjustments, and optional Beta-Binomial history using a configurable noisy-OR formula. It is **not a calibrated probability** and must not be presented as a statistically validated expected value.
- **Single-hop backup assumption:** `C_redirect,h` assumes the next backup hospital accepts. In the simulator, `backup_rejection_rate` defaults to `0.0`; non-zero rejection is stress-tested explicitly in `sensitivity_results.csv`.
- **Simple serial queue model:** Serial resources (`ct_scanner`, `emergency_ot_slots`) add fixed default service minutes (`20m` / `60m`) per acknowledged inbound case rather than a full multi-server hospital scheduling simulator.
- **4-hospital synthetic fixture:** Evaluation uses four fictional sites (`H1–H4`). In severe regimes, simultaneous apparent depletion produces `no_eligible` (`5.4%` for ReadyReach, `9.5%` for Baseline C), triggering a `40m` escalation penalty that inflates `P90` (`59.66m`) and edges ReadyReach behind Nearest (`48.68m`) on tail latency and in `monsoon` (`+0.21m`) / `high_demand` (`+2.22m`).
- **Paired mean CI vs Nearest crosses zero:** Across the 50 held-out shared seeds, `ReadyReach − Baseline A` Mean T2T is `−0.65m [−1.40, +0.15]`, whereas Median (`−3.89m [−5.23, −2.57]`) and Redirections/100 (`−27.6 [−30.4, −24.8]`, lower in `50/50` seeds) clearly favor ReadyReach.

---

## 3. Infrastructure & Technical Limitations

- **No live external integrations:** No BMC/MCGM, 108/EMS, HMS, WhatsApp, IVR, SMS, USSD, or police connections exist.
- **No live GraphHopper server installed:** Local Java/GraphHopper is deferred. `DemoRouteProvider` is the default, while `GraphHopperRouteProvider` is implemented behind env config with mocked tests and automatic cached fallback.
- **Demo persistence & concurrency:** Default SQLite repository and `readyreach_v4`'s in-memory `InboundLedger` are single-process demo components. Production deployment requires atomic multi-user DB transactions (`PostgreSQL/PostGIS`).
- **Simulated role switching:** The Dispatcher / `H1–H4` / Sim Operator role selector is a demo UI switcher, **not real authentication or authorization**.
- **Privacy & regulatory design considerations:** Only synthetic pseudonymous cases and age bands are processed. Architecture choices follow privacy-by-design and data-minimisation principles inspired by **DPDP Act 2023** considerations, but this prototype **does not claim formal legal compliance**; real-world deployment requires legal, institutional, and clinical ethics review.

---

## 4. Presentation Template & Environment Advisories

- **Official Singularity 2.0 PPTX template:** No official hackathon PowerPoint template file was present in the repository. `docs/ReadyReach_Mumbai_Final_Presentation.pptx` is a complete, editable 12-slide presentation draft built from the project's dark-navy/gold visual system; if organizers supply an official slide master template, transfer content directly into those master layouts before final upload.
- **Known non-blocking tool warnings (documented without destructive upgrades):**
  - **Starlette / FastAPI test warning:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` (test-only client warning; runtime unaffected).
  - **Node 26 Vitest warning:** `ExperimentalWarning: localStorage is not available because --localstorage-file was not provided` (shimmed cleanly in `frontend/src/test/setup.ts`).
  - **Bundle splitting:** Safe `manualChunks` configuration splits Leaflet, Recharts/D3, and Lucide icons into dedicated vendor chunks in `frontend/vite.config.ts` without upgrading packages.
  - **npm advisories:** `npm audit --omit=dev` reports **0 production vulnerabilities**. Full `npm audit` reports **5 dev-only test-tooling advisories** (1 moderate `@vitest/mocker`, 2 high `parse5` via `jsdom`, 2 critical `tinypool` via `vitest`); all fixes require breaking major upgrades (`vitest@5.1.2`, `jsdom@31.3.0`) and were intentionally not applied.
