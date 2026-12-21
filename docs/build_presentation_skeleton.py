"""Generate the mandatory ReadyReach Mumbai presentation skeleton (.pptx).

All data points are placeholders or verified architecture/matching specs only.
No simulation outcome numbers are fabricated prior to Phase 5 execution.
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

OUT_PATH = Path(__file__).resolve().parent / "ReadyReach_Mumbai_Presentation_Skeleton.pptx"

NAVY = RGBColor(15, 23, 42)      # #0F172A
SLATE = RGBColor(30, 41, 59)     # #1E293B
WHITE = RGBColor(248, 250, 252)  # #F8FAFC
MUTED = RGBColor(148, 163, 184)  # #94A3B8
GREEN = RGBColor(34, 197, 94)    # #22C55E
AMBER = RGBColor(245, 158, 11)   # #F59E0B
RED = RGBColor(239, 68, 68)      # #EF4444
CYAN = RGBColor(56, 189, 248)    # #38BDF8


def set_bg(slide, color=NAVY) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_badge(slide, text: str = "SIMULATED PROTOTYPE", color=AMBER) -> None:
    box = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.65), Inches(0.32), Inches(2.3), Inches(0.36)
    )
    box.fill.solid()
    box.fill.fore_color.rgb = color
    box.line.fill.background()
    tf = box.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = NAVY
    p.alignment = PP_ALIGN.CENTER


def add_title(slide, title: str, subtitle: str | None = None) -> None:
    tb = slide.shapes.add_textbox(Inches(0.65), Inches(0.35), Inches(9.8), Inches(0.65))
    tf = tb.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = WHITE
    if subtitle:
        tb2 = slide.shapes.add_textbox(Inches(0.65), Inches(0.95), Inches(11.8), Inches(0.4))
        p2 = tb2.text_frame.paragraphs[0]
        p2.text = subtitle
        p2.font.size = Pt(14)
        p2.font.color.rgb = MUTED
    add_badge(slide)


def add_bullets(slide, items: list[str], left=0.75, top=1.6, width=11.8, height=5.0, font_size=18) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"•  {item}"
        p.font.size = Pt(font_size)
        p.font.color.rgb = WHITE
        p.space_after = Pt(14)


def add_placeholder_box(slide, label: str, left, top, width, height) -> None:
    rect = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    rect.fill.solid()
    rect.fill.fore_color.rgb = SLATE
    rect.line.color.rgb = MUTED
    rect.line.width = Pt(1.5)
    tf = rect.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = label
    p.font.size = Pt(14)
    p.font.color.rgb = MUTED
    p.alignment = PP_ALIGN.CENTER


def build_deck(out_path: Path = OUT_PATH) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # 1. Title
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_badge(s, "SIMULATED HACKATHON PROTOTYPE", AMBER)
    tb = s.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.6), Inches(1.4))
    p = tb.text_frame.paragraphs[0]
    p.text = "ReadyReach Mumbai"
    p.font.size = Pt(52)
    p.font.bold = True
    p.font.color.rgb = WHITE
    tb2 = s.shapes.add_textbox(Inches(0.8), Inches(3.2), Inches(11.4), Inches(1.2))
    p2 = tb2.text_frame.paragraphs[0]
    p2.text = (
        "Readiness-aware ambulance-to-hospital coordination & shadow Plan B\n"
        "for Mumbai-style emergency scenarios"
    )
    p2.font.size = Pt(22)
    p2.font.color.rgb = CYAN
    tb3 = s.shapes.add_textbox(Inches(0.8), Inches(5.3), Inches(11.4), Inches(0.8))
    p3 = tb3.text_frame.paragraphs[0]
    p3.text = (
        "Singularity 2.0 Hackathon  |  Advisory simulation only — not a live dispatch system, "
        "medical device, or bed-reservation platform."
    )
    p3.font.size = Pt(13)
    p3.font.color.rgb = MUTED

    # 2. Problem
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Why Nearest Hospital Fails", "Distance ignores operational readiness and Mumbai corridor reality")
    add_bullets(s, [
        "Static capability directories tell you what a facility owns on paper — not whether CT, team, or ICU beds are ready now.",
        "Sending an ambulance to an unready facility triggers costly secondary redirection delay.",
        "Monsoon waterlogging and peak corridor congestion shift ETAs nonlinearly across routes.",
        "Simultaneous arrivals without inbound commitment tracking cause capacity herding on scarce beds and queues on serial scanners.",
    ])

    # 3. Solution & Architecture
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "ReadyReach v4.0 Architecture", "Modular monolith preserving the tested Python matching engine")
    add_placeholder_box(
        s,
        "[DIAGRAM PLACEHOLDER — Insert architecture diagram from docs/architecture.md]\n"
        "React (Dispatcher / Hospital / Sim Consoles + Leaflet SIMULATED Map)\n"
        "↔ FastAPI + SQLite + WebSocket (poll fallback)\n"
        "↔ readyreach_v4 (untouched, 19 passing tests) + RouteProvider (Demo cached / optional GraphHopper)",
        0.75, 1.7, 11.8, 4.9,
    )

    # 4. Three-Stage Matching & Heuristic Formula
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Three-Stage Matching & Scoring", "Config-driven YAML pathways; heuristic risk clearly labelled")
    add_bullets(s, [
        "Stage 1 — Classify: pathway (STROKE, STEMI, CARDIAC_ARREST, TRAUMA, OBSTETRIC, PAEDIATRIC) + conditional flags.",
        "Stage 2 — Filter: hard-exclude missing static capability, active diversion, fresh unavailable resource, or zero uncommitted consumable.",
        "Stage 3 — Rank: RA-T2T = ETA_h + T_prep,h + R_h × C_redirect,h  (R_h is a heuristic in [0,1], NOT a calibrated probability).",
        "Stale-essential guardrail: prevents stale/unknown Plan A when a verified hospital is within configured ETA tolerance (STROKE: 12 min).",
        "Serial resources (CT) add queue wait; consumables (ICU) net only post-snapshot acknowledged demand.",
    ], font_size=17)

    # 5. Mandatory Real vs. Simulated Data Table
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Real vs. Simulated Data Distinction", "Transparent boundary between public geometry and synthetic fixtures")
    rows, cols = 7, 3
    table_shape = s.shapes.add_table(rows, cols, Inches(0.65), Inches(1.55), Inches(12.0), Inches(4.8))
    table = table_shape.table
    headers = ["Layer / Data Element", "Status in MVP", "Source / Disclosure"]
    data = [
        ("Road geometry / map tiles", "OSM-derived (when online)", "OpenStreetMap attribution; offline cached corridor fallback"),
        ("Hospital pins (H1, H2, H3, H4)", "SIMULATED / FICTIONAL", "Offset along plausible corridors; NOT real hospital coordinates"),
        ("ICU / CT / team / blood / diversion", "SIMULATED", "Synthetic JSON/SQLite fixtures; zero real HMS feeds"),
        ("Patient incidents & handover cards", "SIMULATED", "Pseudonymous IDs, age bands & fictional vitals; no real PII"),
        ("Traffic & monsoon flood polygons", "SIMULATED", "Deterministic multipliers & small closed GeoJSON test polygons"),
        ("Batch evaluation outcomes", "SIMULATED RESULTS (Phase 5)", "Independent hidden ground-truth simulator; held-out seeds"),
    ]
    for c_idx, h_text in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.text = h_text
        cell.fill.solid()
        cell.fill.fore_color.rgb = SLATE
        for p in cell.text_frame.paragraphs:
            p.font.bold = True
            p.font.size = Pt(14)
            p.font.color.rgb = CYAN
    for r_idx, row in enumerate(data, start=1):
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.text = val
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r_idx % 2 == 1 else SLATE
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(13)
                p.font.color.rgb = AMBER if c_idx == 1 and "SIMULATED" in val else WHITE

    # 6. Canonical H1–H4 Stroke Scenario
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Canonical Demo: Suspected Stroke (18:30 IST)", "Deterministic clock 2026-12-21T13:00:00Z — fictional H1–H4 sites")
    add_bullets(s, [
        "Initial state: H1 ETA 7m (CT 55m stale) | H2 ETA 17m (verified) | H3 ETA 18m (verified) | H4 ETA 27m (verified).",
        "STROKE stale tolerance = 12 min → Initial Plan A: H2, Plan B: H3, Plan C: H4 (H1 Plan-A restricted).",
        "Variant A (No response): H1 stays STALE/TIMED_OUT — never assumed available; manual phone confirmation shown.",
        "Variant B (CT unavailable): fresh ct_scanner=0 hard-excludes H1.",
        "Flood polygon toggles H2 detour (+4 min → 21 min); H2 diversion promotes H3 → Plan A and H4 → Plan B.",
        "Second incident tests CT serial queue (+20 min) & ICU consumable herding protection.",
    ], font_size=17)

    # 7. Live Prototype Screens Placeholder
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Three Connected Operations Consoles", "Replace placeholders with Phase 6 verified browser screenshots")
    add_placeholder_box(s, "[SCREENSHOT PLACEHOLDER]\nView 1: Dispatcher Console\nPlan A/B/C + Map (SIMULATED watermark)", 0.65, 1.75, 3.85, 4.7)
    add_placeholder_box(s, "[SCREENSHOT PLACEHOLDER]\nView 2: Hospital Console\nHandover card + Resource editor + Confirmations", 4.74, 1.75, 3.85, 4.7)
    add_placeholder_box(s, "[SCREENSHOT PLACEHOLDER]\nView 3: Simulation Operator Panel\nFlood / Traffic / Diversion / Herding / Reset", 8.83, 1.75, 3.85, 4.7)

    # 8. Ground-Truth Simulator Methodology
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Ground-Truth Simulator Design", "Strict separation of hidden hospital truth from observed data")
    add_bullets(s, [
        "Hidden TruthState evolves independently (true capacity, outages, diversion, background arrivals, noisy travel time).",
        "ObservationProcess injects lag, delay, outages, false reports, and portal response latency.",
        "Decision engines see ONLY observed snapshots; arrival outcomes are scored against hidden truth.",
        "Policies compared on identical tapes: Baseline A (nearest), B (nearest static), C (latest-report), ReadyReach.",
        "Ablations: no freshness, no ledger, no prep ack, no monsoon routing, no reliability history.",
        "Seed discipline: training seeds (tuning only) strictly separate from held-out seeds + bootstrap 95% CIs.",
    ], font_size=17)

    # 9. Simulation Results Placeholder (NO FABRICATED NUMBERS)
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Simulation Results — SIMULATED RESULTS", "PLACEHOLDER — Populate ONLY from Phase 5 held-out simulator output")
    add_placeholder_box(
        s,
        "[CHART PLACEHOLDER 1 — Realised T2T (Mean / Median / P90 + 95% CI)]\n"
        "Awaiting Phase 5 simulator/outputs/<run_id>/ output",
        0.65, 1.65, 5.85, 2.55,
    )
    add_placeholder_box(
        s,
        "[CHART PLACEHOLDER 2 — Redirections per 100 Cases]\n"
        "Awaiting Phase 5 simulator/outputs/<run_id>/ output",
        6.83, 1.65, 5.85, 2.55,
    )
    add_placeholder_box(
        s,
        "[CHART PLACEHOLDER 3 — Ablation Delta vs Full ReadyReach]\n"
        "Include honest notes if ReadyReach ties or loses in any regime",
        0.65, 4.45, 5.85, 2.45,
    )
    add_placeholder_box(
        s,
        "[CHART PLACEHOLDER 4 — Sensitivity Sweeps (Age / Error / Flood / Load)]\n"
        "Must display SIMULATED RESULTS watermark, n, and held-out seed range",
        6.83, 4.45, 5.85, 2.45,
    )

    # 10. Safety, Privacy, Limitations & Roadmap
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_title(s, "Safety, Limitations & Future Work", "Honest prototype boundaries before any real-world pilot")
    add_bullets(s, [
        "No diagnosis, no autonomous dispatch, no bed reservation guaranteed by ACCEPTED status.",
        "Heuristic R_h requires real outcome calibration before claiming validated expected T2T.",
        "Single-process SQLite + in-memory InboundLedger are demo-only; production needs atomic DB transactions.",
        "Clinical pathway matrix is illustrative and requires emergency physician & medical-director review.",
        "Privacy-by-design (synthetic pseudonymous cards only); legal/DPDP review required before real deployment.",
        "Future (out of MVP scope): verified GraphHopper + MMR OSM extract, authorised HMS/108 pilots, calibrated risk model.",
    ], font_size=17)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


if __name__ == "__main__":
    saved = build_deck()
    print(f"Wrote {saved}")
