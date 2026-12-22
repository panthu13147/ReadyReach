# ReadyReach Mumbai — Sources, Public Datasets & Legal References

> **CRITICAL DISTINCTION:** None of the real-world public directories, clinical guidelines, or statutory documents listed below are live-integrated into the ReadyReach Mumbai hackathon prototype. **All hospital coordinates (`H1–H4`), capabilities, ICU/CT/team capacities, patient handover cards, flood polygons, traffic multipliers, and 1,000-case evaluation metrics are fictional and `SIMULATED`.**

---

## 1. Real Public Datasets & Geographic Sources

| Resource | Public URL | Status in Prototype | Notes & Scope |
| --- | --- | --- | --- |
| **BMC Mumbai Hospitals & Health Portal (MCGM)** | [portal.mcgm.gov.in](https://portal.mcgm.gov.in/) · [bmchealth.in](https://bmchealth.in/en/) | Reference only (not ingested live) | Official municipal portals covering Brihanmumbai Municipal Corporation major teaching, peripheral, and specialty hospitals and citizen health directories. **ReadyReach does NOT attach synthetic outage/capacity claims to real BMC facilities.** |
| **BMC Public Health Facilities (Civic Open Data)** | [portal.mcgm.gov.in](https://portal.mcgm.gov.in/) · [opencity.in](https://opencity.in/) *(may block automated HEAD requests)* | Reference only (not ingested live) | Municipal public health facility directories (hospitals, maternity homes, dispensaries, UPHCs) referenced for urban service-tier context only. |
| **National Hospital Directory (India / OGD)** | [data.gov.in](https://www.data.gov.in/) · [data.gov.in/keywords/Hospital](https://www.data.gov.in/keywords/Hospital) | Reference only (not ingested live) | Government of India Open Government Data Platform (GODL-India), cataloguing geocoded public/private facilities and National Identification Number (NIN) hospital records under MoHFW / NIHFW. |
| **Maharashtra OpenStreetMap Extract (Geofabrik)** | [download.geofabrik.de/asia/india/western-zone](https://download.geofabrik.de/asia/india/western-zone/index.html) · [india](https://download.geofabrik.de/asia/india/index.html) | Planned Phase B input (not loaded locally) | Daily `.osm.pbf` regional extracts covering Western India (including Maharashtra / Mumbai Metropolitan Region) suitable for self-hosted GraphHopper routing. |
| **OpenStreetMap Licensing & Attribution (ODbL)** | [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright) · [opendatacommons.org/licenses/odbl](https://opendatacommons.org/licenses/odbl/) | Active attribution (when map tiles load online) | Public basemap tiles are displayed with mandatory `© OpenStreetMap contributors` attribution under the **Open Database License (ODbL)**. Offline local GeoJSON/SVG fallback operates with zero network tiles. |

---

## 2. Routing Engine Documentation

| Resource | Public URL | Status in Prototype | Notes & Scope |
| --- | --- | --- | --- |
| **GraphHopper Routing Engine & Docs** | [docs.graphhopper.com](https://docs.graphhopper.com/) · [github.com/graphhopper/graphhopper](https://github.com/graphhopper/graphhopper) | Optional adapter only (server deferred) | Open-source Java routing engine supporting custom-model flood polygon avoidance. ReadyReach implements `GraphHopperRouteProvider` behind env configuration with mocked integration tests and automatic cached fallback to `DemoRouteProvider`. |

---

## 3. Clinical & Emergency Transport Guidelines

| Resource | Public URL | Status in Prototype | Notes & Scope |
| --- | --- | --- | --- |
| **MoHFW Clinical / Standard Treatment Guidelines** | [mohfw.gov.in](https://www.mohfw.gov.in/) · [nhsrcindia.org/standard-treatment-guidelines](https://nhsrcindia.org/standard-treatment-guidelines) | Conceptual reference (not clinically validated) | Ministry of Health & Family Welfare (MoHFW) and NHSRC Standard Treatment Guidelines for time-critical pathways (major trauma, acute coronary/STEMI, stroke, emergency care). ReadyReach's 6 YAML pathways (`STROKE`, `STEMI`, `CARDIAC_ARREST`, `TRAUMA`, `OBSTETRIC`, `PAEDIATRIC`) are **illustrative fixtures requiring physician sign-off**. |
| **National Ambulance Services (NAS) Operational Guidelines, 2026** | [pib.gov.in](https://www.pib.gov.in/) · [nhsrcindia.org](https://nhsrcindia.org/) | Conceptual reference | MoHFW/NHM operational framework covering AIS-125 ambulance standards, ALS/BLS/PTV tiers, GIS-assisted dispatch planning, Integrated Command & Dispatch Centres (ICDCs), and progressive integration with emergency number `112`. |

---

## 4. Data Privacy & Regulatory Framework

| Resource | Public URL | Status in Prototype | Notes & Scope |
| --- | --- | --- | --- |
| **Digital Personal Data Protection (DPDP) Act, 2023 & Commencement Notification** | [meity.gov.in](https://www.meity.gov.in/) · [dpbi.gov.in](https://dpbi.gov.in/) · [indiacode.gov.in](https://indiacode.gov.in/) | Design considerations only (NO compliance claim) | Enacted August 11, 2023; staggered commencement notified by MeitY on **November 13, 2025** (with DPDP Rules, 2025, establishing the Data Protection Board of India and phased obligations into 2026–2027). ReadyReach processes **zero real PII** (pseudonymous IDs & age bands only) and requires formal legal/institutional review before any live pilot. |

---

## 5. Real Public Data vs. ReadyReach Synthetic Project Data

| Layer | Real Public Source? | What ReadyReach Actually Uses in This Prototype |
| --- | --- | --- |
| **Interactive map background tiles** | **Yes** (when online) | OpenStreetMap raster tiles (`© OpenStreetMap contributors`, ODbL). Automatically switches to local GeoJSON/SVG fallback when offline. |
| **Hospital locations (`H1–H4`)** | **No — Fictional** | Deliberately offset corridor coordinates in [`data/demo_hospitals.json`](../data/demo_hospitals.json). Never linked to real hospital names or fault claims. |
| **Static capabilities & live capacities** | **No — Simulated** | Synthetic fixtures (`ct_scanner`, `icu_beds`, teams, blood units, diversion) in SQLite / JSON. Zero live HMS or BMC/108 APIs. |
| **Patient incidents & handover cards** | **No — Synthetic** | Fictional IDs (`RR-001`), age bands (`55-64`), and simulated vitals. Zero patient names, phone numbers, or Aadhaar IDs. |
| **Traffic regimes & flood polygons** | **No — Simulated** | Deterministic multipliers (`1.0×`, `1.2×`, `1.45×`) and two small closed GeoJSON polygons (`flood_kurla_segment`, `flood_hindmata_segment`). |
| **1,000-case evaluation dataset & charts** | **No — Simulated** | Exported from our isolated ground-truth simulator (`seeds 200–249`, `n = 1,000`): [`docs/datasets/synthetic_incidents_1000.csv`](datasets/synthetic_incidents_1000.csv) & [`docs/results/`](results/). |
