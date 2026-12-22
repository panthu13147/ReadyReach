# ReadyReach Mumbai — Simulation Methodology & Held-Out Results

> **SIMULATED RESULTS:** All outcomes reported below come from a synthetic ground-truth simulator (`simulator/`). They are illustrative hackathon prototype evaluations, **not** clinical evidence, real Mumbai hospital performance, or claims of lives saved.

---

## 1. Experimental Design & Strict Truth Isolation

The batch simulator (`python -m simulator --preset full_eval`) enforces strict architectural separation:

- **`TruthState` (hidden):** Tracks true equipment/staff availability, diversion, consumable capacity depleted by background arrivals (`background_demand_rate = 0.35/min`), serial queue backlog, mid-drive state flips (`mid_drive_flip_prob = 0.09`), and realised noisy ETAs (`eta_noise_std_fraction = 0.12`).
- **`ObservationProcess` (observed):** Produces lagged, noisy, missing snapshots (`reporting_delay_minutes = 4.0`, `report_interval_minutes = 12.0`, `missing_report_rate = 0.14`, `false_positive_rate = 0.08`, `false_negative_rate = 0.03`, `comm_outage_rate = 0.10`, `hospital_ack_rate = 0.78`).
- **Isolation contract:** Every `DecisionPolicy.select()` receives only `ObservedHospitalBundle` and never receives `TruthState`. Arrival-time acceptance and realised Time-to-Treatment (`T2T`) are evaluated exclusively against hidden `TruthState`. Verified by unit tests in `simulator/tests/test_simulator.py`.
- **Immutable scenario tapes:** Each seed generates one deterministic `ScenarioTape` replayed identically across all four strategies and five ablations.
- **Precomputed routes:** Uses `RouteScenario` matrices (zero live GraphHopper HTTP calls).

### Seed Discipline & Bootstrap CIs
- **Training seeds:** `100–119` (sensitivity sweeps ran on `100–107`, `15` cases/seed = `120` cases per parameter point).
- **Held-out evaluation seeds:** `200–249` (`50` seeds × `20` cases/seed = **`1,000` held-out incidents**, balanced `250` each across `normal`, `peak`, `monsoon`, and `high_demand`).
- **Frozen weights:** `readyreach_v4` scoring parameters were **not** tuned on held-out seeds `200–249`.
- **Confidence intervals:** `2,000` deterministic cluster bootstrap resamples across the `50` seeds (`rng_seed = 42`). Note: paired median/P90 deltas in `paired_seed_comparisons.json` average per-seed quantiles across the 50 shared seeds rather than re-bootstrapping pooled 1,000-case quantiles directly.
- **Default backup assumption:** Secondary transfer backup is assumed to accept unless `backup_rejection_rate > 0` (stress-tested explicitly in `sensitivity_results.csv`).

---

## 2. Strategies & Ablations Compared

1. **Baseline A — Nearest:** Lowest normal-origin ETA; ignores static capability, live readiness, diversion, freshness, and flood detours.
2. **Baseline B — Nearest Static:** Lowest normal-origin ETA among hospitals holding required static capabilities; ignores live state, freshness, diversion, and flood detours.
3. **Baseline C — Latest Report:** Filters reported unavailable resources at face value (ignores staleness/age risk, missing-feed conservatism, demand ledger, prep ack, and flood routing).
4. **ReadyReach:** Calls untouched `readyreach_v4.evaluate_match()` with full freshness risk, stale-essential guardrail, inbound ledger, prep acknowledgement decay, flood/traffic routing, and Beta-Binomial reliability history.
5. **Ablations (single component disabled):** `no_freshness`, `no_ledger`, `no_prep_ack`, `no_monsoon_routing`, `no_reliability`.

---

## 3. Held-Out Overall Results (`n = 1,000`, Eval Seeds `200–249`)

Source: [`docs/results/metrics_by_strategy.csv`](results/metrics_by_strategy.csv)

| Strategy | Mean T2T (95% CI) | Median | P90 | Redir / 100 (95% CI) | Mean 2° Delay | Ready @ Arr. | Fresh @ Disp.* | No Elig. | Avg Queue |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline A (Nearest) | `36.50m [35.79, 37.17]` | `39.09m` | **`48.68m`** | `74.3 [71.7, 76.7]` | `16.88m` | `25.7%` | `20.9%` | `0.0%` | `2.21m` |
| Baseline B (Nearest Static) | `36.94m [36.09, 37.73]` | `38.83m` | `52.15m` | `68.8 [66.1, 71.3]` | `15.49m` | `31.2%` | `28.4%` | `0.0%` | **`2.18m`** |
| Baseline C (Latest Report) | `39.24m [38.33, 40.16]` | `37.12m` | `60.41m` | **`41.7 [39.3, 44.3]`** | **`11.04m`** | **`58.3%`** | `30.0%` | `9.5%` | `2.41m` |
| **ReadyReach** | **`35.85m [34.87, 36.77]`** | **`35.55m`** | `59.66m` | `46.7 [44.1, 49.3]` | `11.70m` | `53.3%` | **`36.4%`** | `5.4%` | `2.45m` |

*\*`Fresh @ Disp.` measures whether every active required live resource for the dispatched pathway was observed within TTL (evaluated on true observations across all strategies).*

---

## 4. Paired Comparisons Across 50 Shared Evaluation Seeds

Difference = **`ReadyReach − Baseline`** (negative favors ReadyReach for T2T and redirections; positive favors ReadyReach for Ready %). Source: [`docs/results/paired_seed_comparisons.json`](results/paired_seed_comparisons.json)

