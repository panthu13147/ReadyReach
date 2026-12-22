# ReadyReach Mumbai — 60–90 Second Demo Script

> **Tagline:** *"The right hospital, with the right resources, at the right time."*
>
> **Opening disclosure:** Everything shown uses fictional offset hospitals `H1–H4`, synthetic patient cards, and simulated readiness/flood data. Only optional OpenStreetMap basemap tiles are real public geographic data.

---

## Pre-Demo Setup (Before Judges Arrive)

Terminal 1 — FastAPI backend (fresh in-memory DB):
```powershell
cd C:\Users\panth\Desktop\projects\ReadyReach\backend
$env:DB_PATH=":memory:"
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Terminal 2 — React + Vite frontend:
```powershell
cd C:\Users\panth\Desktop\projects\ReadyReach\frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **http://127.0.0.1:5173** at `1366×768` or `1440×900`. Confirm `Live WS` (green), `SIMULATED DATA`, and clock `21 Dec, 18:30 IST`. Pre-check `SVG Fallback` if Wi-Fi is unreliable.

---

## Timed Rehearsal Sequence (60–90 Seconds)

### `0–10 s` — Emergency near Ghatkopar
- Click **`Create Incident & Rank`** with the default **`STROKE`** pathway from **`Ghatkopar West Corridor`**.
- **Say:** *"A fictional acute stroke case appears near Ghatkopar at 18:30 IST during simulated evening conditions. Everything is synthetic and clearly marked SIMULATED."*

### `10–20 s` — Smart Matching (Why Nearest ≠ Best)
- Point to the **Corridor Map**, **Plan A/B/C matrix**, and **Reserve `H1`** strip.
- **Say:** *"H1 is closest at 7 minutes, but its CT report is 55 minutes stale — beyond the 30-minute TTL. ReadyReach holds H1 back as Plan-A Restricted reserve and recommends verified H2 (17 min, RA-T2T 29.2 min) as Plan A, with H3 (18 min) as Shadow Plan B and H4 (27 min) as Plan C. Scores are heuristics, not calibrated probabilities."*
- Click **`Pre-Alert`** on **`H2`** *(note: optional quick click on Reserve `H1` → `Ping Confirm` sends a confirmation ping too)*.

### `20–30 s` — Hospital Pre-Alert & ED Desk
- Switch the top-right Demo Role selector to **`Role: Hospital H2`** *(simulated role switch, not real auth)*.
- Show the pseudonymous handover card (`RR-001`, age band `55–64`, `LKW 45m`, synthetic vitals) and the **"Not a guaranteed bed reservation"** advisory.
- Click **`Accept Case`** *(point out baseline prep stays `10m` — `ACCEPTED` does not lock a bed or reduce prep!)* → click **`Preparing`** → click **`Mark Ready`** *(prep drops to `0m`, and `Decline` locks because direct `READY → DECLINED` is blocked)*.

### `30–45 s` — Monsoon Disruption
- Click **Simulation Control** → **Controls & Map**.
- Toggle **`Kurla Flood`** ON.
- **Say:** *"A simulated Kurla waterlogging polygon blocks the direct corridor. H2 takes a +4-minute detour (17 → 21 min), the GeoJSON flood zone renders live, and every connected view updates over WebSocket without refreshing."*

### `45–60 s` — Hospital Diversion & Shadow Plan B Promotion
- Select **`H2`** in **Hospital Conditions** and click **`Activate H2 Diversion`** → confirm.
- Switch back to **Dispatcher Console**.
- **Say:** *"Because H2 is already READY, unavailability fires as a separate diversion event — not a silent decline. Plan B (H3) promotes immediately to Plan A, H4 rotates up to Plan B, the handover card transfers intact, and the audit timeline records `PLAN_B_PROMOTED`."*

### `60–90 s` — 1,000-Case Simulation Results & Honest Trade-Offs
- Open **Simulation Control** → **Evaluation Results** (`full_eval`, `n = 1,000`, held-out seeds `200–249`).
- **Say:** *"In our isolated ground-truth simulator across 1,000 synthetic cases, ReadyReach delivers the lowest overall mean T2T (35.85 min), lowest median T2T (35.55 min), highest fresh-dispatch rate (36.4%), and 27.6 fewer redirections per 100 cases than nearest-hospital routing across all 50 held-out seeds. Honestly, though: mean T2T confidence intervals overlap Baselines A and B, Baseline A posts a lower P90 (48.68 vs 59.66 min) and edges ReadyReach during monsoon and high demand because our 5.4% no-eligible escalations carry a 40-minute penalty. All metrics are simulated — clinical validation and live GraphHopper/HMS feeds come next."*
- Close with: ***"Build for the moment that matters."***

---

## Quick Backup Checkpoints (If Judges Ask)
- **Stale confirmation vs patient handover:** Click **`H1 Confirm Timeout`** in Simulation Control → switch to **`Role: Hospital H1`** → confirm the timeout appears inside **Confirmations** (stale status preserved) without fabricating a patient handover card. If an actual pre-alert times out, progression buttons are disabled until a distinct new pre-alert is sent.
- **No-internet fallback:** Toggle **`SVG Fallback`** on the Corridor Map header or toggle **`Toggle Offline`** to show local `localStorage` caching, UUID queue, and stale-conflict protection on reconnect.
- **Manual override:** Click **`Override`** on any candidate to show mandatory reason logging while engine Plan A remains visible for auditability.
