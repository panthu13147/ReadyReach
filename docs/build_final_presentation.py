"""Generate the final editable 12-slide ReadyReach Mumbai presentation.

Output: docs/ReadyReach_Mumbai_Final_Presentation.pptx
Strictly grounded in verified source code, docs/screenshots/, live engine output,
and actual held-out Phase 5 simulation results in docs/results/ (n = 1,000, seeds 200-249).

NOTE: No official Singularity 2.0 PowerPoint master template was present in the
workspace. This deck is a completed editable draft ready for direct transfer
into the official master template if provided before final upload.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
SHOTS = ROOT / "screenshots"
OUT_PATH = ROOT / "ReadyReach_Mumbai_Final_Presentation.pptx"

# ReadyReach frozen midnight-navy + muted gold design system
BG = RGBColor(7, 11, 18)            # #070B12
PANEL = RGBColor(11, 17, 27)        # #0B111B
PANEL_ALT = RGBColor(14, 21, 33)    # #0E1521
ELEV = RGBColor(16, 23, 36)         # #101724
LINE = RGBColor(30, 42, 61)         # #1E2A3D
LINE_HI = RGBColor(44, 60, 86)      # #2C3C56
GOLD = RGBColor(207, 160, 72)       # #CFA048
GOLD_HI = RGBColor(232, 195, 115)   # #E8C373
WHITE = RGBColor(236, 241, 248)     # #ECF1F8
SOFT = RGBColor(203, 213, 225)      # #CBD5E1
MUTED = RGBColor(148, 163, 184)     # #94A3B8
GREEN = RGBColor(52, 184, 135)      # #34B887
AMBER = RGBColor(217, 155, 56)      # #D99B38
RED = RGBColor(223, 94, 103)        # #DF5E67
BLUE = RGBColor(86, 156, 214)       # #569CD6

FONT_UI = "Segoe UI"
FONT_MONO = "Consolas"
SLIDE_W = 13.333
SLIDE_H = 7.5


def set_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def rect(slide, left, top, w, h, fill=PANEL, border=LINE, border_pt=0.75):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    return sh


def accent_bar(slide, left, top, w, h, color=GOLD) -> None:
    rect(slide, left, top, w, h, fill=color, border=None)


def textbox(
    slide,
    left,
    top,
    w,
    h,
    text: str,
    size=11.5,
    color=WHITE,
    bold=False,
    italic=False,
    font=FONT_UI,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    line_spacing=1.18,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.line_spacing = line_spacing
    p.font.name = font
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.italic = italic
    p.font.color.rgb = color
    return tb


def bullets(
    slide,
    left,
    top,
    w,
    h,
    items: list[tuple[str, str] | str],
    size=10.5,
    space_after=6,
    bullet_color=GOLD_HI,
    body_color=SOFT,
    lead_color=WHITE,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
        r0 = p.add_run()
        r0.text = "▪  "
        r0.font.name = FONT_UI
        r0.font.size = Pt(size)
        r0.font.color.rgb = bullet_color
        if isinstance(item, tuple):
            lead, rest = item
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT_UI
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = lead_color
            r2 = p.add_run()
            r2.text = rest
            r2.font.name = FONT_UI
            r2.font.size = Pt(size)
            r2.font.color.rgb = body_color
        else:
            r1 = p.add_run()
            r1.text = item
            r1.font.name = FONT_UI
            r1.font.size = Pt(size)
            r1.font.color.rgb = body_color
    return tb


def fit_image(slide, img_path: Path, left, top, max_w, max_h, frame=True, frame_color=LINE_HI):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    box_ratio = max_w / max_h
    if ratio >= box_ratio:
        w = max_w
        h = w / ratio
    else:
        h = max_h
        w = h * ratio
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    if frame:
        rect(slide, x - 0.03, y - 0.03, w + 0.06, h + 0.06, fill=PANEL, border=frame_color, border_pt=0.8)
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    return x, y, w, h


def add_chrome(
    slide,
    slide_num: int,
    kicker: str,
    title: str,
    subtitle: str,
    criterion: str,
    badge_text: str = "SIMULATED PROTOTYPE",
) -> None:
    set_bg(slide)
    accent_bar(slide, 0, 0, SLIDE_W, 0.055, GOLD)
    textbox(slide, 0.55, 0.21, 9.2, 0.22, kicker.upper(), size=8.4, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(slide, 0.55, 0.41, 9.85, 0.44, title, size=22, color=WHITE, bold=True)
    textbox(slide, 0.55, 0.87, 12.1, 0.27, subtitle, size=10.2, color=MUTED)
    badge = rect(slide, 10.48, 0.27, 2.30, 0.30, fill=RGBColor(24, 21, 14), border=GOLD, border_pt=0.9)
    btf = badge.text_frame
    btf.word_wrap = False
    btf.vertical_anchor = MSO_ANCHOR.MIDDLE
    bp = btf.paragraphs[0]
    bp.text = badge_text
    bp.alignment = PP_ALIGN.CENTER
    bp.font.name = FONT_MONO
    bp.font.size = Pt(7.6)
    bp.font.bold = True
    bp.font.color.rgb = GOLD_HI
    accent_bar(slide, 0.55, 1.20, 12.23, 0.015, LINE)
    accent_bar(slide, 0.55, 7.06, 12.23, 0.012, LINE)
    textbox(
        slide, 0.55, 7.12, 9.8, 0.26,
        f"ReadyReach Mumbai  •  Singularity 2.0 Hackathon  •  Judging Criterion: {criterion}",
        size=7.9, color=MUTED, font=FONT_MONO,
    )
    textbox(
        slide, 11.55, 7.12, 1.23, 0.26,
        f"{slide_num:02d} / 12", size=8.2, color=GOLD_HI, bold=True, font=FONT_MONO, align=PP_ALIGN.RIGHT,
    )


def _set_cell_border(cell, side: str, color_hex: str = "1E2A3D", width_emu: str = "9525") -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn(f"a:{side}"))
    if existing is not None:
        tcPr.remove(existing)
    ln = OxmlElement(f"a:{side}")
    ln.set("w", width_emu)
    ln.set("cap", "flat")
    ln.set("cmpd", "sng")
    ln.set("algn", "ctr")
    solidFill = OxmlElement("a:solidFill")
    srgb = OxmlElement("a:srgbClr")
    srgb.set("val", color_hex)
    solidFill.append(srgb)
    ln.append(solidFill)
    tcPr.append(ln)


def _clear_table_style(tbl) -> None:
    tblPr = tbl._tbl.tblPr
    for attr in ("bandRow", "firstRow", "bandCol", "lastRow", "firstCol", "lastCol"):
        tblPr.set(attr, "0")
    ts = tblPr.find(qn("a:tableStyleId"))
    if ts is not None:
        tblPr.remove(ts)


def style_table_cell(
    cell,
    text: str,
    bg,
    fg=WHITE,
    size=9.0,
    bold=False,
    font=FONT_UI,
    align=PP_ALIGN.LEFT,
    is_header: bool = False,
):
    cell.fill.solid()
    cell.fill.fore_color.rgb = bg
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.08)
    cell.margin_right = Inches(0.06)
    cell.margin_top = Inches(0.04)
    cell.margin_bottom = Inches(0.04)
    _set_cell_border(cell, "lnL", "1E2A3D", "9525")
    _set_cell_border(cell, "lnR", "1E2A3D", "9525")
    _set_cell_border(cell, "lnT", "2C3C56" if is_header else "1E2A3D", "9525")
    _set_cell_border(cell, "lnB", "CFA048" if is_header else "1E2A3D", "15875" if is_header else "9525")
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.font.name = font
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = fg


def build_deck(out_path: Path = OUT_PATH) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # ------------------------------------------------------------------
    # SLIDE 1 — Project Introduction
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    accent_bar(s, 0, 0, SLIDE_W, 0.085, GOLD)

    # Left hero title frame + right live console preview
    rect(s, 0.55, 0.72, 6.95, 5.25, fill=PANEL, border=LINE_HI, border_pt=0.9)
    accent_bar(s, 0.55, 0.72, 0.10, 5.25, GOLD)

    badge = rect(s, 0.90, 1.05, 3.30, 0.30, fill=RGBColor(24, 21, 14), border=GOLD, border_pt=0.9)
    btf = badge.text_frame
    btf.vertical_anchor = MSO_ANCHOR.MIDDLE
    bp = btf.paragraphs[0]
    bp.text = "SINGULARITY 2.0  •  SIMULATED PROTOTYPE"
    bp.alignment = PP_ALIGN.CENTER
    bp.font.name = FONT_MONO
    bp.font.size = Pt(7.8)
    bp.font.bold = True
    bp.font.color.rgb = GOLD_HI

    textbox(s, 0.90, 1.58, 6.2, 0.85, "ReadyReach\nMumbai", size=44, color=WHITE, bold=True, line_spacing=1.02)
    textbox(
        s, 0.90, 3.05, 6.2, 0.42,
        "Intelligent Ambulance Routing & Hospital Pre-Alert",
        size=15.5, color=GOLD_HI, bold=True,
    )
    accent_bar(s, 0.90, 3.55, 1.5, 0.035, GOLD)
    textbox(
        s, 0.90, 3.76, 6.15, 0.72,
        "“The right hospital, with the right resources, at the right time.”",
        size=16.5, color=SOFT, italic=True, line_spacing=1.25,
    )
    textbox(
        s, 0.90, 4.72, 6.1, 0.92,
        "Advisory decision-support prototype evaluating live readiness, freshness risk, "
        "monsoon route disruptions, preparation time, and Shadow Plan B backups.\n\n"
        "All hospitals (H1–H4), patient cases, traffic multipliers & results are synthetic (SIMULATED).",
        size=9.8, color=MUTED, line_spacing=1.28,
    )

    # Right: subtle live Dispatcher preview
    fit_image(s, SHOTS / "dispatcher_1440x900_flood.png", 7.75, 0.95, 5.03, 3.15, frame_color=GOLD)
    textbox(
        s, 7.75, 4.20, 5.03, 0.28,
        "Live Prototype • Dispatcher Console (1440×900, SIMULATED)",
        size=8.2, color=GOLD_HI, font=FONT_MONO, align=PP_ALIGN.CENTER,
    )

    # Key artifact stats strip under image
    kpi_items = [
        ("6", "YAML Pathways"),
        ("4", "Fictional Sites"),
        ("1,000", "Held-Out Sim Cases"),
    ]
    for i, (num, lbl) in enumerate(kpi_items):
        kx = 7.75 + i * 1.71
        rect(s, kx, 4.70, 1.60, 1.27, fill=ELEV, border=LINE_HI)
        accent_bar(s, kx, 4.70, 1.60, 0.045, GOLD)
        textbox(s, kx + 0.08, 4.94, 1.44, 0.42, num, size=22, color=GOLD_HI, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        textbox(s, kx + 0.08, 5.44, 1.44, 0.34, lbl, size=8.5, color=MUTED, align=PP_ALIGN.CENTER)

    # Template disclosure bar
    rect(s, 0.55, 6.26, 12.23, 0.54, fill=ELEV, border=LINE_HI)
    textbox(
        s, 0.74, 6.39, 11.85, 0.30,
        "SUBMISSION NOTE: No official Singularity 2.0 PPTX master template was provided in the workspace. "
        "This deck is a completed editable draft ready for direct transfer into the official master if supplied.",
        size=8.8, color=GOLD_HI, font=FONT_MONO,
    )
    accent_bar(s, 0.55, 7.06, 12.23, 0.012, LINE)
    textbox(s, 0.55, 7.12, 9.5, 0.26, "ReadyReach Mumbai  •  Singularity 2.0 Hackathon  •  Advisory Prototype Only", size=7.9, color=MUTED, font=FONT_MONO)
    textbox(s, 11.55, 7.12, 1.23, 0.26, "01 / 12", size=8.2, color=GOLD_HI, bold=True, font=FONT_MONO, align=PP_ALIGN.RIGHT)

    # ------------------------------------------------------------------
    # SLIDE 2 — The Mumbai Emergency Gap (+ Fictional Patient Scenario)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 2, "02  •  The Mumbai Emergency Gap",
        "Why Nearest-Hospital Routing Fails When Readiness Is Hidden",
        "In time-critical emergencies, distance is only one variable — unverified scanners, absent teams, floods & transfers dominate treatment delay",
        "Problem & Relevance",
    )

    # Left: 6 structured gap drivers (2x3 flat grid)
    gaps = [
        ("Hospital Capacity Uncertainty", RED, "Static directories show beds on paper — not live ICU or bay saturation."),
        ("Missing On-Duty Specialists", RED, "A stroke or cardiac facility without an active team delays care on arrival."),
        ("Avoidable Secondary Transfers", AMBER, "Door-step redirection wastes arrival, turnaround & re-transport minutes."),
        ("Mumbai Corridor Congestion", AMBER, "Peak-hour swings make fixed travel-time estimates dangerously optimistic."),
        ("Monsoon Waterlogging", BLUE, "Localized flooding (e.g., Kurla / Hindmata) blocks specific road segments."),
        ("Fragmented Coordination", BLUE, "Ambulances lack structured pre-alerts and hospitals fear silent bed locks."),
    ]
    for idx, (head, col, body) in enumerate(gaps):
        c_i, r_i = idx % 2, idx // 2
        gx = 0.55 + c_i * 3.85
        gy = 1.48 + r_i * 1.72
        rect(s, gx, gy, 3.65, 1.50, fill=PANEL, border=LINE)
        accent_bar(s, gx, gy, 0.07, 1.50, col)
        textbox(s, gx + 0.20, gy + 0.18, 3.28, 0.36, head, size=12.0, color=WHITE, bold=True)
        textbox(s, gx + 0.20, gy + 0.62, 3.28, 0.72, body, size=10.2, color=SOFT, line_spacing=1.22)

    # Right: Single consistent fictional patient scenario (threads through deck!)
    rect(s, 8.35, 1.48, 4.43, 4.94, fill=PANEL_ALT, border=GOLD, border_pt=1.0)
    accent_bar(s, 8.35, 1.48, 4.43, 0.06, GOLD)
    textbox(s, 8.60, 1.68, 3.95, 0.24, "RUNNING FICTIONAL PATIENT SCENARIO", size=8.4, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(s, 8.60, 1.98, 3.95, 0.40, "Case RR-001 — Acute Stroke", size=17, color=WHITE, bold=True)
    textbox(s, 8.60, 2.40, 3.95, 0.24, "Ghatkopar West Corridor  •  18:30 IST (Sim.)", size=9.2, color=MUTED, font=FONT_MONO)

    story = [
        ("Patient (Synthetic):", "Age band 55–64, suspected acute stroke, last-known-well 45m ago, BP 158/94, SpO₂ 96%."),
        ("Nearest Hospital — H1:", "Only 7 min away, BUT its CT scanner report is 55 min stale (past 30m TTL)."),
        ("What Distance Routing Does:", "Sends RR-001 blind to H1. If CT is down, turnaround + secondary transfer adds ~18+ min."),
        ("What ReadyReach Does:", "Holds H1 as Plan-A Restricted reserve; selects verified H2 (17 min), with H3 (18 min) as Shadow Plan B."),
    ]
    bullets(s, 8.58, 2.86, 3.98, 2.80, story, size=10.0, space_after=11, bullet_color=GOLD_HI)

    rect(s, 8.60, 5.76, 3.93, 0.48, fill=RGBColor(26, 21, 13), border=AMBER, border_pt=0.8)
    textbox(
        s, 8.74, 5.86, 3.65, 0.30,
        "Fictional offset sites only — no real patient data or real hospital fault claims.",
        size=8.4, color=AMBER, font=FONT_MONO, align=PP_ALIGN.CENTER,
    )

    rect(s, 0.55, 6.56, 12.23, 0.36, fill=ELEV, border=LINE)
    textbox(
        s, 0.72, 6.63, 11.9, 0.22,
        "CORE PREMISE:  The fastest ambulance drive is useless if the receiving hospital cannot start definitive treatment on arrival.",
        size=9.2, color=GOLD_HI, font=FONT_MONO,
    )

    # ------------------------------------------------------------------
    # SLIDE 3 — Stakeholders & Visual Before / After Comparison
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 3, "03  •  Stakeholders & Pain Points",
        "Four Stakeholders — Before vs. After ReadyReach",
        "Advisory coordination layered cleanly onto existing emergency workflows without forcing heavy integrations or removing human control",
        "Problem & Relevance",
    )

    # Column header labels
    rect(s, 0.55, 1.44, 2.55, 0.42, fill=ELEV, border=LINE_HI)
    textbox(s, 0.70, 1.54, 2.25, 0.24, "STAKEHOLDER", size=9.2, color=GOLD_HI, bold=True, font=FONT_MONO)

    rect(s, 3.22, 1.44, 4.70, 0.42, fill=RGBColor(32, 18, 22), border=RED, border_pt=0.9)
    textbox(s, 3.38, 1.54, 4.38, 0.24, "✕  BEFORE — SILOED, DISTANCE-FIRST", size=9.2, color=RED, bold=True, font=FONT_MONO)

    rect(s, 8.08, 1.44, 4.70, 0.42, fill=RGBColor(14, 30, 25), border=GREEN, border_pt=0.9)
    textbox(s, 8.24, 1.54, 4.38, 0.24, "✓  AFTER — READYREACH ADVISORY", size=9.2, color=GREEN, bold=True, font=FONT_MONO)

    rows_ba = [
        ("Ambulance Crews",
         "No advance view of CT/team outages or diversion; repeat patient handover manually if redirected at the door.",
         "Single pseudonymous handover card transfers intact to Shadow Plan B on decline or diversion. Never waits on-scene for portal ACK."),
        ("Emergency Dispatchers",
         "Static directories, ad-hoc phone chasing, and no visibility into TTL staleness or simultaneous ambulance herding.",
         "Unified Corridor Map, Plan A/B/C with ETA intervals, freshness risk, exclusion reasons & logged manual override."),
        ("Receiving Hospitals",
         "Surprise critical arrivals, portal form fatigue, and hesitation to click 'Accept' if it implies locking a scarce ICU bed.",
         "Low-tap scoped desk (H1–H4), dynamic resource ledger, one-tap pings & explicit non-reservation policy (ACCEPTED ≠ bed lock)."),
        ("Patients & Families",
         "Avoidable inter-hospital transfers lose precious minutes in stroke, STEMI, cardiac arrest, trauma, obstetric & paediatric cases.",
         "Steers arrivals toward freshly verified ready facilities, tracks CT/OT queues, and discloses uncertainty transparently."),
    ]
    for i, (who, before, after) in enumerate(rows_ba):
        ry = 2.00 + i * 1.12
        rect(s, 0.55, ry, 2.55, 0.98, fill=PANEL, border=LINE_HI)
        accent_bar(s, 0.55, ry, 0.06, 0.98, GOLD)
        textbox(s, 0.72, ry + 0.14, 2.25, 0.70, who, size=11.5, color=WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)

        rect(s, 3.22, ry, 4.70, 0.98, fill=RGBColor(20, 14, 18), border=LINE)
        textbox(s, 3.40, ry + 0.12, 4.35, 0.74, before, size=9.8, color=SOFT, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.2)

        textbox(s, 7.92, ry + 0.30, 0.16, 0.36, "→", size=13, color=GOLD_HI, bold=True, align=PP_ALIGN.CENTER)

        rect(s, 8.08, ry, 4.70, 0.98, fill=RGBColor(11, 22, 20), border=LINE)
        textbox(s, 8.26, ry + 0.12, 4.35, 0.74, after, size=9.8, color=WHITE, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.2)

    rect(s, 0.55, 6.52, 12.23, 0.38, fill=ELEV, border=LINE_HI)
    textbox(
        s, 0.74, 6.60, 11.85, 0.24,
        "DESIGN INVARIANT:  Human dispatchers & clinicians retain final authority — software advises and degrades gracefully when feeds go stale.",
        size=9.1, color=GOLD_HI, font=FONT_MONO,
    )

    # ------------------------------------------------------------------
    # SLIDE 4 — Our Solution: E[T2T] + Worked H1 vs H2 Example
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 4, "04  •  Our Solution — E[T2T] / RA-T2T",
        "Expected Time-to-Treatment — Worked H1 vs. H2",
        "Prototype balances travel, prep/queue, readiness uncertainty & redirection cost — with actual engine outputs from RR-001 (STROKE)",
        "Innovation & Technical Depth",
    )

    # Formula block
    rect(s, 0.55, 1.44, 6.10, 1.62, fill=PANEL, border=LINE_HI)
    accent_bar(s, 0.55, 1.44, 6.10, 0.055, GOLD)
    textbox(s, 0.76, 1.59, 5.7, 0.22, "CONCEPTUAL E[T2T]  →  PROTOTYPE RA-T2T HEURISTIC", size=8.3, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(s, 0.76, 1.90, 5.7, 0.34, "RA-T2T_h = ETA_h + T_prep,h + R_h × C_redirect,h", size=11.6, color=WHITE, bold=True, font=FONT_MONO)
    textbox(s, 0.76, 2.30, 5.7, 0.28, "C_redirect,h = max(0, T_turn + ETA_{h→b} + T_prep,b − T_prep,h)", size=9.4, color=BLUE, font=FONT_MONO)
    textbox(
        s, 0.76, 2.64, 5.7, 0.32,
        "T_turn = 10m  •  No-backup fallback = 30m  •  R_h ∈ [0,1] heuristic (NOT calibrated P).",
        size=8.4, color=MUTED, font=FONT_MONO,
    )

    # Worked H1 vs H2 comparison table (exact live engine values!)
    textbox(s, 0.55, 3.22, 6.10, 0.22, "WORKED RR-001 STROKE EXAMPLE — LIVE ENGINE OUTPUT (2026-12-21T13:00Z)", size=8.2, color=GOLD_HI, bold=True, font=FONT_MONO)
    wt_sh = s.shapes.add_table(4, 3, Inches(0.55), Inches(3.48), Inches(6.10), Inches(2.26))
    wt = wt_sh.table
    _clear_table_style(wt)
    for idx, w in enumerate([1.85, 2.12, 2.13]):
        wt.columns[idx].width = Inches(w)
    for c, h in enumerate(["Model Component", "H1 — Closest (STALE)", "H2 — Selected Plan A"]):
        style_table_cell(wt.cell(0, c), h, ELEV, AMBER if c == 1 else (GREEN if c == 2 else GOLD_HI), size=8.8, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT, is_header=True)

    worked = [
        ("Travel ETA  +  Prep", "7.0m  +  10.0m  (55m old CT)", "17.0m  +  10.0m  (2m old CT)"),
        ("R_h × C_redirect", "0.1668 × 18.0m = +3.00m", "0.115 × 19.0m = +2.19m"),
        ("RA-T2T  →  Decision", "20.00m  →  RESTRICTED*", "29.19m  →  PLAN A ✓"),
    ]
    for r, row in enumerate(worked, start=1):
        bg = PANEL if r % 2 == 1 else PANEL_ALT
        for c, val in enumerate(row):
            fg = AMBER if (r == 3 and c == 1) else (GREEN if (r == 3 and c == 2) else WHITE)
            style_table_cell(wt.cell(r, c), val, bg, fg, size=8.8, bold=(c == 0 or r == 3), font=FONT_MONO if c > 0 else FONT_UI, align=PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT)

    # Guardrail explanation box
    rect(s, 0.55, 5.88, 6.10, 0.96, fill=RGBColor(26, 21, 13), border=AMBER, border_pt=0.9)
    accent_bar(s, 0.55, 5.88, 0.08, 0.96, AMBER)
    textbox(
        s, 0.74, 6.00, 5.75, 0.74,
        "*WHY H2 BEATS H1 DESPITE LOWER RAW SCORE:  H1's CT report is 55m old (>30m TTL). "
        "Verified H2 is +10.0m slower than H1 — within the 12m STROKE guardrail tolerance — so H1 is held in "
        "Reserve until confirmed. Above 12m, H1 flags manual_dispatcher_review_required.",
        size=8.9, color=WHITE, line_spacing=1.2,
    )

    # Right: Decision-flip heatmap PNG
    fit_image(s, RES / "decision_flip_heatmap.png", 6.88, 1.44, 5.90, 4.90)
    textbox(
        s, 6.88, 6.42, 5.90, 0.36,
        "SIMULATED decision-flip grid (n = 525) from untouched readyreach_v4.evaluate_match(): "
        "Plan A shifts as stale H1 CT age & ETA gap change.",
        size=8.3, color=MUTED, font=FONT_MONO, align=PP_ALIGN.CENTER,
    )

    # ------------------------------------------------------------------
    # SLIDE 5 — Hospital Matching Algorithm (5-Step Flow + 6 Pathways)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 5, "05  •  Hospital Matching Algorithm",
        "Five-Step Config-Driven Matching Across Six Emergency Pathways",
        "All clinical rules live in validated YAML (readyreach_v4/configs/) — zero pathway rules hard-coded in React",
        "Technical Depth & Clinical Feasibility",
    )

    steps5 = [
        ("1. CLASSIFY", BLUE, "Emergency pathway\n+ conditional flags"),
        ("2. CAPABILITY", BLUE, "Hard-filter static\nfacility registry"),
        ("3. READINESS", RED, "Filter diversion, outage\n& zero uncommitted"),
        ("4. RA-T2T RANK", GOLD, "Score ETA + prep/Q\n+ heuristic risk"),
        ("5. PLAN A / B / C", GREEN, "Stale guardrail + shadow\nbackup promotion"),
    ]
    for i, (head, col, desc) in enumerate(steps5):
        bx = 0.55 + i * 2.49
        rect(s, bx, 1.46, 2.26, 1.18, fill=PANEL, border=LINE_HI)
        accent_bar(s, bx, 1.46, 2.26, 0.055, col)
        textbox(s, bx + 0.12, 1.62, 2.02, 0.26, head, size=9.2, color=col, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        textbox(s, bx + 0.12, 1.94, 2.02, 0.58, desc, size=9.3, color=SOFT, align=PP_ALIGN.CENTER, line_spacing=1.18)
        if i < 4:
            textbox(s, bx + 2.26, 1.88, 0.23, 0.30, "→", size=14, color=GOLD_HI, bold=True, align=PP_ALIGN.CENTER)

    tbl_sh = s.shapes.add_table(7, 5, Inches(0.55), Inches(2.90), Inches(12.23), Inches(3.16))
    t = tbl_sh.table
    _clear_table_style(t)
    for idx, w in enumerate([1.78, 3.05, 2.75, 1.35, 3.30]):
        t.columns[idx].width = Inches(w)
    for c, h in enumerate(["Pathway", "Required Static", "Required Live", "Prep / Tol.", "Conditional Flag (default OFF)"]):
        style_table_cell(t.cell(0, c), h, ELEV, GOLD_HI, size=9.2, bold=True, font=FONT_MONO, is_header=True)

    pathways = [
        ("STROKE", "Resus, CT 24×7, Acute stroke", "CT scanner (serial 20m), Stroke team", "10m / 12m", "neuro_intervention_selected → neuro lab/team"),
        ("STEMI", "Resus, Acute cardiac", "Cardiac team", "12m / 12m", "primary_pci_selected → PCI, cath lab, cardiol."),
        ("CARDIAC_ARREST", "Resus, Advanced resus", "Resuscitation team", "5m / 8m", "critical_care_required → ICU beds, ventilators"),
        ("TRAUMA", "Resus, Trauma, Emerg. surgery", "Trauma team", "12m / 10m", "blood_support / operative → OT, O-neg blood"),
        ("OBSTETRIC", "Resus, Emerg. obstetric", "Obstetric team", "10m / 10m", "operative_delivery → OT, blood bank/O-neg"),
        ("PAEDIATRIC", "Resus, Paed. ED & resus", "Paediatric team", "10m / 10m", "picu_required / vent → PICU beds, ventilators"),
    ]
    for r, row in enumerate(pathways, start=1):
        bg = PANEL if r % 2 == 1 else PANEL_ALT
        for c, val in enumerate(row):
            style_table_cell(t.cell(r, c), val, bg, GOLD_HI if c == 0 else WHITE, size=9.0, bold=(c == 0), font=FONT_MONO if c in (0, 3) else FONT_UI)

    rect(s, 0.55, 6.24, 12.23, 0.60, fill=RGBColor(26, 21, 13), border=AMBER, border_pt=0.9)
    accent_bar(s, 0.55, 6.24, 0.08, 0.60, AMBER)
    textbox(
        s, 0.75, 6.36, 11.85, 0.36,
        "HEURISTIC DISCLAIMER:  Readiness-risk values R_h ∈ [0, 1] are configurable noisy-OR heuristics — NOT calibrated probabilities or statistically validated expected values. "
        "Startup config_validator checks all YAML resource references; pathways require physician sign-off before clinical use.",
        size=8.9, color=WHITE, line_spacing=1.18,
    )

    # ------------------------------------------------------------------
    # SLIDE 6 — Four-Tier Readiness & Real vs. Simulated
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 6, "06  •  Four-Tier Hospital Readiness",
        "Tiered Observations, Freshness States & Real vs. Simulated Data",
        "Every observation carries source tier, UTC timestamp & derived TTL state — silence never becomes availability",
        "Clinical Feasibility & Honesty",
    )

    tiers = [
        ("TIER 1", "Direct Hospital API", "+0.00", BLUE, "Future authorised HMS feed; simulated adapter only in MVP."),
        ("TIER 2", "Hospital Web Portal", "+0.02", GREEN, "Primary pilot input; staff update low-tap resource ledger."),
        ("TIER 3", "Static Facility Registry", "+0.10", AMBER, "Capabilities & offset coords only; NEVER live capacity."),
        ("TIER 4", "Ambulance Crew Feedback", "+0.05", GOLD_HI, "Arrival verification feeding optional Beta-Binomial history."),
    ]
    textbox(s, 0.55, 1.44, 4.7, 0.22, "FOUR-TIER INGESTION MODEL (RISK ADJ.)", size=8.4, color=GOLD_HI, bold=True, font=FONT_MONO)
    for i, (code, name, adj, col, note) in enumerate(tiers):
        ty = 1.72 + i * 0.88
        rect(s, 0.55, ty, 4.75, 0.78, fill=PANEL, border=LINE_HI)
        accent_bar(s, 0.55, ty, 0.08, 0.78, col)
        textbox(s, 0.74, ty + 0.09, 0.85, 0.22, code, size=8.8, color=col, bold=True, font=FONT_MONO)
        textbox(s, 1.62, ty + 0.07, 2.35, 0.24, name, size=10.6, color=WHITE, bold=True)
        textbox(s, 4.02, ty + 0.09, 1.12, 0.22, adj, size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO, align=PP_ALIGN.RIGHT)
        textbox(s, 0.74, ty + 0.38, 4.42, 0.32, note, size=8.8, color=MUTED)

    # Three derived freshness states strip (Verified / Unverified / Unavailable)
    textbox(s, 0.55, 5.36, 4.75, 0.22, "DERIVED READINESS STATES (NO STALE ASSUMPTIONS)", size=8.3, color=GOLD_HI, bold=True, font=FONT_MONO)
    fstates = [
        ("● VERIFIED", GREEN, "age ≤ TTL and\nreported available"),
        ("▲ UNVERIFIED", AMBER, "STALE (>TTL) or\nUNKNOWN (no report)"),
        ("■ UNAVAILABLE", RED, "Fresh outage, divert\nor 0 uncommitted"),
    ]
    for i, (lbl, col, desc) in enumerate(fstates):
        fx = 0.55 + i * 1.62
        rect(s, fx, 5.64, 1.51, 1.12, fill=ELEV, border=col, border_pt=0.9)
        textbox(s, fx + 0.06, 5.76, 1.39, 0.28, lbl, size=8.0, color=col, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        textbox(s, fx + 0.06, 6.10, 1.39, 0.54, desc, size=8.2, color=SOFT, align=PP_ALIGN.CENTER, line_spacing=1.18)

    # Right: Real vs Simulated Table
    textbox(s, 5.58, 1.44, 7.20, 0.22, "REAL VS. SIMULATED DATA TRANSPARENCY TABLE", size=8.4, color=GOLD_HI, bold=True, font=FONT_MONO)
    tbl_sh = s.shapes.add_table(7, 3, Inches(5.58), Inches(1.72), Inches(7.20), Inches(5.04))
    rt = tbl_sh.table
    _clear_table_style(rt)
    for idx, w in enumerate([2.25, 2.00, 2.95]):
        rt.columns[idx].width = Inches(w)
    for c, h in enumerate(["Data Element", "Status in Prototype", "Source & Disclosure"]):
        style_table_cell(rt.cell(0, c), h, ELEV, GOLD_HI, size=9.2, bold=True, font=FONT_MONO, is_header=True)

    rv_rows = [
        ("Map basemap tiles", "Public (when online)", "OSM (© OpenStreetMap); offline SVG fallback"),
        ("Hospital pins H1–H4", "SIMULATED / FICTIONAL", "Offset corridor coords; zero real facility claims"),
        ("ICU / CT / team / blood", "SIMULATED", "Synthetic JSON/SQLite fixtures; zero live HMS"),
        ("Incidents & vitals", "SIMULATED", "Pseudonymous IDs & age bands; zero PII"),
        ("Traffic & flood zones", "SIMULATED", "Fixed multipliers & small closed GeoJSON rings"),
        ("1,000-case eval metrics", "SIMULATED RESULTS", "Hidden ground-truth sim; seeds 200–249"),
    ]
    for r, row in enumerate(rv_rows, start=1):
        bg = PANEL if r % 2 == 1 else PANEL_ALT
        for c, val in enumerate(row):
            fg = AMBER if (c == 1 and "SIMULATED" in val) else (GREEN if c == 1 else WHITE)
            style_table_cell(rt.cell(r, c), val, bg, fg, size=9.3, bold=(c == 1), font=FONT_MONO if c == 1 else FONT_UI)

    # ------------------------------------------------------------------
    # SLIDE 7 — Mumbai Traffic & Monsoon Routing
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 7, "07  •  Mumbai Traffic & Monsoon Routing",
        "OSM, GraphHopper Architecture, Flood Polygons & Cached Fallback",
        "DISCLOSURE: Prototype uses cached/simulated route scenarios and ETA intervals — NOT live Mumbai traffic or flood sensor feeds",
        "Technical Depth & Resilience",
    )

    fit_image(s, SHOTS / "simulation_1366x768.png", 0.55, 1.44, 6.00, 3.60)
    textbox(s, 0.55, 5.10, 6.00, 0.22, "Live Leaflet OSM + Kurla Flood Detour (1366×768)", size=8.3, color=GOLD_HI, font=FONT_MONO, align=PP_ALIGN.CENTER)

    fit_image(s, SHOTS / "dispatcher_svg_fallback_1440x900.png", 6.78, 1.44, 6.00, 3.60)
    textbox(s, 6.78, 5.10, 6.00, 0.22, "Local GeoJSON / SVG Fallback (1440×900, zero tiles needed)", size=8.3, color=GREEN, font=FONT_MONO, align=PP_ALIGN.CENTER)

    rspec = [
        ("DemoRouteProvider (Default)", BLUE, "Deterministic cached routes & explicit ETA intervals: Normal (1.0×, −1/+2m), Peak (1.2×, −1.5/+4m), Heavy (1.45×, −2/+7m)."),
        ("GraphHopper Adapter (Optional)", GOLD, "Env-configured HTTP adapter supporting custom-model flood avoidance. Mocked-tested with auto cached fallback (live server deferred)."),
        ("Flood Polygons & Alternatives", RED, "Small closed GeoJSON [lon, lat] rings: Kurla (H2 +4m detour) & Hindmata (H4 +5m), each adding +2m upper ETA uncertainty."),
    ]
    for i, (h, col, body) in enumerate(rspec):
        rx = 0.55 + i * 4.18
        rect(s, rx, 5.46, 3.88, 1.38, fill=PANEL, border=LINE)
        accent_bar(s, rx, 5.46, 3.88, 0.045, col)
        textbox(s, rx + 0.16, 5.60, 3.56, 0.24, h, size=10.1, color=WHITE, bold=True)
        textbox(s, rx + 0.16, 5.88, 3.56, 0.86, body, size=9.1, color=SOFT, line_spacing=1.2)

    # ------------------------------------------------------------------
    # SLIDE 8 — Pre-Alert & Shadow Plan B (+ NEW TIMED_OUT Screenshot!)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 8, "08  •  Pre-Alert & Shadow Plan B",
        "Structured Handover, Terminal States & Backup Promotion",
        "ACCEPTED acknowledges intent only — never reserves a bed. Confirmation pings stay separate from patient handovers.",
        "Innovation & Feasibility",
    )

    states = [
        ("SENT", BLUE, "Handover sent"),
        ("RECEIVED", RGBColor(56, 189, 248), "Prep unchanged"),
        ("ACCEPTED", GREEN, "Intent ≠ bed lock"),
        ("PREPARING", GOLD_HI, "Prep decays live"),
        ("READY", GREEN, "0m base (+Q)"),
    ]
    for i, (st, col, cap) in enumerate(states):
        bx = 0.55 + i * 1.94
        rect(s, bx, 1.44, 1.72, 0.74, fill=PANEL, border=col, border_pt=1.2)
        textbox(s, bx + 0.06, 1.52, 1.60, 0.25, st, size=9.8, color=col, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        textbox(s, bx + 0.06, 1.81, 1.60, 0.26, cap, size=7.8, color=MUTED, align=PP_ALIGN.CENTER)
        if i < 4:
            textbox(s, bx + 1.72, 1.66, 0.22, 0.28, "→", size=13, color=GOLD_HI, bold=True, align=PP_ALIGN.CENTER)

    rect(s, 10.30, 1.44, 2.48, 0.74, fill=RGBColor(26, 16, 19), border=RED, border_pt=1.0)
    textbox(s, 10.38, 1.52, 2.32, 0.24, "DECLINED / TIMED_OUT", size=8.4, color=RED, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
    textbox(s, 10.38, 1.78, 2.32, 0.34, "Terminal (HTTP 409) • Retry =\nnew PREALERT_SENT event", size=7.6, color=WHITE, align=PP_ALIGN.CENTER)

    rect(s, 0.55, 2.40, 4.30, 4.42, fill=PANEL, border=LINE)
    accent_bar(s, 0.55, 2.40, 4.30, 0.05, GOLD)
    textbox(s, 0.75, 2.58, 3.9, 0.22, "SAFETY & COORDINATION RULES", size=8.5, color=GOLD_HI, bold=True, font=FONT_MONO)
    bullets(s, 0.75, 2.90, 3.9, 3.75, [
        ("Structured handover:", "Pseudonymous ID, age band, LKW, vitals & prep tags transfer unchanged to Plan B."),
        ("Non-reservation rule:", "ACCEPTED does NOT lock a bed or reduce prep until PREPARING begins."),
        ("Terminal timeout/decline:", "Both lock progression (409); retrying requires a distinct resent pre-alert."),
        ("Post-READY lock:", "READY → DECLINED returns 409; outages use a separate diversion event."),
        ("Confirmation separation:", "Stale-resource pings live in Confirmations — never fabricate a handover."),
        ("Inbound demand ledger:", "Nets post-snapshot ICU/blood demand; adds serial CT/OT queue wait."),
    ], size=9.6, space_after=8.5)

    fit_image(s, SHOTS / "hospital_h1_timed_out_1366x768.png", 5.06, 2.40, 7.72, 4.10)
    textbox(
        s, 5.06, 6.56, 7.72, 0.24,
        "Hospital H1 (1366×768): Terminal TIMED_OUT locks all 6 controls; separate CT Scanner confirmation ping stays in inbox",
        size=8.1, color=MUTED, font=FONT_MONO, align=PP_ALIGN.CENTER,
    )

    # ------------------------------------------------------------------
    # SLIDE 9 — System Architecture
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 9, "09  •  System Architecture",
        "Layered Architecture Preserving the Tested Matching Engine",
        "Zero algorithm duplication across Python/TypeScript; readyreach_v4/ untouched (byte-identical) across Phases 1–6",
        "Technical Depth & Engineering Quality",
    )

    # Top horizontal flow: React -> FastAPI -> Services -> SQLite/Config -> Route/Sim
    arch_cols = [
        ("REACT FRONTEND", BLUE, [
            "React 19 + TS + Vite",
            "Tailwind v4 flat ops UI",
            "Dispatcher, Hospital, Sim",
            "Leaflet OSM + SVG map",
            "Recharts eval viewer",
            "localStorage + UUID Q",
        ]),
        ("FASTAPI BACKEND", GOLD, [
            "REST routers + Pydantic",
            "Startup config_validator",
            "WS /ws/events manager",
            "3s HTTP poll fallback",
            "Idempotent event log",
            "Safe vendor chunks",
        ]),
        ("DOMAIN SERVICES", GREEN, [
            "matching_service",
            "readiness_service",
            "routing_service",
            "prealert_service",
            "simulation_service",
            "sim_runner_service",
        ]),
        ("STATE & ENGINE", BLUE, [
            "SQLite repo (:memory:)",
            "readyreach_v4 (untouched)",
            "YAML pathways/resources",
            "Noisy-OR TTL heuristic",
            "In-memory InboundLedger",
            "Demo fixtures (H1–H4)",
        ]),
        ("ROUTES & SIMULATOR", AMBER, [
            "DemoRouteProvider",
            "GraphHopper adapter*",
            "Closed GeoJSON floods",
            "Isolated TruthState",
            "ObservationProcess",
            "1,000-case eval runner",
        ]),
    ]
    for i, (head, col, items) in enumerate(arch_cols):
        ax = 0.55 + i * 2.49
        rect(s, ax, 1.48, 2.27, 2.98, fill=PANEL, border=LINE_HI)
        accent_bar(s, ax, 1.48, 2.27, 0.055, col)
        textbox(s, ax + 0.10, 1.63, 2.07, 0.24, head, size=8.0, color=col, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        bullets(s, ax + 0.11, 1.97, 2.05, 2.38, items, size=8.9, space_after=6.5, bullet_color=col)
        if i < 4:
            textbox(s, ax + 2.27, 2.80, 0.22, 0.28, "↔" if i == 0 else "→", size=12.5, color=GOLD_HI, bold=True, align=PP_ALIGN.CENTER)

    # WebSocket + Async note bar
    rect(s, 0.55, 4.62, 12.23, 0.42, fill=ELEV, border=BLUE, border_pt=0.8)
    textbox(
        s, 0.72, 4.72, 11.9, 0.24,
        "REAL-TIME BUS: WebSocket /ws/events broadcasts live updates (3s HTTP poll fallback).  *Live GraphHopper / HMS NOT deployed.",
        size=8.4, color=WHITE, font=FONT_MONO,
    )

    # Updated Verified Test & Build Scorecard
    textbox(s, 0.55, 5.20, 12.23, 0.22, "VERIFIED AUTOMATED TEST & QUALITY GATES (ALL PASSING)", size=8.4, color=GOLD_HI, bold=True, font=FONT_MONO)
    scores = [
        ("19 / 19", "readyreach_v4\nOriginal Engine"),
        ("43 / 43", "Backend pytest\nAPI / Lock / Route"),
        ("10 / 10", "Simulator pytest\nTruth Isolation"),
        ("9 / 9", "Frontend Vitest\n5 Test Files"),
        ("0 ERRORS", "Ruff • TS • ESLint\nVite Chunk Build"),
        ("0 OVERFLOW", "Browser Verified\n1366 & 1440px"),
    ]
    for i, (num, label) in enumerate(scores):
        sx = 0.55 + i * 2.07
        rect(s, sx, 5.48, 1.88, 1.04, fill=ELEV, border=LINE_HI)
        accent_bar(s, sx, 5.48, 1.88, 0.04, GREEN)
        textbox(s, sx + 0.08, 5.62, 1.72, 0.34, num, size=15.0, color=GREEN, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        textbox(s, sx + 0.08, 6.00, 1.72, 0.42, label, size=8.1, color=MUTED, align=PP_ALIGN.CENTER, line_spacing=1.14)

    textbox(
        s, 0.55, 6.62, 12.23, 0.26,
        "Chunk split eliminated >500 kB Vite warning (index 362 kB, charts 491 kB, leaflet 150 kB, icons 31 kB).  npm audit --omit=dev: 0 prod vulnerabilities.",
        size=8.0, color=MUTED, font=FONT_MONO,
    )

    # ------------------------------------------------------------------
    # SLIDE 10 — Privacy, Safety & Feasibility (+ DPDP Act 2023)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 10, "10  •  Privacy, Safety & Feasibility",
        "Safety-First Design & DPDP Act 2023 Considerations",
        "No claims of legal compliance or clinical validation — transparent boundaries and a realistic production hardening path",
        "Clinical Feasibility & Safety",
    )

    quads = [
        ("Privacy & DPDP Act 2023 Considerations", BLUE, [
            "Pseudonymous case IDs (RR-001) & age bands — zero names, phone numbers, or Aadhaar.",
            "Data minimisation: handover carries only acute prep essentials.",
            "Design choices consider DPDP Act 2023 principles — NOT a claim of formal legal compliance; legal/ethics review required before pilot.",
            "Role-based access design (simulated UI switcher in MVP; OIDC RBAC for production).",
        ]),
        ("Clinical & Dispatch Safety", RED, [
            "Human decision-making always in command; manual override requires logged reason.",
            "No clinical diagnosis, no autonomous dispatch, no waiting on-scene for portal ACK.",
            "ACCEPTED ≠ bed lock; READY → DECLINED and terminal timeouts return HTTP 409.",
            "Stale-essential guardrail raises manual-review warnings instead of silent guesses.",
        ]),
        ("Audit Trail & Offline Resilience", GREEN, [
            "Every override, pre-alert, confirmation, flood & diversion writes an audit event.",
            "localStorage caches hospitals, recommendations, routes & sim state.",
            "Offline actions queue with UUIDs; STALE_OFFLINE_CONFLICT prevents silent overwrites.",
            "Explicit amber stale-cache banner + local SVG map when disconnected.",
        ]),
        ("Pilot Feasibility & Honest Gaps", AMBER, [
            "Demo uses SQLite + in-memory InboundLedger (single-process prototype).",
            "Production requires PostgreSQL/PostGIS atomic transactions & durable logs.",
            "No live 108/BMC, HMS, WhatsApp, SMS, or GraphHopper servers deployed yet.",
            "Requires physician pathway review & calibrated risk model prior to shadow trial.",
        ]),
    ]
    for idx, (head, col, items) in enumerate(quads):
        col_i, row_i = idx % 2, idx // 2
        qx = 0.55 + col_i * 6.26
        qy = 1.46 + row_i * 2.66
        rect(s, qx, qy, 5.97, 2.46, fill=PANEL, border=LINE_HI)
        accent_bar(s, qx, qy, 5.97, 0.055, col)
        textbox(s, qx + 0.22, qy + 0.18, 5.53, 0.28, head, size=12.0, color=WHITE, bold=True)
        bullets(s, qx + 0.22, qy + 0.56, 5.53, 1.76, items, size=9.8, space_after=8, bullet_color=col)

    # ------------------------------------------------------------------
    # SLIDE 11 — Actual 1,000-Case Simulation Results (All 8 Disclosures!)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 11, "11  •  1,000-Case Held-Out Evaluation",
        "SIMULATED RESULTS — Baselines vs. ReadyReach & Ablations",
        "Train seeds 100–119 (weights frozen) • Held-out eval seeds 200–249 (20 cases/seed = 1,000) • 2,000 bootstrap resamples",
        "Impact & Validation Evidence",
        badge_text="SIMULATED RESULTS • n=1,000",
    )

    # Top row: 3 actual Phase 5 matplotlib PNGs
    fit_image(s, RES / "strategy_t2t_comparison.png", 0.55, 1.40, 4.02, 2.18)
    fit_image(s, RES / "redirections_comparison.png", 4.68, 1.40, 4.02, 2.18)
    fit_image(s, RES / "ablation_results.png", 8.81, 1.40, 3.97, 2.18)

    # Bottom left: Strategy summary + paired differences (compact, exact values)
    textbox(s, 0.55, 3.70, 7.62, 0.20, "HELD-OUT METRICS & PAIRED 50-SEED DIFFERENCES (ReadyReach − Baseline, 95% CI)", size=7.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    st_sh = s.shapes.add_table(5, 6, Inches(0.55), Inches(3.93), Inches(7.62), Inches(1.66))
    st = st_sh.table
    _clear_table_style(st)
    for idx, w in enumerate([1.62, 1.62, 0.86, 0.86, 1.44, 1.22]):
        st.columns[idx].width = Inches(w)
    for c, h in enumerate(["Strategy", "Mean T2T (95% CI)", "Median", "P90", "Redir/100 (CI)", "Fresh / No-Elig"]):
        style_table_cell(st.cell(0, c), h, ELEV, GOLD_HI, size=7.6, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT, is_header=True)

    srows = [
        ("Nearest A", "36.50 [35.79, 37.17]", "39.09", "48.68", "74.3 [71.7, 76.7]", "20.9% / 0.0%"),
        ("Static B", "36.94 [36.09, 37.73]", "38.83", "52.15", "68.8 [66.1, 71.3]", "28.4% / 0.0%"),
        ("Dashboard C", "39.24 [38.33, 40.16]", "37.12", "60.41", "41.7 [39.3, 44.3]", "30.0% / 9.5%"),
        ("ReadyReach", "35.85 [34.87, 36.77]", "35.55", "59.66", "46.7 [44.1, 49.3]", "36.4% / 5.4%"),
    ]
    for r, row in enumerate(srows, start=1):
        bg = RGBColor(16, 25, 36) if r == 4 else (PANEL if r % 2 == 1 else PANEL_ALT)
        for c, val in enumerate(row):
            fg = GREEN if ((r == 4 and c in (1, 2, 5)) or (r == 1 and c == 3) or (r == 3 and c == 4)) else (GOLD_HI if r == 4 and c == 0 else WHITE)
            style_table_cell(st.cell(r, c), val, bg, fg, size=7.6, bold=(r == 4 or c == 0), font=FONT_MONO if c > 0 else FONT_UI, align=PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT)

    # Bottom left regime + paired delta line
    rect(s, 0.55, 5.71, 7.62, 1.18, fill=ELEV, border=LINE_HI)
    textbox(
        s, 0.68, 5.80, 7.36, 0.98,
        "PAIRED SEED DELTAS (RR − Base):   vs A Mean −0.65m [−1.40, +0.15] (28/50) | Redir −27.6 (50/50)\n"
        "  vs B Mean −1.09m [−1.92, −0.19] (35/50) | vs C Mean −3.38m [−3.99, −2.84] (49/50)\n"
        "REGIMES (Mean T2T, n=250):  Normal RR 25.90 (best) | Peak RR 35.69 (best)\n"
        "  Monsoon A 40.98 vs RR 41.19 | High Demand A 38.39 vs B 39.05 vs RR 40.61 (all min, SIMULATED)\n"
        "ABLATIONS (Δ vs 35.85m):  no_prep_ack +3.63m | no_monsoon +0.74m | no_freshness no_elig 9.5%",
        size=7.3, color=SOFT, font=FONT_MONO, line_spacing=1.28,
    )

    # Bottom right: ALL 8 Statistical Honesty Disclosures
    rect(s, 8.38, 3.70, 4.40, 3.19, fill=RGBColor(24, 15, 18), border=RED, border_pt=1.0)
    accent_bar(s, 8.38, 3.70, 4.40, 0.05, RED)
    textbox(s, 8.54, 3.82, 4.08, 0.22, "STATISTICAL HONESTY (8 DISCLOSURES)", size=8.0, color=RED, bold=True, font=FONT_MONO)
    bullets(s, 8.54, 4.06, 4.08, 2.74, [
        "1. Lowest overall mean (35.85m) & median (35.55m).",
        "2. Mean T2T 95% CIs overlap Baselines A & B.",
        "3. Baseline A has better P90 (48.68m vs 59.66m).",
        "4. Baseline A narrowly beats RR in monsoon (−0.21m).",
        "5. Baselines A & B beat RR during high demand.",
        "6. Base C has fewer raw redir (41.7) but 9.5% no-elig.",
        "7. RR leads pathway-fresh dispatch (36.4%, highest).",
        "8. Synthetic simulator only — not real Mumbai outcomes.",
    ], size=7.8, space_after=4.4, bullet_color=AMBER, body_color=WHITE)

    # ------------------------------------------------------------------
    # SLIDE 12 — Impact, SDGs (3, 9, 11, 17), Criteria Map & Conclusion
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 12, "12  •  Impact, Scalability & Conclusion",
        "UN SDG Alignment (3, 9, 11, 17), Roadmap & Closing",
        "An honest, reproducible hackathon prototype ready for clinical validation, city data partnerships & official template transfer",
        "All Six Criteria Summary",
    )

    # Top-left: SDG 3, 9, 11, AND 17
    rect(s, 0.55, 1.44, 6.00, 2.38, fill=PANEL, border=LINE_HI)
    accent_bar(s, 0.55, 1.44, 6.00, 0.05, GREEN)
    textbox(s, 0.76, 1.59, 5.58, 0.22, "UN SDG ALIGNMENT", size=8.6, color=GREEN, bold=True, font=FONT_MONO)
    bullets(s, 0.76, 1.88, 5.58, 1.82, [
        ("SDG 3 — Good Health & Well-Being:", "Targets faster treatment initiation & fewer failed emergency handovers (Target 3.8)."),
        ("SDG 9 — Industry, Innovation & Infra.:", "Open YAML pathways, RouteProvider abstraction & offline-resilient architecture."),
        ("SDG 11 — Sustainable Cities:", "Monsoon-resilient corridors via segment-level flood detour modeling."),
        ("SDG 17 — Partnerships for the Goals:", "Requires collaboration across EMS/108, hospitals, civic bodies & clinicians."),
    ], size=9.4, space_after=6.5, bullet_color=GREEN)

    # Top-right: Scalability roadmap
    rect(s, 6.76, 1.44, 6.02, 2.38, fill=PANEL, border=LINE_HI)
    accent_bar(s, 6.76, 1.44, 6.02, 0.05, GOLD)
    textbox(s, 6.96, 1.59, 5.62, 0.22, "SCALABILITY & PILOT ROADMAP", size=8.6, color=GOLD_HI, bold=True, font=FONT_MONO)
    phases = [
        ("NOW  •  MVP", "Hackathon Sim", "Untouched engine, 3 consoles, 1,000-case isolated simulator & 81 automated tests."),
        ("NEXT  •  PILOT", "Shadow Trial", "Physician pathway sign-off, MMR GraphHopper extract, Postgres atomic ledger & calibrated R_h."),
        ("SCALE  •  CITY", "Multi-Corridor", "Authorised HMS/108 feeds, OIDC RBAC, live traffic APIs & DPDP Act 2023 legal review."),
    ]
    for i, (tag, head, desc) in enumerate(phases):
        py = 1.96 + i * 0.59
        textbox(s, 6.96, py, 1.38, 0.24, tag, size=8.1, color=GOLD_HI, bold=True, font=FONT_MONO)
        textbox(s, 8.38, py, 1.32, 0.24, head, size=9.4, color=WHITE, bold=True)
        textbox(s, 9.74, py, 2.86, 0.46, desc, size=8.4, color=SOFT, line_spacing=1.15)

    # Middle: Judging criteria mapping table
    textbox(s, 0.55, 3.96, 12.23, 0.22, "SIX JUDGING CRITERIA → SLIDE & EVIDENCE MAP", size=8.5, color=GOLD_HI, bold=True, font=FONT_MONO)
    jc_sh = s.shapes.add_table(7, 3, Inches(0.55), Inches(4.22), Inches(12.23), Inches(1.94))
    jc = jc_sh.table
    _clear_table_style(jc)
    for idx, w in enumerate([3.05, 1.75, 7.43]):
        jc.columns[idx].width = Inches(w)
    for c, h in enumerate(["Judging Criterion", "Slides", "Verified Prototype Evidence"]):
        style_table_cell(jc.cell(0, c), h, ELEV, GOLD_HI, size=8.9, bold=True, font=FONT_MONO, is_header=True)
    criteria = [
        ("1. Problem & Relevance", "Slides 1, 2, 3", "Mumbai congestion/floods, running stroke scenario, 4-stakeholder before/after."),
        ("2. Innovation & Novelty", "Slides 4, 8", "E[T2T]/RA-T2T worked H1/H2 example, stale guardrail, Shadow Plan B, terminal locks."),
        ("3. Technical Depth", "Slides 5, 7, 9", "Untouched readyreach_v4 (19 tests), YAML validator, RouteProvider, WS + UUID offline sync."),
        ("4. Clinical Feasibility & Safety", "Slides 5, 6, 10", "4-tier model, Real-vs-Simulated table, DPDP Act 2023 considerations, manual override."),
        ("5. Impact & Validation Evidence", "Slides 11, 12", "Isolated 1,000-case eval, paired 50-seed CIs, 5 ablations, 8 honesty disclosures."),
        ("6. Presentation & UX Clarity", "Slides 3, 7, 8, 12", "Flat ops UI verified at 1366 & 1440px, SVG fallback, 60–90s demo script."),
    ]
    for r, row in enumerate(criteria, start=1):
        bg = PANEL if r % 2 == 1 else PANEL_ALT
        for c, val in enumerate(row):
            style_table_cell(jc.cell(r, c), val, bg, GOLD_HI if c == 1 else WHITE, size=8.6, bold=(c == 0), font=FONT_MONO if c == 1 else FONT_UI)

    # Prominent closing banner with exact required line
    rect(s, 0.55, 6.30, 12.23, 0.62, fill=RGBColor(24, 21, 14), border=GOLD, border_pt=1.2)
    accent_bar(s, 0.55, 6.30, 0.10, 0.62, GOLD)
    textbox(s, 0.80, 6.40, 4.95, 0.42, "“Build for the moment that matters.”", size=17.5, color=GOLD_HI, bold=True, italic=True, valign=MSO_ANCHOR.MIDDLE)
    textbox(
        s, 5.85, 6.39, 6.72, 0.44,
        "The right hospital. The right route. Before the ambulance arrives.\n"
        "Editable draft — transfer to official Singularity 2.0 master template if supplied.",
        size=8.6, color=SOFT, align=PP_ALIGN.RIGHT, line_spacing=1.2, valign=MSO_ANCHOR.MIDDLE,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


if __name__ == "__main__":
    p = build_deck()
    print(f"Wrote {p} ({len(Presentation(str(p)).slides)} slides, {p.stat().st_size:,} bytes)")
