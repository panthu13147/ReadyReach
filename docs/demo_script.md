# ReadyReach Mumbai — 5-Minute Judge Demo Script

> **Pre-demo reminder:** Open with a clear disclosure — *"Everything shown uses fictional hospitals H1–H4, synthetic patient cards, and simulated readiness/flood data. Only the basemap tiles are OSM-derived."*

---

## 0. Startup (Before Judges Arrive)

Terminal 1 (Backend, fresh in-memory state):
```powershell
cd C:\Users\panth\Desktop\projects\ReadyReach\backend
$env:DB_PATH=":memory:"
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Terminal 2 (Frontend):
```powershell
cd C:\Users\panth\Desktop\projects\ReadyReach\frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **http://127.0.0.1:5173** at `1366×768` or `1440×900`. Confirm `Live WS` (green), `SIMULATED DATA`, and `21 Dec, 18:30 IST`.

---

## Act 1 — Canonical Stroke Case & Stale-CT Guardrail (0:00–1:15)

1. Click **Create Incident & Rank** with default **`STROKE`** from **`Ghatkopar West Corridor`**.
2. Point out on the **Dispatcher Console**:
   - **Map hero:** `H1` is closest (`7m`), yet **Plan A is `H2`** (`ETA 16–19m`, `RA-T2T 29.2m`), **Plan B is `H3`** (`17–20m`, `30.2m`), **Plan C is `H4`** (`26–29m`, `39.4m`).
   - **Reserve strip:** `H1` is held back (`STALE`, `PLAN-A RESTRICTED`) because its CT report is **55 minutes old** (above 30m TTL) while verified `H2` is within the `12m` stroke tolerance (`17 − 7 = 10 ≤ 12`).
   - **Decision Basis rail:** Show `17 + 10 + (0.12 × 19) = 29.2 min` and highlight *"heuristic in [0, 1], not a calibrated probability."*
3. Click **`Pre-Alert`** on `Plan A (H2)` and **`Ping Confirm`** on `Reserve H1`.

## Act 2 — Hospital Desk & Shadow Plan B Promotion (1:15–2:30)

1. Switch top-right Demo Role selector to **`Role: Hospital H2`** (note: *simulated role selector, not real auth*).
2. Show **`RR-001`** in H2's queue with synthetic vitals (`BP 158/94`, `HR 92`, `SpO₂ 96`, `LKW 45m`), required prep tags, and the **"Not a guaranteed bed reservation"** advisory.
3. Click **`Accept Case`** → note baseline prep stays `10m` (does not drop on `ACCEPTED`!).
4. Click **`Preparing`** → prep countdown starts.
5. Click **`Mark Ready`** → prep drops to `0m`, and note **`Decline` is now locked** (direct `READY → DECLINED` is blocked by the state machine).
6. In the **Resource Availability Ledger**, click **`Activate Diversion`** on `Diversion Active` and confirm.
7. Switch back to **Dispatcher Console** (live WebSocket update — zero manual refresh!):
   - **`Plan A` promoted to `H3`** (`Plan B` → `H4`), handover card transferred, and `PLAN_B_PROMOTED` logged in **Audit Timeline**.

## Act 3 — Monsoon Flood, Heavy Traffic & Offline Resilience (2:30–3:45)

1. Open **Simulation Control** → **Controls & Map**.
2. Toggle **`Kurla Flood`** ON → red dashed polygon appears, `H2` takes `+4m` flood detour, routes update live.
3. Click **`HEAVY`** traffic (`1.45×`) → show `H3 − H1` gap widens past `12m` (`manual_dispatcher_review_required` warning triggers rather than silently auto-dispatching to stale `H1`!).
4. Click **`SVG Fallback`** on the map header to prove offline local GeoJSON corridor rendering without internet tiles.
5. *(Optional quick check)* Toggle **`Toggle Offline`** → make an action → confirm UUID queue increments → reconnect to show sync/conflict ledger.
6. Click **`+2nd ICU Case (Herd)`** (or **`+2nd STROKE (CT Q)`**) to demonstrate inbound commitment netting & serial CT queue wait.

## Act 4 — 1,000-Case Ground-Truth Evidence & Honesty (3:45–5:00)

1. Switch sub-tab to **Evaluation Results** (`full_eval`, `n = 1,000`, seeds `200–249`).
2. Highlight **three honest takeaways** right from the live report table & 2×2 charts:
   - **Wins:** Lowest overall **Mean T2T (`35.85m`)**, lowest **Median T2T (`35.55m`)**, highest **fresh-dispatch rate (`36.4%`)**, and **−27.6 redirections/100** vs Nearest across **`50/50`** shared seeds.
   - **Trade-offs / limitations:** Mean T2T CI vs Nearest overlaps (`−0.65m [−1.40, +0.15]`); **Baseline A has lower P90 (`48.68m` vs `59.66m`)** and edges ReadyReach in `monsoon`/`high_demand` due to the `40m` `no_eligible` fallback penalty; `Baseline C` has lower raw redirections (`41.7`) partly by escalating `9.5%` to `no_eligible`.
3. Select **`Backup rejection rate`** or **`Hospital outage rate`** in the **Sensitivity Analysis** dropdown to show parameter responsiveness.
4. Close with the real-vs-simulated boundary and next step (physician validation + GraphHopper MMR extract + calibrated risk model).
