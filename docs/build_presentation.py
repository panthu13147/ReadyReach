"""Generate the final ReadyReach Mumbai 12-slide editable presentation (.pptx).

Built strictly from verified code, docs/screenshots/, and actual Phase 5 held-out
simulation outputs in docs/results/ (n = 1,000, eval seeds 200-249).
No statistics are invented and weaknesses are disclosed explicitly.

NOTE: No official Singularity 2.0 PowerPoint master template was provided in
the repository. This deck is a completed editable draft ready for transfer into
the official template master if required before submission.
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
OUT_PATH = ROOT / "ReadyReach_Mumbai_Presentation.pptx"

# ReadyReach precision midnight-navy + muted gold palette
BG = RGBColor(7, 11, 18)          # #070B12
PANEL = RGBColor(11, 17, 27)      # #0B111B
ELEV = RGBColor(16, 23, 36)       # #101724
LINE = RGBColor(30, 42, 61)       # #1E2A3D
LINE_HI = RGBColor(44, 60, 86)    # #2C3C56
GOLD = RGBColor(207, 160, 72)     # #CFA048
GOLD_HI = RGBColor(232, 195, 115) # #E8C373
WHITE = RGBColor(236, 241, 248)   # #ECF1F8
MUTED = RGBColor(138, 155, 180)   # #8A9BB4
GREEN = RGBColor(52, 184, 135)    # #34B887
AMBER = RGBColor(217, 155, 56)    # #D99B38
RED = RGBColor(223, 94, 103)      # #DF5E67
BLUE = RGBColor(86, 156, 214)     # #569CD6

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
    size=12,
    color=WHITE,
    bold=False,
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
    p.font.color.rgb = color
    return tb


def bullets(
    slide,
    left,
    top,
    w,
    h,
    items: list[tuple[str, str] | str],
    size=11.5,
    space_after=6,
    bullet_color=GOLD_HI,
    body_color=WHITE,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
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
            r1.font.color.rgb = WHITE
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
    # Top hairline accent
    accent_bar(slide, 0, 0, SLIDE_W, 0.055, GOLD)
    # Header zone
    textbox(slide, 0.55, 0.22, 8.5, 0.22, kicker.upper(), size=8.5, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(slide, 0.55, 0.42, 9.7, 0.44, title, size=22.5, color=WHITE, bold=True)
    textbox(slide, 0.55, 0.88, 11.9, 0.28, subtitle, size=10.5, color=MUTED)
    # Simulated badge (top right)
    badge = rect(slide, 10.55, 0.28, 2.23, 0.30, fill=RGBColor(24, 21, 14), border=GOLD, border_pt=0.9)
    btf = badge.text_frame
    btf.word_wrap = False
    btf.vertical_anchor = MSO_ANCHOR.MIDDLE
    bp = btf.paragraphs[0]
    bp.text = badge_text
    bp.alignment = PP_ALIGN.CENTER
    bp.font.name = FONT_MONO
    bp.font.size = Pt(7.8)
    bp.font.bold = True
    bp.font.color.rgb = GOLD_HI
    # Hairline rule under header
    accent_bar(slide, 0.55, 1.21, 12.23, 0.015, LINE)
    # Footer zone
    accent_bar(slide, 0.55, 7.06, 12.23, 0.012, LINE)
    textbox(
        slide, 0.55, 7.12, 8.8, 0.26,
        f"ReadyReach Mumbai  •  Singularity 2.0 Hackathon  •  Judging Criterion: {criterion}",
        size=8.0, color=MUTED, font=FONT_MONO,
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
    size=9.2,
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
    # SLIDE 1 — Title, Problem & Mumbai Context
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    accent_bar(s, 0, 0, SLIDE_W, 0.08, GOLD)

    # Top title block
    rect(s, 0.55, 0.50, 12.23, 2.55, fill=PANEL, border=LINE_HI, border_pt=0.9)
    accent_bar(s, 0.55, 0.50, 0.09, 2.55, GOLD)
    badge = rect(s, 9.72, 0.72, 2.75, 0.30, fill=RGBColor(24, 21, 14), border=GOLD, border_pt=0.9)
    bp = badge.text_frame.paragraphs[0]
    bp.text = "SIMULATED PROTOTYPE • DRAFT DECK"
    bp.alignment = PP_ALIGN.CENTER
    bp.font.name = FONT_MONO
    bp.font.size = Pt(7.8)
    bp.font.bold = True
    bp.font.color.rgb = GOLD_HI

    textbox(s, 0.85, 0.74, 8.6, 0.25, "SINGULARITY 2.0 HACKATHON  •  EMERGENCY COORDINATION", size=9.2, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(s, 0.85, 1.06, 9.5, 0.75, "ReadyReach Mumbai", size=40, color=WHITE, bold=True)
    textbox(
        s, 0.85, 1.88, 10.9, 0.65,
        "Readiness-aware ambulance-to-hospital coordination & Shadow Plan B — choosing the hospital "
        "most ready to treat the patient in the least expected time, not simply the closest one.",
        size=15, color=RGBColor(203, 213, 225), line_spacing=1.25,
    )
    textbox(
        s, 0.85, 2.60, 11.4, 0.32,
        "Advisory decision-support prototype only. Not a live 108/BMC dispatch platform, medical device, or bed-reservation guarantee.",
        size=9.5, color=MUTED, font=FONT_MONO,
    )

    # Bottom: Why Nearest Hospital Fails in Mumbai (3 pillars)
    textbox(s, 0.55, 3.36, 12.23, 0.26, "01  •  PROBLEM & MUMBAI CONTEXT — WHY DISTANCE ALONE FAILS", size=9.5, color=GOLD_HI, bold=True, font=FONT_MONO)

    cards = [
        ("Static Directories Blind to Live Readiness", RED,
         "Facility registries list what a hospital owns on paper — never whether the CT scanner is operational, stroke/cath team is on duty, or ICU beds are uncommitted right now."),
        ("Costly Secondary Redirections", AMBER,
         "Sending an ambulance to an unready nearest site wastes arrival, turnaround, and inter-hospital transfer minutes — especially dangerous for STROKE, STEMI, and cardiac arrest."),
        ("Monsoon Floods & Capacity Herding", BLUE,
         "Localized waterlogging (e.g., Kurla / Hindmata corridors) and peak traffic shift ETAs nonlinearly, while uncoordinated simultaneous ambulances herd onto the same scarce ICU bed or CT queue."),
    ]
    for i, (head, col, body) in enumerate(cards):
        cx = 0.55 + i * 4.18
        rect(s, cx, 3.74, 3.88, 2.25, fill=PANEL, border=LINE)
        accent_bar(s, cx, 3.74, 3.88, 0.055, col)
        textbox(s, cx + 0.22, 3.98, 3.44, 0.52, head, size=14, color=WHITE, bold=True)
        textbox(s, cx + 0.22, 4.58, 3.44, 1.25, body, size=11, color=RGBColor(200, 210, 224), line_spacing=1.28)

    # Template disclosure bar
    rect(s, 0.55, 6.26, 12.23, 0.52, fill=ELEV, border=LINE_HI)
    textbox(
        s, 0.72, 6.37, 11.9, 0.32,
        "TEMPLATE NOTE: No official Singularity 2.0 PPTX master template was provided in the workspace. "
        "This 12-slide editable draft is ready for direct transfer into the official master before final submission.",
        size=9.0, color=GOLD_HI, font=FONT_MONO,
    )
    accent_bar(s, 0.55, 7.06, 12.23, 0.012, LINE)
    textbox(s, 0.55, 7.12, 9.2, 0.26, "ReadyReach Mumbai  •  Judging Criterion: Problem & Relevance", size=8.0, color=MUTED, font=FONT_MONO)
    textbox(s, 11.55, 7.12, 1.23, 0.26, "01 / 12", size=8.2, color=GOLD_HI, bold=True, font=FONT_MONO, align=PP_ALIGN.RIGHT)

    # ------------------------------------------------------------------
    # SLIDE 2 — Stakeholders & Pain Points
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 2, "02  •  Stakeholders & Pain Points",
        "Four Stakeholders, One Shared Coordination Gap",
        "Aligning dispatchers, crews, hospital desks, and patients without forcing heavy integrations or removing human authority",
        "Problem & Relevance",
    )

    rows, cols = 5, 4
    tbl_sh = s.shapes.add_table(rows, cols, Inches(0.55), Inches(1.52), Inches(12.23), Inches(4.55))
    tbl = tbl_sh.table
    _clear_table_style(tbl)
    widths = [2.25, 3.25, 3.55, 3.18]
    for idx, w in enumerate(widths):
        tbl.columns[idx].width = Inches(w)

    headers = ["Stakeholder", "Current Operational Pain", "How ReadyReach Helps (Advisory)", "Key Safety Boundary"]
    for c, h in enumerate(headers):
        style_table_cell(tbl.cell(0, c), h, ELEV, GOLD_HI, size=10.5, bold=True, font=FONT_MONO, is_header=True)

    stakeholders = [
        ("Dispatch Coordinator",
         "Relies on static directories, ad-hoc phone calls, and distance-only routing while juggling simultaneous emergencies.",
         "Single screen showing Corridor Map, Plan A/B/C with ETA ranges, resource freshness, exclusion reasons & logged manual override.",
         "Never auto-dispatches; dispatcher retains final authority."),
        ("Ambulance / EMS Crew",
         "No advance visibility into scanner outages or diversion; often re-enters patient details if redirected at the door.",
         "Carries a pseudonymous handover card once; Shadow Plan B transfers the exact card automatically on hospital decline/diversion.",
         "Never delays ambulance movement waiting for portal ACK."),
        ("Hospital ED Desk",
         "Surprise critical arrivals, portal fatigue from bulky forms, and fear that clicking 'Accept' locks a scarce ICU bed.",
         "Low-tap scoped desk (H1–H4), prefilled dynamic resource ledger, one-tap confirmation pings, explicit diversion toggle.",
         "ACCEPTED acknowledges intent only — not a bed guarantee."),
        ("Patient & Health System",
         "Unnecessary inter-hospital transfers delay time-critical care (STROKE, STEMI, trauma) and worsen ER crowding.",
         "Steers arrivals toward freshly verified ready facilities, nets inbound consumable demand & tracks serial CT/OT queues.",
         "No clinical diagnosis; heuristic risk labelled honestly."),
    ]
    for r, row in enumerate(stakeholders, start=1):
        bg = PANEL if r % 2 == 1 else RGBColor(14, 21, 33)
        for c, val in enumerate(row):
            style_table_cell(tbl.cell(r, c), val, bg, WHITE if c != 3 else MUTED, size=10.0, bold=(c == 0))

    # Bottom takeaway strip
    rect(s, 0.55, 6.28, 12.23, 0.56, fill=ELEV, border=LINE_HI)
    accent_bar(s, 0.55, 6.28, 0.08, 0.56, GOLD)
    textbox(
        s, 0.78, 6.40, 11.75, 0.34,
        "DESIGN PRINCIPLE: Treat hospital coordination as an advisory, low-friction workflow layered on top of existing emergency protocols — "
        "safe to degrade gracefully when a feed goes stale or a network drops.",
        size=10.5, color=WHITE,
    )

    # ------------------------------------------------------------------
    # SLIDE 3 — ReadyReach Solution (with live 1440x900 flood screenshot)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 3, "03  •  ReadyReach Solution",
        "End-to-End Readiness-Aware Coordination & Shadow Plan B",
        "Live prototype screenshot (1440×900): Kurla flood detour + H1 CT down automatically promotes Plan A → H3, Plan B → H2, Plan C → H4",
        "Innovation & UX Clarity",
    )

    pillars = [
        ("1. Clinical Filtering", "6 YAML pathways + conditional intake flags eliminate incapable sites first."),
        ("2. Freshness & TTL Risk", "Smooth age-ramp risk penalizes stale reports; no response ≠ available."),
        ("3. RA-T2T Ranking", "Balances ETA, prep, serial queue, risk heuristic, and route-specific redirect cost."),
        ("4. Flood & Traffic Routing", "Small closed GeoJSON polygons detour flooded segments with bounded ETA intervals."),
        ("5. Pre-Alert & Shadow Plan B", "Structured handover card; decline or post-READY diversion promotes Plan B live."),
        ("6. Inbound Demand Ledger", "Nets post-snapshot ICU/blood commitments and adds CT/OT serial queue wait."),
    ]
    rect(s, 0.55, 1.48, 4.15, 5.28, fill=PANEL, border=LINE)
    accent_bar(s, 0.55, 1.48, 4.15, 0.05, GOLD)
    textbox(s, 0.75, 1.66, 3.75, 0.25, "SIX INTEGRATED CAPABILITIES", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    bullets(s, 0.75, 2.02, 3.75, 4.45, pillars, size=10.5, space_after=11)

    fit_image(s, SHOTS / "dispatcher_1440x900_flood.png", 4.92, 1.48, 7.86, 4.96)
    textbox(
        s, 4.92, 6.50, 7.86, 0.26,
        "Live Dispatcher Console (1440×900, SIMULATED): H1 excluded (ct_scanner=0), Kurla flood forces H2 detour (20–25m), H3 promoted Plan A.",
        size=8.6, color=MUTED, font=FONT_MONO, align=PP_ALIGN.CENTER,
    )

    # ------------------------------------------------------------------
    # SLIDE 4 — Expected Time-to-Treatment Concept (RA-T2T + Decision Flip)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 4, "04  •  RA-T2T Scoring Concept",
        "Risk-Adjusted Time-to-Treatment & Decision-Flip Behaviour",
        "Configurable heuristic ranking formula — explicitly NOT a calibrated probability until validated against real outcomes",
        "Innovation & Technical Depth",
    )

    # Formula card
    rect(s, 0.55, 1.48, 5.75, 2.05, fill=PANEL, border=LINE_HI)
    accent_bar(s, 0.55, 1.48, 5.75, 0.055, GOLD)
    textbox(s, 0.78, 1.66, 5.3, 0.24, "PROTOTYPE RANKING EQUATION", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(s, 0.78, 2.02, 5.3, 0.36, "RA-T2T_h = ETA_h + T_prep,h + R_h × C_redirect,h", size=11.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(s, 0.78, 2.48, 5.3, 0.32, "C_redirect,h = max(0, T_turn + ETA_{h→b} + T_prep,b − T_prep,h)", size=9.8, color=BLUE, font=FONT_MONO)
    textbox(
        s, 0.78, 2.90, 5.3, 0.52,
        "b = next eligible backup (no-backup fallback: 30m). Assumes backup accepts unless stressed "
        "in sensitivity sweeps (backup_rejection_rate).",
        size=9.2, color=MUTED,
    )

    # Component breakdown bar (native stacked bar visual)
    rect(s, 0.55, 3.72, 5.75, 1.38, fill=PANEL, border=LINE)
    textbox(s, 0.78, 3.85, 5.3, 0.24, "CANONICAL STROKE EXAMPLE — H2 (PLAN A = 29.2 min)", size=8.6, color=WHITE, bold=True, font=FONT_MONO)
    # 17 / 29.2 = 58.2%, 10 / 29.2 = 34.2%, 2.2 / 29.2 = 7.6%
    bar_w = 5.25
    rect(s, 0.78, 4.18, bar_w * 0.582, 0.34, fill=BLUE, border=None)
    rect(s, 0.78 + bar_w * 0.582, 4.18, bar_w * 0.342, 0.34, fill=GOLD, border=None)
    rect(s, 0.78 + bar_w * 0.924, 4.18, bar_w * 0.076, 0.34, fill=RED, border=None)
    textbox(s, 0.78, 4.58, 1.8, 0.35, "ETA: 17.0m", size=9.2, color=BLUE, bold=True, font=FONT_MONO)
    textbox(s, 2.65, 4.58, 1.8, 0.35, "Prep+Q: 10.0m", size=9.2, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(s, 4.32, 4.58, 1.85, 0.35, "R×Redir: +2.2m", size=9.2, color=RED, bold=True, font=FONT_MONO, align=PP_ALIGN.RIGHT)

    # Heuristic risk bullets + disclaimer
    rect(s, 0.55, 5.28, 5.75, 1.48, fill=ELEV, border=LINE_HI)
    accent_bar(s, 0.55, 5.28, 0.08, 1.48, AMBER)
    bullets(s, 0.74, 5.40, 5.42, 1.26, [
        ("Smooth noisy-OR risk R_h ∈ [0,1]:", "No brittle TTL cliffs; age ramps 0.02 → 0.45 across 8×TTL."),
        ("Tier & scarcity modifiers:", "TIER_1 +0.00, TIER_2 +0.02, TIER_3 +0.10, scarce ≤1 adds +0.10."),
        ("Honest disclosure:", "R_h is a heuristic, NOT a calibrated P(redirect)."),
    ], size=9.8, space_after=5)

    # Decision-flip heatmap PNG from simulator
    fit_image(s, RES / "decision_flip_heatmap.png", 6.55, 1.48, 6.23, 4.88)
    textbox(
        s, 6.55, 6.44, 6.23, 0.34,
        "Exact policy grid (n = 525) from untouched readyreach_v4.evaluate_match(): "
        "shows when stale H1 CT age & H2 extra ETA flip Plan A.",
        size=8.6, color=MUTED, font=FONT_MONO, align=PP_ALIGN.CENTER,
    )

    # ------------------------------------------------------------------
    # SLIDE 5 — Clinical Hospital Matching (3-Stage + 6 YAML Pathways)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 5, "05  •  Clinical Hospital Matching",
        "Three-Stage Config-Driven Matching Across Six Pathways",
        "All pathway rules live in validated YAML (readyreach_v4/configs/) — zero clinical logic hard-coded in React",
        "Technical Depth & Clinical Feasibility",
    )

    # 3-stage pipeline boxes
    stages = [
        ("STAGE 1  •  CLASSIFY", BLUE, "Select emergency pathway + conditional intake flags (default OFF unless explicitly selected)."),
        ("STAGE 2  •  FILTER", RED, "Hard-exclude missing static capability, active diversion, fresh unavailable resource, or zero uncommitted consumable."),
        ("STAGE 3  •  RANK & GUARDRAIL", GOLD, "Score via RA-T2T, apply stale-essential guardrail (STROKE tol. 12m), net ledger & output Plan A/B/C."),
    ]
    for i, (st, col, desc) in enumerate(stages):
        sx = 0.55 + i * 4.18
        rect(s, sx, 1.48, 3.88, 1.32, fill=PANEL, border=LINE_HI)
        accent_bar(s, sx, 1.48, 3.88, 0.055, col)
        textbox(s, sx + 0.18, 1.63, 3.52, 0.24, st, size=9.2, color=col, bold=True, font=FONT_MONO)
        textbox(s, sx + 0.18, 1.92, 3.52, 0.78, desc, size=10.0, color=WHITE, line_spacing=1.2)
        if i < 2:
            textbox(s, sx + 3.88, 1.95, 0.30, 0.36, "→", size=18, color=GOLD_HI, bold=True, align=PP_ALIGN.CENTER)

    # 6 Pathways YAML table
    tbl_sh = s.shapes.add_table(7, 5, Inches(0.55), Inches(3.04), Inches(12.23), Inches(3.15))
    t = tbl_sh.table
    _clear_table_style(t)
    for idx, w in enumerate([1.75, 3.10, 2.75, 1.35, 3.28]):
        t.columns[idx].width = Inches(w)
    for c, h in enumerate(["Pathway", "Required Static", "Required Live", "Prep / Tol.", "Conditional Flag Example"]):
        style_table_cell(t.cell(0, c), h, ELEV, GOLD_HI, size=9.3, bold=True, font=FONT_MONO, is_header=True)

    pathways = [
        ("STROKE", "Resus, CT 24×7, Acute stroke", "CT scanner (serial 20m), Stroke team", "10m / 12m", "neuro_intervention_selected → neuro lab/team"),
        ("STEMI", "Resus, Acute cardiac", "Cardiac team", "12m / 12m", "primary_pci_selected → PCI, cath lab, cardiol."),
        ("CARDIAC_ARREST", "Resus, Advanced resus", "Resuscitation team", "5m / 8m", "critical_care_required → ICU beds, ventilators"),
        ("TRAUMA", "Resus, Trauma, Emerg. surgery", "Trauma team", "12m / 10m", "blood_support / operative → OT, O-neg blood"),
        ("OBSTETRIC", "Resus, Emerg. obstetric", "Obstetric team", "10m / 10m", "operative_delivery → OT, blood bank/O-neg"),
        ("PAEDIATRIC", "Resus, Paed. ED & resus", "Paediatric team", "10m / 10m", "picu_required / vent → PICU beds, ventilators"),
    ]
    for r, row in enumerate(pathways, start=1):
        bg = PANEL if r % 2 == 1 else RGBColor(14, 21, 33)
        for c, val in enumerate(row):
            style_table_cell(
                t.cell(r, c), val, bg,
                GOLD_HI if c == 0 else WHITE,
                size=9.1, bold=(c == 0),
                font=FONT_MONO if c in (0, 3) else FONT_UI,
            )

    rect(s, 0.55, 6.34, 12.23, 0.48, fill=ELEV, border=LINE)
    textbox(
        s, 0.72, 6.44, 11.9, 0.28,
        "CLINICAL SAFETY: Startup validator verifies all resource IDs, conditional types, intake flags & scoring params. "
        "Pathway rules are illustrative — require emergency physician & medical-director validation before real use.",
        size=8.9, color=AMBER, font=FONT_MONO,
    )

    # ------------------------------------------------------------------
    # SLIDE 6 — Four-Tier Readiness Architecture & Real vs Simulated
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 6, "06  •  Four-Tier Readiness & Data Transparency",
        "Four-Tier Ingestion & Real vs. Simulated Data Boundary",
        "No live hospital APIs assumed — every observation carries source tier, source name, UTC timestamp & derived TTL state",
        "Clinical Feasibility & Honesty",
    )

    # Left: 4 data tiers stack
    tiers = [
        ("TIER 1", "HMS / API Feed", "+0.00", BLUE, "Future authorised feed; simulated adapter only in MVP."),
        ("TIER 2", "Hospital Portal", "+0.02", GREEN, "Primary pilot path; staff update values in low-tap ledger."),
        ("TIER 3", "Static Registry", "+0.10", AMBER, "Capabilities & offset pins only; NEVER live capacity."),
        ("TIER 4", "Crew Feedback", "+0.05", GOLD_HI, "Post-arrival handover check feeds Beta-Binomial history."),
    ]
    textbox(s, 0.55, 1.46, 4.3, 0.24, "FOUR-TIER OBSERVATION MODEL", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    for i, (code, name, adj, col, note) in enumerate(tiers):
        ty = 1.78 + i * 0.96
        rect(s, 0.55, ty, 4.35, 0.84, fill=PANEL, border=LINE_HI)
        accent_bar(s, 0.55, ty, 0.08, 0.84, col)
        textbox(s, 0.74, ty + 0.10, 0.95, 0.22, code, size=9.0, color=col, bold=True, font=FONT_MONO)
        textbox(s, 1.68, ty + 0.08, 2.1, 0.24, name, size=11.0, color=WHITE, bold=True)
        textbox(s, 3.80, ty + 0.10, 0.95, 0.22, adj, size=9.0, color=GOLD_HI, bold=True, font=FONT_MONO, align=PP_ALIGN.RIGHT)
        textbox(s, 0.74, ty + 0.40, 4.0, 0.36, note, size=9.2, color=MUTED)

    rect(s, 0.55, 5.72, 4.35, 1.04, fill=RGBColor(26, 21, 13), border=AMBER, border_pt=0.9)
    textbox(s, 0.72, 5.84, 4.02, 0.22, "NO-RESPONSE SAFETY RULE", size=8.6, color=AMBER, bold=True, font=FONT_MONO)
    textbox(
        s, 0.72, 6.08, 4.02, 0.58,
        "Expired TTL triggers a one-tap confirmation ping. Silence preserves STALE/UNKNOWN — "
        "never inferred as available. Shows manual phone-check warning.",
        size=9.2, color=WHITE, line_spacing=1.18,
    )

    # Right: Mandatory Real vs Simulated Table
    textbox(s, 5.20, 1.46, 7.58, 0.24, "REAL VS. SIMULATED DATA DISCLOSURE", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    tbl_sh = s.shapes.add_table(7, 3, Inches(5.20), Inches(1.78), Inches(7.58), Inches(4.98))
    rt = tbl_sh.table
    _clear_table_style(rt)
    for idx, w in enumerate([2.45, 2.05, 3.08]):
        rt.columns[idx].width = Inches(w)
    for c, h in enumerate(["Layer / Data Element", "Status in MVP", "Source & Disclosure"]):
        style_table_cell(rt.cell(0, c), h, ELEV, GOLD_HI, size=9.5, bold=True, font=FONT_MONO, is_header=True)

    rv_rows = [
        ("Basemap road tiles", "Public (when online)", "OSM-derived (© OpenStreetMap); offline SVG fallback"),
        ("Hospital pins H1–H4", "SIMULATED / FICTIONAL", "Offset along corridors; not real facility coords"),
        ("ICU / CT / team / blood", "SIMULATED", "Synthetic JSON/SQLite fixtures; zero live HMS"),
        ("Incidents & vitals", "SIMULATED", "Pseudonymous IDs & age bands; zero real PII"),
        ("Traffic & flood zones", "SIMULATED", "Fixed multipliers & small closed GeoJSON tests"),
        ("1,000-case eval results", "SIMULATED RESULTS", "Hidden ground-truth simulator; seeds 200–249"),
    ]
    for r, row in enumerate(rv_rows, start=1):
        bg = PANEL if r % 2 == 1 else RGBColor(14, 21, 33)
        for c, val in enumerate(row):
            fg = AMBER if (c == 1 and "SIMULATED" in val) else (GREEN if c == 1 else WHITE)
            style_table_cell(rt.cell(r, c), val, bg, fg, size=9.5, bold=(c == 1), font=FONT_MONO if c == 1 else FONT_UI)

    # ------------------------------------------------------------------
    # SLIDE 7 — Mumbai Flood & Traffic Routing (OSM + SVG Fallback!)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 7, "07  •  Mumbai Flood & Traffic Routing",
        "RouteProvider Abstraction: Flood Detours & Offline Map Fallback",
        "Small closed GeoJSON polygons ([lon, lat]) block affected road segments — never entire localities — with automatic cached fallback",
        "Technical Depth & Resilience",
    )

    fit_image(s, SHOTS / "simulation_1366x768.png", 0.55, 1.48, 6.02, 3.60)
    textbox(s, 0.55, 5.14, 6.02, 0.24, "Live Leaflet OSM + Kurla Flood Detour (1366×768, 0 overflow)", size=8.6, color=GOLD_HI, font=FONT_MONO, align=PP_ALIGN.CENTER)

    fit_image(s, SHOTS / "svg_fallback_1366x768.png", 6.76, 1.48, 6.02, 3.60)
    textbox(s, 6.76, 5.14, 6.02, 0.24, "Local GeoJSON / SVG Fallback (zero internet tiles required)", size=8.6, color=GREEN, font=FONT_MONO, align=PP_ALIGN.CENTER)

    # 3 routing spec cards underneath
    rspec = [
        ("DemoRouteProvider (Default)", BLUE, "Deterministic route variants & explicit traffic intervals: Normal (1.0×, -1/+2m), Peak (1.2×, -1.5/+4m), Heavy (1.45×, -2/+7m)."),
        ("GraphHopper Adapter (Optional)", GOLD, "Env-configured HTTP adapter supporting custom-model flood avoidance. Mocked-tested with auto cached fallback (Java server deferred)."),
        ("Small Flood Segments (+2m unc.)", RED, "Kurla segment (H2 +4m detour) and Hindmata segment (H4 +5m detour). Valid closed GeoJSON rings in [longitude, latitude] order."),
    ]
    for i, (h, col, body) in enumerate(rspec):
        rx = 0.55 + i * 4.18
        rect(s, rx, 5.50, 3.88, 1.28, fill=PANEL, border=LINE)
        accent_bar(s, rx, 5.50, 3.88, 0.045, col)
        textbox(s, rx + 0.16, 5.62, 3.56, 0.24, h, size=10.2, color=WHITE, bold=True)
        textbox(s, rx + 0.16, 5.90, 3.56, 0.78, body, size=9.1, color=MUTED, line_spacing=1.2)

    # ------------------------------------------------------------------
    # SLIDE 8 — Hospital Pre-Alert & Shadow Plan B
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 8, "08  •  Pre-Alert & Shadow Plan B",
        "Structured Handover Workflow & Zero-Loss Backup Promotion",
        "Acceptance acknowledges intent only (never reserves a bed). Declines or post-READY diversions promote Plan B live over WebSocket.",
        "Innovation & Feasibility",
    )

    # State machine diagram bar
    states = [
        ("SENT", BLUE, "Pre-alert dispatched"),
        ("RECEIVED", RGBColor(56, 189, 248), "Prep unchanged"),
        ("ACCEPTED", GREEN, "Intent only (no bed lock)"),
        ("PREPARING", GOLD_HI, "Prep decays live"),
        ("READY", GREEN, "0m base prep (+Q)"),
    ]
    for i, (st, col, cap) in enumerate(states):
        bx = 0.55 + i * 2.02
        rect(s, bx, 1.48, 1.78, 0.76, fill=PANEL, border=col, border_pt=1.2)
        textbox(s, bx + 0.08, 1.56, 1.62, 0.26, st, size=10.2, color=col, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        textbox(s, bx + 0.08, 1.85, 1.62, 0.28, cap, size=8.0, color=MUTED, align=PP_ALIGN.CENTER)
        if i < 4:
            textbox(s, bx + 1.78, 1.70, 0.24, 0.30, "→", size=14, color=GOLD_HI, bold=True, align=PP_ALIGN.CENTER)

    # Side branch callout for DECLINED / TIMED_OUT + 409 lock
    rect(s, 10.72, 1.48, 2.06, 0.76, fill=RGBColor(26, 15, 19), border=RED, border_pt=1.0)
    textbox(s, 10.80, 1.55, 1.90, 0.26, "DECLINED / TIMEOUT", size=8.5, color=RED, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
    textbox(s, 10.80, 1.82, 1.90, 0.34, "Pre-READY only (409 lock)\n→ promotes Plan B", size=7.8, color=WHITE, align=PP_ALIGN.CENTER)

    # Left explanation panel + Right Hospital Console screenshot
    rect(s, 0.55, 2.48, 4.30, 4.28, fill=PANEL, border=LINE)
    accent_bar(s, 0.55, 2.48, 4.30, 0.05, GOLD)
    textbox(s, 0.75, 2.66, 3.9, 0.24, "WORKFLOW & HERDING RULES", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    bullets(s, 0.75, 3.00, 3.9, 3.6, [
        ("Zero re-entry handover:", "Age band, LKW, synthetic vitals & required prep tags transfer identically to Plan B."),
        ("Strict state guard:", "Direct READY → DECLINED returns HTTP 409; hospital must toggle Diversion or outage instead."),
        ("Shadow Plan B promotion:", "Plan B promotes to Plan A, Plan C rebuilds from remaining eligible sites, logged as PLAN_B_PROMOTED."),
        ("Simultaneous herding:", "Consumables (ICU, blood) subtract only post-snapshot acknowledged demand; CT adds queue wait."),
        ("Live WS sync:", "Dispatcher & Hospital consoles refresh automatically with 3s HTTP polling fallback."),
    ], size=9.9, space_after=8)

    fit_image(s, SHOTS / "hospital_1366x768.png", 5.10, 2.48, 7.68, 4.02)
    textbox(s, 5.10, 6.56, 7.68, 0.24, "Hospital Console — H2 Scoped ED Track Board, Handover Sheet & 18-Row Dynamic Resource Ledger", size=8.4, color=MUTED, font=FONT_MONO, align=PP_ALIGN.CENTER)

    # ------------------------------------------------------------------
    # SLIDE 9 — Technical Architecture & Verification
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 9, "09  •  Technical Architecture",
        "Modular Monolith Preserving the Tested Matching Engine",
        "Zero algorithm duplication across Python/TypeScript; readyreach_v4/ untouched (byte-identical) throughout Phases 1–6",
        "Technical Depth & Engineering Quality",
    )

    # Native layered architecture diagram (4 crisp columns)
    layers = [
        ("FRONTEND (React 19 + TS)", BLUE, [
            "Vite + Tailwind v4 flat ops UI",
            "Dispatcher, Hospital & Sim decks",
            "Leaflet OSM + SVG fallback",
            "Recharts eval report viewer",
            "localStorage cache + UUID queue",
        ]),
        ("FASTAPI BACKEND", GOLD, [
            "REST routers + Pydantic schemas",
            "YAML startup config_validator",
            "SQLite repo (:memory: test mode)",
            "WS /ws/events + 3s poll fallback",
            "Demo / GraphHopper RouteProvider",
        ]),
        ("ENGINE (UNTOUCHED)", GREEN, [
            "readyreach_v4 local editable pkg",
            "3-stage Classify → Filter → Rank",
            "Noisy-OR TTL freshness heuristic",
            "Beta-Binomial history adjustment",
            "In-memory InboundLedger",
        ]),
        ("ISOLATED SIMULATOR", AMBER, [
            "Hidden TruthState dynamics",
            "Lagged/noisy ObservationProcess",
            "Baselines A/B/C vs ReadyReach",
            "5 ablations + 12 sweeps",
            "50 eval seeds × 20 = 1,000 cases",
        ]),
    ]
    for i, (head, col, items) in enumerate(layers):
        lx = 0.55 + i * 3.12
        rect(s, lx, 1.50, 2.86, 3.30, fill=PANEL, border=LINE_HI)
        accent_bar(s, lx, 1.50, 2.86, 0.055, col)
        textbox(s, lx + 0.14, 1.66, 2.58, 0.28, head, size=8.9, color=col, bold=True, font=FONT_MONO)
        bullets(s, lx + 0.14, 2.02, 2.58, 2.65, items, size=9.6, space_after=8, bullet_color=col)
        if i < 3:
            textbox(s, lx + 2.86, 2.96, 0.26, 0.30, "↔" if i < 2 else "→", size=14, color=GOLD_HI, bold=True, align=PP_ALIGN.CENTER)

    # Verification Scorecard bar
    textbox(s, 0.55, 5.06, 12.23, 0.24, "VERIFIED AUTOMATED TEST & QUALITY GATES (ALL PASSING)", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    scores = [
        ("19 / 19", "readyreach_v4\nOriginal Engine"),
        ("41 / 41", "Backend pytest\nAPI / Flow / Route"),
        ("10 / 10", "Simulator pytest\nTruth Isolation"),
        ("8 / 8", "Frontend Vitest\n5 Test Files"),
        ("0 ERRORS", "Ruff • TS • ESLint\nVite Prod Build"),
        ("0 OVERFLOW", "Browser Verified\n1366 & 1440px"),
    ]
    for i, (num, label) in enumerate(scores):
        sx = 0.55 + i * 2.07
        rect(s, sx, 5.38, 1.88, 1.02, fill=ELEV, border=LINE_HI)
        accent_bar(s, sx, 5.38, 1.88, 0.04, GREEN)
        textbox(s, sx + 0.10, 5.52, 1.68, 0.34, num, size=15.5, color=GREEN, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER)
        textbox(s, sx + 0.10, 5.90, 1.68, 0.40, label, size=8.3, color=MUTED, align=PP_ALIGN.CENTER, line_spacing=1.12)

    textbox(
        s, 0.55, 6.52, 12.23, 0.32,
        "Non-blocking advisories reviewed (no destructive upgrades): Starlette httpx/httpx2 test warning, Node 26 localStorage Vitest shim, Vite >500kB Leaflet/Recharts bundle notice.",
        size=8.4, color=MUTED, font=FONT_MONO,
    )

    # ------------------------------------------------------------------
    # SLIDE 10 — Privacy, Reliability, Safety & Feasibility
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 10, "10  •  Privacy, Reliability & Feasibility",
        "Safety-First Engineering Before Any Real-World Pilot",
        "Transparent boundaries: privacy-by-design, graceful offline degradation, clinical governance, and realistic upgrade path",
        "Clinical Feasibility & Safety",
    )

    quads = [
        ("Privacy-by-Design (Synthetic Only)", BLUE, [
            "Zero real PII — pseudonymous case IDs (RR-001) & age bands only.",
            "No patient names, phone numbers, Aadhaar, or real records.",
            "Intended to align with DPDP Act considerations — NOT a claim of legal compliance; formal legal review required before pilot.",
            "Audit-style event log tracks every override, ping, and response.",
        ]),
        ("Offline Resilience & Sync", GREEN, [
            "localStorage caches last hospitals, recommendation, routes & sim state.",
            "Explicit stale-cache warning banner when offline or unreachable.",
            "Offline actions queued with unique UUIDs; idempotent dedup on sync.",
            "STALE_OFFLINE_CONFLICT protection prevents silent overwrites.",
        ]),
        ("Clinical & Dispatch Safety", RED, [
            "No diagnosis, no autonomous dispatch, no waiting on portals to drive.",
            "ACCEPTED ≠ bed reservation; READY → DECLINED blocked (HTTP 409).",
            "Manual dispatcher override always available with required justification.",
            "Stale-essential guardrail flags manual review instead of guessing.",
        ]),
        ("Feasibility & Honest Gaps", AMBER, [
            "MVP runs on SQLite + in-memory InboundLedger (single-process demo).",
            "Production requires PostgreSQL/PostGIS atomic transactions & OIDC auth.",
            "Local GraphHopper + MMR OSM extract deferred; mocked adapter ready.",
            "Role selector is a demo switcher — not real authentication.",
        ]),
    ]
    for idx, (head, col, items) in enumerate(quads):
        col_i = idx % 2
        row_i = idx // 2
        qx = 0.55 + col_i * 6.26
        qy = 1.50 + row_i * 2.66
        rect(s, qx, qy, 5.97, 2.42, fill=PANEL, border=LINE_HI)
        accent_bar(s, qx, qy, 5.97, 0.055, col)
        textbox(s, qx + 0.22, qy + 0.18, 5.53, 0.28, head, size=12.5, color=WHITE, bold=True)
        bullets(s, qx + 0.22, qy + 0.56, 5.53, 1.72, items, size=10.1, space_after=8, bullet_color=col)

    # ------------------------------------------------------------------
    # SLIDE 11 — Actual 1,000-Case Simulation Results (HONEST!)
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 11, "11  •  1,000-Case Held-Out Evaluation",
        "SIMULATED RESULTS — Baselines vs. ReadyReach & Ablations",
        "Train seeds 100–119 (weights frozen) • Held-out eval seeds 200–249 (20 cases/seed = 1,000) • 2,000 bootstrap resamples",
        "Impact & Validation Evidence",
        badge_text="SIMULATED RESULTS • n=1,000",
    )

    # Top row: 3 actual Phase 5 matplotlib PNGs harmonized visually
    fit_image(s, RES / "strategy_t2t_comparison.png", 0.55, 1.44, 4.02, 2.26)
    fit_image(s, RES / "redirections_comparison.png", 4.68, 1.44, 4.02, 2.26)
    fit_image(s, RES / "ablation_results.png", 8.81, 1.44, 3.97, 2.26)

    # Bottom left: Paired differences table across 50 shared seeds
    textbox(s, 0.55, 3.88, 7.72, 0.22, "PAIRED DIFFERENCES ACROSS 50 SHARED SEEDS (ReadyReach − Baseline, 95% CI)", size=8.3, color=GOLD_HI, bold=True, font=FONT_MONO)
    pt_sh = s.shapes.add_table(4, 5, Inches(0.55), Inches(4.14), Inches(7.72), Inches(1.56))
    pt = pt_sh.table
    _clear_table_style(pt)
    for idx, w in enumerate([1.50, 1.66, 1.62, 1.72, 1.22]):
        pt.columns[idx].width = Inches(w)
    for c, h in enumerate(["Comparison", "Mean T2T Δ", "Median Δ*", "P90 Δ*", "Redir/100 Δ"]):
        style_table_cell(pt.cell(0, c), h, ELEV, GOLD_HI, size=8.3, bold=True, font=FONT_MONO, align=PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT, is_header=True)

    paired = [
        ("vs Base A (Nearest)", "−0.65m [−1.40, +0.15]", "−3.89m [−5.23, −2.57]", "+10.02m [+8.54, +11.49]", "−27.6 (50/50)"),
        ("vs Base B (Static)", "−1.09m [−1.92, −0.19]", "−3.58m [−4.91, −2.20]", "+7.49m [+5.79, +9.23]", "−22.1 (48/50)"),
        ("vs Base C (Latest)", "−3.38m [−3.99, −2.84]", "−3.03m [−4.19, −1.90]", "−0.81m [−2.05, +0.38]", "+5.0 (6/50)"),
    ]
    for r, row in enumerate(paired, start=1):
        bg = PANEL if r % 2 == 1 else RGBColor(14, 21, 33)
        for c, val in enumerate(row):
            col = WHITE
            if c == 1 and r == 1:
                col = AMBER
            elif c == 3 and r in (1, 2):
                col = RED
            elif c == 4 and r == 3:
                col = RED
            elif c in (1, 2, 4) and val.startswith("−"):
                col = GREEN
            style_table_cell(pt.cell(r, c), val, bg, col, size=7.7, bold=(c == 0), font=FONT_MONO if c > 0 else FONT_UI, align=PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT)

    # Bottom left regime summary line
    rect(s, 0.55, 5.84, 7.72, 1.00, fill=ELEV, border=LINE_HI)
    textbox(s, 0.70, 5.95, 7.45, 0.22, "OPERATING REGIMES (MEAN T2T, n=250 EACH)  •  *mean of per-seed quantiles", size=8.0, color=GOLD_HI, bold=True, font=FONT_MONO)
    textbox(
        s, 0.70, 6.24, 7.42, 0.50,
        "Normal: RR 25.90m (best) | A 30.05 / B 29.76 / C 29.76m   •   Peak: RR 35.69m (best) | A 36.57 / B 36.83 / C 38.32m\n"
        "Monsoon: A 40.98m (best) | RR 41.19 / B 42.12 / C 45.50m   •   High Demand: A 38.39m (best) | RR 40.61 / B 39.05 / C 43.37m",
        size=7.4, color=WHITE, font=FONT_MONO, line_spacing=1.35,
    )

    # Bottom right: Prominent Honest Weaknesses & Key Drivers box
    rect(s, 8.50, 3.88, 4.28, 2.96, fill=RGBColor(24, 15, 18), border=RED, border_pt=1.0)
    accent_bar(s, 8.50, 3.88, 4.28, 0.05, RED)
    textbox(s, 8.68, 4.02, 3.92, 0.24, "HONEST WEAKNESSES & KEY DRIVERS", size=8.6, color=RED, bold=True, font=FONT_MONO)
    bullets(s, 8.68, 4.30, 3.92, 2.45, [
        ("Overlapping Mean CIs (A/B):", "RR − Base A = −0.65m [−1.40, +0.15] crosses zero; RR clearly beats C (−3.38m, 49/50 seeds)."),
        ("Lower P90 for Base A:", "48.68m vs 59.66m (RR) — 5.4% no_eligible triggers 40m escalation penalty in 4-site network."),
        ("Monsoon & High Demand:", "Base A edges RR by 0.21m (monsoon) and 2.22m (high demand) due to exhaustion fallback."),
        ("Base C redir/100 (41.7 vs 46.7):", "Ignores stale feeds and drops 9.5% to no_eligible (vs 5.4% RR). Fresh @ disp.: RR 36.4% (highest)."),
        ("Ablations:", "no_prep_ack +3.63m (largest); no_monsoon_routing +0.74m; no_freshness raises no_eligible to 9.5%."),
    ], size=8.45, space_after=5.5, bullet_color=AMBER)

    # ------------------------------------------------------------------
    # SLIDE 12 — SDG Alignment, Scalability, Criteria Map & Conclusion
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_chrome(
        s, 12, "12  •  Impact, Scalability & Criteria Map",
        "SDG Alignment, Roadmap & Six Judging Criteria Mapping",
        "A disciplined, honest prototype ready for clinical review, authorised city routing data, and template-master submission",
        "All Six Criteria Summary",
    )

    # Top-left: SDG Alignment
    rect(s, 0.55, 1.48, 5.90, 2.20, fill=PANEL, border=LINE_HI)
    accent_bar(s, 0.55, 1.48, 5.90, 0.05, GREEN)
    textbox(s, 0.76, 1.64, 5.48, 0.24, "UN SDG ALIGNMENT", size=8.8, color=GREEN, bold=True, font=FONT_MONO)
    bullets(s, 0.76, 1.96, 5.48, 1.60, [
        ("SDG 3 — Good Health & Well-Being:", "Targets faster time-to-definitive-treatment & fewer failed handovers in time-critical pathways (Target 3.8)."),
        ("SDG 9 — Industry, Innovation & Infra.:", "Open-standards YAML pathways, RouteProvider abstraction & offline-resilient PWA-style caching."),
        ("SDG 11 — Sustainable Cities:", "Monsoon-resilient urban emergency corridors using segment-level flood detour modeling."),
    ], size=9.8, space_after=7, bullet_color=GREEN)

    # Top-right: 3-phase scalability roadmap
    rect(s, 6.72, 1.48, 6.06, 2.20, fill=PANEL, border=LINE_HI)
    accent_bar(s, 6.72, 1.48, 6.06, 0.05, GOLD)
    textbox(s, 6.92, 1.64, 5.66, 0.24, "SCALABILITY & PILOT ROADMAP", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    phases = [
        ("PHASE A  •  NOW", "Hackathon Sim", "Untouched engine, 3 consoles, 1,000-case isolated simulator."),
        ("PHASE B  •  PILOT", "Shadow Trial", "Physician pathway review, MMR GraphHopper extract, Postgres transactions, calibrated p_h."),
        ("PHASE C  •  SCALE", "City Network", "Authorised HMS/108 APIs, OIDC RBAC, multi-corridor live traffic & DPDP legal sign-off."),
    ]
    for i, (tag, head, desc) in enumerate(phases):
        py = 1.98 + i * 0.54
        textbox(s, 6.92, py, 1.50, 0.22, tag, size=8.2, color=GOLD_HI, bold=True, font=FONT_MONO)
        textbox(s, 8.46, py, 1.30, 0.22, head, size=9.4, color=WHITE, bold=True)
        textbox(s, 9.74, py, 2.86, 0.44, desc, size=8.5, color=MUTED, line_spacing=1.12)

    # Middle: Six Judging Criteria Mapping Table
    textbox(s, 0.55, 3.88, 12.23, 0.24, "JUDGING CRITERIA → SLIDE & EVIDENCE MAPPING", size=8.8, color=GOLD_HI, bold=True, font=FONT_MONO)
    jc_sh = s.shapes.add_table(7, 3, Inches(0.55), Inches(4.16), Inches(12.23), Inches(2.04))
    jc = jc_sh.table
    _clear_table_style(jc)
    for idx, w in enumerate([3.05, 1.75, 7.43]):
        jc.columns[idx].width = Inches(w)
    for c, h in enumerate(["Judging Criterion", "Slides", "Key Prototype Evidence"]):
        style_table_cell(jc.cell(0, c), h, ELEV, GOLD_HI, size=9.0, bold=True, font=FONT_MONO, is_header=True)
    criteria = [
        ("1. Problem & Relevance", "Slides 1, 2", "Mumbai monsoon/traffic delays, secondary redirections, 4 stakeholder pain points."),
        ("2. Innovation & Novelty", "Slides 3, 4, 8", "RA-T2T scoring, stale-essential guardrail, Shadow Plan B promotion, no-bed-lock workflow."),
        ("3. Technical Depth", "Slides 4, 5, 7, 9", "Preserved readyreach_v4 (19 tests), YAML validator, RouteProvider, WS + UUID offline sync."),
        ("4. Clinical Feasibility & Safety", "Slides 5, 6, 10", "4-tier data model, real-vs-simulated table, HTTP 409 lock, privacy-by-design, manual override."),
        ("5. Impact & Validation Evidence", "Slides 11, 12", "Isolated 1,000-case eval, paired 50-seed CIs, 5 ablations, 12 sweeps, honest weaknesses."),
        ("6. Presentation & UX Clarity", "Slides 3, 7, 8, 12", "Flat ops-centre UI verified at 1366×768 & 1440×900, SVG fallback, 5-min demo script."),
    ]
    for r, row in enumerate(criteria, start=1):
        bg = PANEL if r % 2 == 1 else RGBColor(14, 21, 33)
        for c, val in enumerate(row):
            style_table_cell(jc.cell(r, c), val, bg, GOLD_HI if c == 1 else WHITE, size=8.8, bold=(c == 0), font=FONT_MONO if c == 1 else FONT_UI)

    # Bottom conclusion bar
    rect(s, 0.55, 6.32, 12.23, 0.56, fill=ELEV, border=GOLD, border_pt=1.0)
    textbox(
        s, 0.78, 6.44, 11.78, 0.34,
        "CONCLUSION: ReadyReach Mumbai proves readiness-aware coordination reduces redirections (−27.6/100 in 50/50 seeds vs Nearest) "
        "while staying transparent about P90 & monsoon tail trade-offs.  •  Editable draft — transfer to official Singularity 2.0 template if provided.",
        size=9.4, color=WHITE,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


if __name__ == "__main__":
    p = build_deck()
    print(f"Wrote {p} ({len(Presentation(str(p)).slides)} slides)")
