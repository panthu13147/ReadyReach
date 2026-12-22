# ReadyReach Mumbai — Data Dictionary

> **Disclosure:** All hospital records, capacities, incidents, vitals, traffic multipliers, flood polygons, and batch simulation metrics are **SIMULATED**. Only optional OpenStreetMap basemap tiles/road geometry (when online) derive from public geographic data with attribution.

---

## 1. Real vs. Simulated Data Boundary

| Data Element | Status | Source / Notes |
| --- | --- | --- |
| Map basemap tiles | Real public (when online) | OpenStreetMap (`© OpenStreetMap contributors`); offline local GeoJSON/SVG fallback available |
| Hospital coordinates (`H1–H4`) | **SIMULATED / FICTIONAL** | Deliberately offset along plausible corridors (`data/demo_hospitals.json`); not real hospital pins |
| Static capabilities, ICU/CT/team/blood, diversion | **SIMULATED** | Synthetic JSON/SQLite fixtures; zero live HMS/hospital feeds |
| Ambulance origin pins & route ETA intervals | **SIMULATED** | Precomputed corridor cache (`data/route_cache/ghatkopar_routes.json`) + scenario multipliers |
| Flood polygons (`flood_kurla_segment`, `flood_hindmata_segment`) | **SIMULATED** | Small closed GeoJSON polygons in `[longitude, latitude]` order for scenario testing only |
| Patient incidents & handover cards | **SIMULATED** | Pseudonymous IDs (`RR-001`), age bands, synthetic vitals; zero PII, names, phones, or Aadhaar |
| Simulator outcomes (`docs/results/`) | **SIMULATED RESULTS** | Independent hidden ground-truth simulation on seeds `200–249` (`n = 1,000`) |

---

## 2. Fictional Hospital Fixtures (`data/demo_hospitals.json`)

Default simulation clock: **`2026-12-21T13:00:00Z` (`18:30 IST`)**.

| Hospital ID | Fictional Label | Offset Coords `(lat, lon)` | Baseline Stroke ETA | Canonical Initial CT Status |
| --- | --- | --- | --- | --- |
| `H1` | H1 — Fictional North-East Unit | `(19.0928, 72.9154)` | `7 min` | `ct_scanner = 1`, **55 min old (`STALE`)** |
| `H2` | H2 — Fictional Central-South Unit | `(19.0645, 72.8998)` | `17 min` | `ct_scanner = 1`, `2 min` old (`VERIFIED`) |
| `H3` | H3 — Fictional North-West Unit | Offset corridor pin | `18 min` | `ct_scanner = 1`, freshly `VERIFIED` |
| `H4` | H4 — Fictional East-Bay Unit | Offset corridor pin | `27 min` | `ct_scanner = 1`, freshly `VERIFIED` |

*(Canonical stroke guardrail tolerance = `12 min` → initial `Plan A: H2`, `Plan B: H3`, `Plan C: H4`, `H1` restricted reserve.)*

---

## 3. Clinical Pathways (`readyreach_v4/configs/pathways.yaml`)

> Illustrative engineering configurations only; require emergency physician and ambulance medical-director review before real use.

| Pathway ID | Required Static | Required Live | Default Prep | Stale ETA Tol. | Conditional Intake Flags (default `false`) |
| --- | --- | --- | --- | --- | --- |
| `STROKE` | `emergency_resuscitation`, `ct_24x7`, `acute_stroke_service` | `ct_scanner`, `stroke_team_available` | `10 min` | `12 min` | `large_vessel_occlusion_suspected`, `neuro_intervention_selected` → adds `neuro_intervention` (static) & `neuro_intervention_available` (live) |
| `STEMI` | `emergency_resuscitation`, `acute_cardiac_pathway` | `cardiac_team_available` | `12 min` | `12 min` | `primary_pci_selected` → adds `pci_service` (static), `cath_lab_operational` (live), `interventional_cardiologist_available` (live) |
| `CARDIAC_ARREST` | `emergency_resuscitation`, `advanced_resuscitation_capability` | `resuscitation_team_available` | `5 min` | `8 min` | `post_rosc`, `critical_care_required` → adds `critical_care` (static), `icu_beds` (live), `ventilators` (live) |
| `TRAUMA` | `emergency_resuscitation`, `trauma_resuscitation`, `emergency_surgical_pathway` | `trauma_team_available` | `12 min` | `10 min` | `operative_intervention_required` (`emergency_ot`, `emergency_ot_operational`), `blood_support_required` (`blood_bank`, `blood_bank_operational`, `o_neg_blood_units`), `critical_care_required` (`critical_care`, `icu_beds`) |
| `OBSTETRIC` | `emergency_resuscitation`, `emergency_obstetric_service` | `obstetric_team_available` | `10 min` | `10 min` | `operative_delivery_required` (`emergency_operative_delivery`, `emergency_ot_operational`), `blood_support_required` (`blood_bank`, `blood_bank_operational`, `o_neg_blood_units`) |
| `PAEDIATRIC` | `emergency_resuscitation`, `paediatric_emergency_capability`, `paediatric_resuscitation` | `paediatric_team_available` | `10 min` | `10 min` | `picu_required` (`picu`, `picu_beds`), `ventilator_required` (`ventilators`) |