| Comparison | Mean T2T Δ (95% CI) | RR Faster (seeds) | Median T2T Δ (95% CI) | P90 T2T Δ (95% CI) | Redir/100 Δ (95% CI) | RR Lower Redir (seeds) |
| --- | --- | --- | --- | --- | --- | --- |
| RR − Baseline A (Nearest) | `−0.65m [−1.40, +0.15]` | `28 / 50` | **`−3.89m [−5.23, −2.57]`** | **`+10.02m [+8.54, +11.49]`** | **`−27.6 [−30.4, −24.8]`** | **`50 / 50`** |
| RR − Baseline B (Nearest Static) | **`−1.09m [−1.92, −0.19]`** | `35 / 50` | **`−3.58m [−4.91, −2.20]`** | **`+7.49m [+5.79, +9.23]`** | **`−22.1 [−25.0, −19.2]`** | `48 / 50` |
| RR − Baseline C (Latest Report) | **`−3.38m [−3.99, −2.84]`** | **`49 / 50`** | **`−3.03m [−4.19, −1.90]`** | `−0.81m [−2.05, +0.38]` | **`+5.0 [+2.9, +6.9]`** | `6 / 50` |

---

## 5. Operating-Regime Breakdown (`n = 250` per regime)

| Regime | Baseline A | Baseline B | Baseline C | ReadyReach | Leader |
| --- | --- | --- | --- | --- | --- |
| `normal` | `30.05m` | `29.76m` | `29.76m` | **`25.90m`** | ReadyReach (`−3.86m` vs B/C) |
| `peak` | `36.57m` | `36.83m` | `38.32m` | **`35.69m`** | ReadyReach (`−0.88m` vs A) |
| `monsoon` | **`40.98m`** | `42.12m` | `45.50m` | `41.19m` | Baseline A (`−0.21m` vs RR) |
| `high_demand` | **`38.39m`** | `39.05m` | `43.37m` | `40.61m` | Baseline A (`−2.22m` vs RR) |

---

## 6. Ablation Study (`n = 1,000` each)

Source: [`docs/results/ablation_results.csv`](results/ablation_results.csv)

| Variant | Mean T2T | Δ vs Full | Redir / 100 | Δ vs Full | No Elig. | Fresh @ Disp. |
| --- | --- | --- | --- | --- | --- | --- |
| **ReadyReach (Full)** | `35.85m` | `0.00m` | `46.7` | `0.0` | `5.4%` | `36.4%` |
| `no_prep_ack` | `39.48m` | **`+3.63m`** | `46.4` | `−0.3` | `5.4%` | `36.4%` |
| `no_monsoon_routing` | `36.59m` | `+0.74m` | `44.9` | `−1.8` | `5.4%` | `43.0%` |
| `no_reliability` | `36.04m` | `+0.19m` | `46.5` | `−0.2` | `5.4%` | `37.1%` |
| `no_freshness` | `35.81m` | `−0.04m` | `40.4` | `−6.3` | **`9.5%`** | `38.8%` |
| `no_ledger` | `35.69m` | `−0.16m` | `47.0` | `+0.3` | `5.3%` | `36.1%` |

---

## 7. Honest Interpretation of Weaknesses & Trade-offs

1. **Overlapping Mean T2T CIs with Baselines A and B:** Marginal CIs overlap (`[34.87, 36.77]` vs `[35.79, 37.17]` and `[36.09, 37.73]`). On paired seeds, `ReadyReach − Baseline A` is `−0.65m [−1.40, +0.15]`, crossing zero.
2. **Baseline A's substantially better P90 (`48.68m` vs `59.66m`, paired Δ `+10.02m`):** Baselines A and B never return `no_eligible` (`0.0%`). In this 4-hospital network, when all four sites appear unavailable/depleted/diverted, ReadyReach (`5.4%`) and Baseline C (`9.5%`) trigger an explicit `turnaround (10m) + no_backup_escalation (30m) = 40m` penalty on top of travel + prep, pushing tail cases into `60–75m`.
3. **Weaker `monsoon` (`+0.21m`) and `high_demand` (`+2.22m`) Mean T2T vs Baseline A:** Under severe congestion and high background demand, more cases hit simultaneous apparent exhaustion (`no_eligible`), inflating ReadyReach's mean penalty relative to always-dispatch-to-nearest.
4. **Baseline C's lower raw redirection rate (`41.7` vs `46.7`):** Baseline C accepts stale feeds at face value and escalates `9.5%` of cases directly to `no_eligible`, whereas ReadyReach penalizes stale feeds while keeping eligible fallbacks active (`5.4%` no-eligible) and dispatching to fresh data more often (`36.4%` vs `30.0%`).
5. **Small `no_ledger` and `no_freshness` mean deltas:** At 4 hospitals with `mean_interarrival = 7.0m`, `no_prep_ack` (`+3.63m`) and `no_monsoon_routing` (`+0.74m`) drive the largest simulated T2T gains, while `no_freshness` raises `no_eligible` from `5.4%` to `9.5%`.

---

## 8. Reproducing All Artifacts

```powershell
.\.venv\Scripts\python.exe -m simulator --preset full_eval --out simulator\outputs\full_eval
```

All tracked copies reside in [`docs/results/`](results/):
- [strategy_t2t_comparison.png](results/strategy_t2t_comparison.png)
- [redirections_comparison.png](results/redirections_comparison.png)
- [ablation_results.png](results/ablation_results.png)
- [normal_vs_monsoon.png](results/normal_vs_monsoon.png)
- [sensitivity_sweeps.png](results/sensitivity_sweeps.png)
- [decision_flip_heatmap.png](results/decision_flip_heatmap.png)