---

## 4. Live Resource Vocabulary (`readyreach_v4/configs/resources.yaml`)

| Resource ID | `kind` | `value_type` | Default TTL | Service Time | Operational Meaning |
| --- | --- | --- | --- | --- | --- |
| `diversion_active` | `flag` | `boolean` | `10 min` | — | Available value is `false` (open); fresh `true` hard-excludes site |
| `cardiac_team_available` | `flag` | `boolean` | `20 min` | — | Acute cardiac team on duty |
| `interventional_cardiologist_available` | `flag` | `boolean` | `20 min` | — | Interventional cardiologist available |
| `cath_lab_operational` | `flag` | `boolean` | `20 min` | — | Operational cath lab |
| `resuscitation_team_available` | `flag` | `boolean` | `15 min` | — | Resuscitation team available |
| `ct_scanner` | `serial` | `count` | `30 min` | `20 min` | Operational CT scanners; inbound cases add queue wait |
| `stroke_team_available` | `flag` | `boolean` | `30 min` | — | Acute stroke assessment team available |
| `neuro_intervention_available` | `flag` | `boolean` | `30 min` | — | Neuro-interventional team available |
| `trauma_team_available` | `flag` | `boolean` | `20 min` | — | Trauma team available |
| `emergency_ot_operational` | `flag` | `boolean` | `30 min` | — | Emergency OT operational status |
| `emergency_ot_slots` | `serial` | `count` | `30 min` | `60 min` | Operational emergency OTs; inbound cases add queue wait |
| `blood_bank_operational` | `flag` | `boolean` | `60 min` | — | Blood bank operational status |
| `o_neg_blood_units` | `consumable` | `count` | `30 min` | — | O-negative units; post-snapshot inbound demand subtracted |
| `obstetric_team_available` | `flag` | `boolean` | `20 min` | — | Obstetric team available |
| `paediatric_team_available` | `flag` | `boolean` | `20 min` | — | Paediatric emergency team available |
| `icu_beds` | `consumable` | `count` | `15 min` | — | Available ICU beds; post-snapshot inbound demand subtracted |
| `ventilators` | `consumable` | `count` | `15 min` | — | Available ventilators; post-snapshot inbound demand subtracted |
| `picu_beds` | `consumable` | `count` | `15 min` | — | Available PICU beds; post-snapshot inbound demand subtracted |

---

## 5. Source Tiers, Freshness States & Scoring Parameters

### Four Data Tiers
| Tier | Label | Risk Adjustment | Role in MVP |
| --- | --- | --- | --- |
| `TIER_1` | HMS / API feed | `+0.00` | Simulated adapter only |
| `TIER_2` | Hospital portal | `+0.02` | Primary simulated hospital desk input |
| `TIER_3` | Static facility registry | `+0.10` | Capabilities & offset location only; never live capacity |
| `TIER_4` | Crew handover feedback | `+0.05` | Arrival verification / feedback |

### Derived Freshness States
Never stored permanently — recomputed from `age_minutes = (sim_now - observed_at) / 60`:
- **`VERIFIED`:** Fresh report (`age_minutes <= ttl_minutes`) indicating available.
- **`STALE`:** Report present but `age_minutes > ttl_minutes`.
- **`UNKNOWN`:** No observation present for required live resource.
- **`UNAVAILABLE`:** Fresh report indicating unavailable (`false` for normal flag, `true` for `diversion_active`, `<= 0` for count/uncommitted consumable).

### Scoring Parameters (`readyreach_v4/configs/pathways.yaml`)
- `turnaround_minutes`: `10`
- `no_backup_redirect_minutes`: `30`
- `missing_observation_risk`: `0.65` | `unknown_static_only_risk`: `0.55`
- `age_risk_floor`: `0.02` | `age_risk_ceiling`: `0.45` | `age_risk_ramp_ttl_multiplier`: `8.0`
- `scarce_consumable_risk_bump`: `0.10` when uncommitted count `<= 1`
- `prealert_timeout_risk`: `0.30`
- `reliability_min_observations`: `10` | Beta prior: `alpha=1.0` redirects, `beta=9.0` non-redirects | `noisy_or` combination

---

## 6. Traffic Regimes (`data/demo_scenarios.yaml`)

| Regime | ETA Multiplier | Interval `−/+` (min) | Basis Label |
| --- | --- | --- | --- |
| `normal` | `1.00×` | `−1.0 / +2.0` | Simulated normal-traffic corridor variance |
| `peak` | `1.20×` | `−1.5 / +4.0` | Simulated peak-hour corridor variance |
| `heavy` | `1.45×` | `−2.0 / +7.0` | Simulated heavy-monsoon congestion variance |

Active flood polygons add `+2.0 min` upper uncertainty in addition to corridor detour ETA (`Kurla`: H2 `+4m`, `Hindmata`: H4 `+5m`).

---

## 7. Simulator Output Artifacts (`docs/results/`)

| File | Description |
| --- | --- |
| `simulation_summary.json` | Run metadata, assumptions, strategy/regime/ablation aggregates |
| `scenario_parameters.yaml` | Exact seeds, case count, noise/outage/demand parameters, tuning disclosure |
| `metrics_by_strategy.csv` | Held-out summary (`n = 1,000`) with cluster-bootstrap 95% CIs across 50 seeds |
| `metrics_by_seed.csv` | Per-seed (`200–249`) metrics for all 4 strategies (`200` rows) |
| `paired_seed_comparisons.json` | Paired differences (`ReadyReach − Baseline`) & 95% bootstrap CIs across shared seeds |
| `ablation_results.csv` | Full ReadyReach vs 5 single-feature ablations (`n = 1,000` each) |
| `sensitivity_results.csv` | `94` rows across 12 one-at-a-time sweeps on training seeds `100–107` (`120` cases/pt) |
| `*.png` (6 charts) | Slide-ready matplotlib charts stamped `SIMULATED RESULTS`, `n`, and seed/grid range |

---

## 8. Pre-Alert Lifecycle & Confirmation Separation

- **Patient pre-alert states (`prealerts`):** `NONE → SENT → RECEIVED → ACCEPTED → PREPARING → READY`, with terminal branches `DECLINED` and `TIMED_OUT`.
  - `ACCEPTED` acknowledges intent only and **never** reserves a bed or decreases prep time.
  - `PREPARING` starts elapsed-time prep decay; `READY` zeroes base prep (serial queue wait still applies).
  - `READY` locks direct transitions to `DECLINED`/`TIMED_OUT`/`ACCEPTED`/`PREPARING` (`409 INVALID_PREALERT_TRANSITION`); post-`READY` unavailability uses a distinct diversion or resource-outage event.
  - `DECLINED` and `TIMED_OUT` are **terminal** for that pre-alert attempt (`409 INVALID_PREALERT_TRANSITION` on further progression). Retrying requires a distinct resend (`POST /api/incidents/{id}/prealerts`), which emits a fresh `PREALERT_SENT` audit entry (`is_resend: true`).
- **Stale-resource confirmation pings (`confirmations`):** Tracked separately (`PENDING`, `CONFIRMED`, `UNAVAILABLE`, `TIMED_OUT`). Triggering `TRIGGER_NO_RESPONSE` without an existing pre-alert records a `TIMED_OUT` confirmation ping only — it preserves stale status and never fabricates a full patient handover card.
