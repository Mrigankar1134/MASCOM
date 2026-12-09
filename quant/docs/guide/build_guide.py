"""Builds docs/MODEL_GUIDE.pdf: how the whole quantmodel system works, with flow diagrams.

    python docs/guide/build_guide.py
"""

from __future__ import annotations

from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as RLImage
from reportlab.platypus import (CondPageBreak, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

OUT = Path(__file__).resolve().parents[1] / "MODEL_GUIDE.pdf"
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("Sans", FONT_DIR + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Bold", FONT_DIR + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Mono", FONT_DIR + "DejaVuSansMono.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily  # noqa: E402

registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")

# Palette
INK = colors.HexColor("#1F2933")
MUTED = colors.HexColor("#5F6B7A")
NAVY = colors.HexColor("#1D3557")
LINE = colors.HexColor("#C9D2DC")
SOFT = colors.HexColor("#EEF2F6")
C_DATA = (colors.HexColor("#E3EEF9"), colors.HexColor("#2F6DB5"))
C_FEAT = (colors.HexColor("#E6F4EF"), colors.HexColor("#2E8B6E"))
C_MODEL = (colors.HexColor("#F1EAF8"), colors.HexColor("#6E4BA6"))
C_CHECK = (colors.HexColor("#FFF4E0"), colors.HexColor("#C27C0E"))
C_OUT = (colors.HexColor("#FDECEC"), colors.HexColor("#B8434A"))
C_INFRA = (colors.HexColor("#ECEFF3"), colors.HexColor("#56657A"))

W, H = A4
CONTENT_W = W - 36 * mm

S = {
    "body": ParagraphStyle("body", fontName="Sans", fontSize=9.4, leading=13.6, textColor=INK, spaceAfter=6),
    "small": ParagraphStyle("small", fontName="Sans", fontSize=8, leading=11, textColor=MUTED, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName="Sans", fontSize=8, leading=10.4, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="Sans-Bold", fontSize=8, leading=10.4, textColor=colors.white),
    "h1": ParagraphStyle("h1", fontName="Sans-Bold", fontSize=17, leading=22, textColor=NAVY, spaceBefore=4,
                         spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Sans-Bold", fontSize=12, leading=16, textColor=NAVY, spaceBefore=10,
                         spaceAfter=5),
    "cap": ParagraphStyle("cap", fontName="Sans", fontSize=8, leading=10.5, textColor=MUTED, spaceBefore=2,
                          spaceAfter=10, alignment=TA_LEFT),
    "bullet": ParagraphStyle("bullet", fontName="Sans", fontSize=9.4, leading=13.4, textColor=INK, leftIndent=12,
                             bulletIndent=2, spaceAfter=2.5),
    "code": ParagraphStyle("code", fontName="Mono", fontSize=7.8, leading=10.5, textColor=INK, backColor=SOFT,
                           borderPadding=(5, 6, 5, 6), spaceBefore=4, spaceAfter=10),
    "title": ParagraphStyle("title", fontName="Sans-Bold", fontSize=26, leading=32, textColor=NAVY),
    "subtitle": ParagraphStyle("subtitle", fontName="Sans", fontSize=12.5, leading=18, textColor=MUTED),
}


def P(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items):
    return [Paragraph(t, S["bullet"], bulletText="•") for t in items]


def table(rows, widths, header=True, zebra=True):
    data = []
    for i, r in enumerate(rows):
        st = S["cellb"] if (header and i == 0) else S["cell"]
        data.append([c if not isinstance(c, str) else Paragraph(c, st) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
             ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
    if zebra:
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), SOFT))
    t.setStyle(TableStyle(style))
    return t


# --------------------------------------------------------------------------- #
# Diagram helpers
# --------------------------------------------------------------------------- #

def box(d, x, y, w, h, title, sub=None, pal=C_DATA, title_size=8.2, sub_size=6.9):
    fill, stroke = pal
    d.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=0.9))
    tl = simpleSplit(title, "Sans-Bold", title_size, w - 10)
    sl = simpleSplit(sub, "Sans", sub_size, w - 10) if sub else []
    total = len(tl) * (title_size + 1.6) + len(sl) * (sub_size + 1.5) + (2 if sl else 0)
    cy = y + h / 2 + total / 2 - title_size
    for ln in tl:
        d.add(String(x + w / 2, cy, ln, fontName="Sans-Bold", fontSize=title_size, fillColor=stroke,
                     textAnchor="middle"))
        cy -= title_size + 1.6
    cy -= 2
    for ln in sl:
        d.add(String(x + w / 2, cy, ln, fontName="Sans", fontSize=sub_size, fillColor=INK, textAnchor="middle"))
        cy -= sub_size + 1.5


def arrow(d, pts, color=MUTED, width=0.9, head=4.5, label=None, label_dx=4, label_dy=0):
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=width))
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    l, r = a + math.radians(150), a - math.radians(150)
    d.add(Polygon([x2, y2, x2 + head * math.cos(l), y2 + head * math.sin(l),
                   x2 + head * math.cos(r), y2 + head * math.sin(r)], fillColor=color, strokeColor=color,
                  strokeWidth=0.5))
    if label:
        mx, my = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
        d.add(String(mx + label_dx, my + label_dy, label, fontName="Sans", fontSize=6.6, fillColor=MUTED))


def note(d, x, y, text, size=6.8, color=MUTED, anchor="start", bold=False):
    d.add(String(x, y, text, fontName="Sans-Bold" if bold else "Sans", fontSize=size, fillColor=color,
                 textAnchor=anchor))


def figure(drawing, caption):
    return KeepTogether([drawing, P(caption, "cap")])


# --------------------------------------------------------------------------- #
# Diagrams
# --------------------------------------------------------------------------- #

def fig_overview():
    w, h = CONTENT_W, 400
    d = Drawing(w, h)
    side_w = 104
    main_w = w - side_w - 14
    # sources
    srcs = [("Yahoo", "daily prices and NIFTY"), ("Upstox", "5-min bars since 2022, live"),
            ("Fyers", "5-min bars, cross-check"), ("NSE archives", "delivery %, futures"),
            ("IIM Ahmedabad", "India factors")]
    bw = (main_w - 4 * 6) / 5
    for i, (t, s) in enumerate(srcs):
        x = i * (bw + 6)
        box(d, x, h - 52, bw, 44, t, s, C_DATA)
        arrow(d, [(x + bw / 2, h - 52), (x + bw / 2, h - 72)])
    note(d, 0, h - 4, "1  DATA SOURCES (all free)", bold=True, color=C_DATA[1])
    box(d, 0, h - 116, main_w, 44, "Data layer",
        "cleaned bar store (monthly files), universes of 74 and 183 stocks, sectors, holiday / split / bad-tick "
        "checks, every input lagged to what was known at the time", C_DATA)
    arrow(d, [(main_w / 2, h - 116), (main_w / 2, h - 136)])
    box(d, 0, h - 180, main_w, 44, "Feature engine",
        "34 daily features in 6 groups, ranked across stocks each day (size and beta removed for the 3-month "
        "engine); 13 intraday features, sector-relative, with VWAP x volume conviction",
        C_FEAT)
    note(d, 0, h - 194, "2  MODELS", bold=True, color=C_MODEL[1])
    mw = (main_w - 2 * 8) / 3
    models = [("Daily horizon models", "next session, 1 day, 1 week, 1 month, 3 months, 1 year: trees, Ridge, blend"),
              ("3-month engine (v3)", "Ridge on a sector-neutral, volatility-scaled target; size-neutral features"),
              ("Intraday tracker", "every 30 minutes, vs its sector and NIFTY: beat NIFTY in the next hour and by the close")]
    for i, (t, s) in enumerate(models):
        x = i * (mw + 8)
        arrow(d, [(x + mw / 2, h - 180), (x + mw / 2, h - 202)])
        box(d, x, h - 254, mw, 52, t, s, C_MODEL)
        arrow(d, [(x + mw / 2, h - 254), (x + mw / 2, h - 276)])
    note(d, 0, h - 266, "3  DECISIONS", bold=True, color=C_OUT[1])
    outs = [("Picks and calls", "BUY / NEUTRAL / AVOID with confidence, only where a horizon is proven"),
            ("Rebalance sheet", "GO / HALF / PAUSE, whole-share orders vs your holdings, tax-aware, news gate"),
            ("Live record", "predicted vs actual, every snapshot, multi-day tally")]
    for i, (t, s) in enumerate(outs):
        x = i * (mw + 8)
        box(d, x, h - 328, mw, 52, t, s, C_OUT)
    # side: validation
    sx = main_w + 14
    box(d, sx, h - 328, side_w, 256, "Validation and audit",
        "walk-forward with a purge gap, calibration, t-statistics, size-neutral checks, factor attribution, "
        "overfitting tests, the point-in-time universe", C_CHECK)
    for yy in (h - 158, h - 228, h - 302):
        arrow(d, [(main_w + 13, yy), (main_w + 2, yy)], color=C_CHECK[1])
    # infrastructure strip
    box(d, 0, 0, w, 50, "Runs on AWS (Mumbai): one small EC2 server",
        "cron schedule in IST  ·  code delivered from GitHub via S3  ·  broker credentials in SSM Parameter Store "
        "(encrypted)  ·  nightly backup to S3  ·  only HTTPS open (password, fail2ban)  ·  never places orders", C_INFRA)
    arrow(d, [(w / 2, 50), (w / 2, 70)], color=C_INFRA[1])
    return d


def fig_daily_pipeline():
    w, h = CONTENT_W, 330
    d = Drawing(w, h)
    steps = [
        ("Prices", "daily OHLCV for each stock and the benchmark", C_DATA),
        ("Features at the close of day t", "only data up to t; ranked 0-1 across stocks that day", C_FEAT),
        ("Label", "return over the horizon after t, minus NIFTY's (or the sector-neutral target)", C_FEAT),
        ("Walk-forward training", "fit only on rows whose labels ended before t, minus a purge gap; refit on a schedule",
         C_MODEL),
        ("Out-of-sample score", "the model's raw score for each stock on day t", C_MODEL),
        ("Calibration", "isotonic map from score to probability of beating NIFTY, fitted on earlier years", C_CHECK),
        ("Evaluation", "IC, decile returns, BUY net of costs, BUY vs the average stock, both halves of history",
         C_CHECK),
        ("Verdict and gates", "PROVEN / NOT PROVEN; audit gates for horizons whose edge is size or survivorship",
         C_CHECK),
        ("Call", "BUY / NEUTRAL / AVOID with High / Medium / Low confidence, sector cap, breadth limit", C_OUT),
    ]
    bw, bh, gap = w * 0.62, 29, 6.5
    x = (w - bw) / 2
    y = h - bh
    for i, (t, s, pal) in enumerate(steps):
        box(d, x, y, bw, bh, t, s, pal, title_size=7.8, sub_size=6.6)
        if i < len(steps) - 1:
            arrow(d, [(x + bw / 2, y), (x + bw / 2, y - gap)])
        y -= bh + gap
    # side notes
    note(d, x + bw + 8, h - 3.5 * (bh + gap), "no look-ahead:", bold=True)
    note(d, x + bw + 8, h - 3.5 * (bh + gap) - 9, "the test day never")
    note(d, x + bw + 8, h - 3.5 * (bh + gap) - 18, "informs its own model")
    note(d, x - 8, h - 6.5 * (bh + gap), "a horizon must", anchor="end", bold=True)
    note(d, x - 8, h - 6.5 * (bh + gap) - 9, "prove itself before", anchor="end")
    note(d, x - 8, h - 6.5 * (bh + gap) - 18, "it may make calls", anchor="end")
    return d


def fig_walkforward():
    w, h = CONTENT_W, 150
    d = Drawing(w, h)
    x0, x1 = 60, w - 10
    note(d, x0, h - 10, "time →", bold=True)
    rows = 4
    for i in range(rows):
        y = h - 34 - i * 26
        note(d, 0, y + 5, f"Refit {i + 1}", bold=True)
        tr_end = x0 + 140 + i * 55
        d.add(Rect(x0, y, tr_end - x0, 15, fillColor=C_MODEL[0], strokeColor=C_MODEL[1], strokeWidth=0.6))
        d.add(Rect(tr_end, y, 22, 15, fillColor=colors.white, strokeColor=MUTED, strokeWidth=0.6,
                   strokeDashArray=[2, 2]))
        d.add(Rect(tr_end + 22, y, 70, 15, fillColor=C_OUT[0], strokeColor=C_OUT[1], strokeWidth=0.6))
        if i == 0:
            note(d, x0 + 5, y + 4.5, "training: labels finished", size=6.4, color=C_MODEL[1])
            note(d, tr_end + 1.5, y + 4.5, "purge", size=6.0)
            note(d, tr_end + 26, y + 4.5, "predict (unseen)", size=6.4, color=C_OUT[1])
    note(d, x0, 14, "Training always ends a horizon's length before the first test day, so no training label "
         "overlaps the test period.", size=6.8)
    note(d, x0, 4, "The window grows, and the model is refitted on the horizon's schedule.", size=6.8)
    return d


def fig_plan():
    w, h = CONTENT_W, 250
    d = Drawing(w, h)
    bw = 118
    box(d, 0, h - 50, bw, 44, "3-month scores", "v3 model, refitted on all history", C_MODEL)
    box(d, 0, h - 110, bw, 44, "Eligible stocks", "the 100 most traded today (63-day traded value)", C_DATA)
    arrow(d, [(bw / 2, h - 50), (bw / 2, h - 66)])
    ins = [("Expected return", "alpha = IC 0.05 × volatility × score z-value"),
           ("Risk model", "Ledoit-Wolf covariance from 252 days, scaled to 20 days"),
           ("Your holdings", "holdings.json: tax lots (FIFO), cost, date")]
    cx = bw + 26
    iw = 142
    for i, (t, s) in enumerate(ins):
        y = h - 50 - i * 56
        box(d, cx, y, iw, 44, t, s, C_FEAT)
    arrow(d, [(bw, h - 88), (cx - 2, h - 28)])
    arrow(d, [(bw, h - 88), (cx - 2, h - 84)])
    ox = cx + iw + 24
    ow = w - ox
    box(d, ox, h - 162, ow, 156, "Convex optimiser (cvxpy)",
        "maximise  alpha·w − γ·risk(w − b) − buy cost − sell cost   subject to: fully invested, long only, "
        "≤ 10% per stock, ≤ 35% per sector, news caps. γ = 10; cost 0.20% a side; selling a winner also "
        "costs a quarter of the tax it brings forward, plus the 20%→12.5% gap in months 9-12", C_CHECK)
    for i in range(3):
        y = h - 28 - i * 56
        arrow(d, [(cx + iw, y), (ox - 2, y)])
    box(d, ox, h - 230, ow * 0.48, 50, "Weights", "under 0.5% dropped; half size in the crash-risk state", C_OUT)
    box(d, ox + ow * 0.52, h - 230, ow * 0.48, 50, "Orders", "whole shares vs holdings, in the rebalance sheet",
        C_OUT)
    arrow(d, [(ox + ow * 0.24, h - 162), (ox + ow * 0.24, h - 178)])
    arrow(d, [(ox + ow * 0.48, h - 205), (ox + ow * 0.52 - 2, h - 205)])
    arrow(d, [(ox + ow * 0.76, h - 230), (ox + ow * 0.76, h - 244), (cx + iw / 2, h - 244),
              (cx + iw / 2, h - 162)], color=C_FEAT[1])
    note(d, cx + iw / 2 + 4, h - 240, "after you trade", size=6.4, color=C_FEAT[1])
    return d


def fig_sheet():
    w, h = CONTENT_W, 270
    d = Drawing(w, h)
    lw = 150
    ins = [("Data gate", "closes present; Yahoo vs NSE bhavcopy ≤ 0.5%; price bands; ASM/GSM lists", C_CHECK),
           ("Regime gate", "NIFTY < 200-day avg AND 20-day vol > 80th pctile → crash-risk state", C_CHECK),
           ("News and deals gate", "HARD_VETO → no adding and review; other filings and large deals flagged", C_CHECK),
           ("Holdings", "holdings.json: shares, cost, date → current weights and tax state", C_DATA),
           ("Model stability", "Ridge coefficients vs last run: sign flips, size", C_CHECK)]
    for i, (t, sub, pal) in enumerate(ins):
        y = h - 46 - i * 50
        box(d, 0, y, lw, 42, t, sub, pal, title_size=7.6, sub_size=6.4)
        arrow(d, [(lw, y + 21), (lw + 26, y + 21)])
    mx = lw + 28
    box(d, mx, 4, 30, h - 8, "", None, (colors.white, LINE))
    note(d, mx + 15, h / 2, "→", size=12, anchor="middle")
    ox = mx + 44
    ow = w - ox
    box(d, ox, h - 64, ow, 58, "Status", "PAUSED if data or model checks fail · HALF-SIZE in the crash-risk state · "
        "otherwise ACTIVE; rebalance every 20 trading days; FIFO tax lots and harvesting ideas", C_MODEL)
    box(d, ox, h - 134, ow, 58, "Optimiser → whole-share orders", "tax-aware selling, news caps, stocks under 5% "
        "of the account; BUY / ADD / TRIM / SELL with limit band, tax notes, cost", C_MODEL)
    arrow(d, [(ox + ow / 2, h - 64), (ox + ow / 2, h - 76)])
    box(d, ox, h - 204, ow, 58, "plan_latest.md + plan_latest.json", "1 status · 2 orders · 3 why (tier, size-neutral "
        "z, drivers, risk share, flags) · 4 guardrails · 5 live scorecard vs NIFTYBEES, Momentum 30 ETF, "
        "equal weight", C_OUT)
    arrow(d, [(ox + ow / 2, h - 134), (ox + ow / 2, h - 146)])
    box(d, ox, h - 264, ow, 48, "Next morning", "you place the orders; the 09:46 tracker snapshot checks whether each "
        "buy is stretched above VWAP; then update holdings.json", C_OUT)
    arrow(d, [(ox + ow / 2, h - 204), (ox + ow / 2, h - 216)])
    return d


def fig_news():
    w, h = CONTENT_W, 200
    d = Drawing(w, h)
    steps = [("NSE filings", "announcements API every 15 min; RSS fallback", C_DATA),
             ("Deals", "bulk and block deals; institutions and promoters only, round trips dropped", C_DATA),
             ("Rule classifier", "HARD_VETO, CATALYST_NEG/POS, EARNINGS, ROUTINE; no LLM", C_FEAT),
             ("Ledger", "published and ingested times; after 15:30 → next session", C_FEAT)]
    bw = (w - 3 * 14) / 4
    for i, (t, sub, pal) in enumerate(steps):
        x = i * (bw + 14)
        box(d, x, h - 52, bw, 46, t, sub, pal)
        if i < 3:
            arrow(d, [(x + bw, h - 29), (x + bw + 12, h - 29)])
    lx = 3 * (bw + 14) + bw / 2
    half = (w - 14) / 2
    box(d, 0, h - 128, half, 50, "Lane 1: event gate (live now)",
        "no adding after a HARD_VETO; other filings and large deals flagged; can only remove risk", C_OUT)
    box(d, half + 14, h - 128, half, 50, "Lane 2: features, logged forward",
        "attention shock, decayed sentiment, news-price divergence; not used by the model yet", C_MODEL)
    arrow(d, [(lx, h - 52), (lx, h - 66), (half / 2, h - 66), (half / 2, h - 78)])
    arrow(d, [(lx, h - 66), (half + 14 + half / 2, h - 66), (half + 14 + half / 2, h - 78)])
    box(d, half + 14, h - 192, half, 50, "June 2027: forward test", "IC t ≥ 2 on data recorded live → late fusion "
        "0.85 price + 0.15 news, as a new counted trial", C_CHECK)
    arrow(d, [(half + 14 + half / 2, h - 128), (half + 14 + half / 2, h - 140)])
    for i, ln in enumerate(["Why rules, not a language model: a model trained", "on later text already knows how prices moved",
                            "after old news (look-ahead). Rules cannot. LLM", "scoring can only be validated forward, and the",
                            "forward record starts now."]):
        note(d, 0, h - 146 - i * 9.5, ln, size=6.8)
    return d


def fig_tracker():
    w, h = CONTENT_W, 262
    d = Drawing(w, h)
    lw = 150
    box(d, 0, h - 48, lw, 42, "09:05  Train", "500 sessions (recent count more); sector-relative features",
        C_MODEL)
    note(d, 0, h - 62, "EVERY 30 MINUTES, 09:46 - 14:46", bold=True, color=C_DATA[1])
    box(d, 0, h - 112, lw * 0.48, 42, "Upstox", "all 183 stocks + NIFTY, seconds", C_DATA)
    box(d, lw * 0.52, h - 112, lw * 0.48, 42, "Fyers", "only if Upstox misses > 10%", C_DATA)
    box(d, 0, h - 172, lw, 42, "Adjust", "corporate actions rescaled against Yahoo; full Fyers cross-check at 15:50",
        C_CHECK)
    arrow(d, [(lw * 0.24, h - 112), (lw * 0.24, h - 128)])
    arrow(d, [(lw * 0.76, h - 112), (lw * 0.76, h - 128)])
    box(d, 0, h - 232, lw, 42, "Snapshot features", "moves vs own sector, VWAP x volume conviction, gap, VWAP "
        "distance, relative volume", C_FEAT)
    arrow(d, [(lw / 2, h - 172), (lw / 2, h - 188)])
    rx = lw + 30
    rw = w - rx
    box(d, rx, h - 232, rw, 42, "Predict", "P(beat NIFTY in the next 60 minutes), P(beat NIFTY by the close); "
        "re-centred within each snapshot so the average stock is 50%", C_MODEL)
    arrow(d, [(lw, h - 211), (rx - 2, h - 211)])
    box(d, rx, h - 172, rw, 42, "Record", "appended to the day's ledger with the time and data source; "
        "marked live (made in real time) or replay", C_OUT)
    arrow(d, [(rx + rw / 2, h - 190), (rx + rw / 2, h - 174)])
    box(d, rx, h - 112, rw, 42, "15:50  Compare", "actual moves after each snapshot: hit rate, rank correlation, "
        "top vs bottom fifth, right vs the average stock, tradable only up to 15:00", C_CHECK)
    arrow(d, [(rx + rw / 2, h - 130), (rx + rw / 2, h - 114)])
    box(d, rx, h - 48, rw, 42, "Reports", "today's predicted-vs-actual report; all-days tally with daily t-statistics, "
        "market-regime and volume slices", C_OUT)
    arrow(d, [(rx + rw / 2, h - 70), (rx + rw / 2, h - 50)])
    arrow(d, [(lw, h - 27), (lw + 15, h - 27), (lw + 15, h - 198), (rx - 2, h - 198)], color=C_MODEL[1])
    note(d, 0, 14, "The model never sees bars after the snapshot it predicts from. A snapshot that could not run live "
         "(for example a server restart) can be replayed later,", size=6.8)
    note(d, 0, 4, "and is labelled 'replay' so the live record stays honest.", size=6.8)
    return d


def fig_fyers_login():
    w, h = CONTENT_W, 92
    d = Drawing(w, h)
    steps = [("You log in", "Fyers login link, each morning", C_OUT),
             ("Redirect address", "contains auth_code=...; the page won't load", C_DATA),
             ("CloudShell", "hidden input, saved encrypted in SSM", C_INFRA),
             ("fyers-auto", "server checks every minute, 08:00-15:00", C_CHECK),
             ("Token for today", "used by every snapshot until the close", C_MODEL)]
    bw = (w - 4 * 14) / 5
    for i, (t, s, pal) in enumerate(steps):
        x = i * (bw + 14)
        box(d, x, 26, bw, 52, t, s, pal)
        if i < 4:
            arrow(d, [(x + bw, 52), (x + bw + 12, 52)])
    note(d, 0, 8, "The secret never passes through chat or the code repository. If you skip the login, snapshots run on "
         "Upstox alone and say so.", size=6.8)
    return d


def fig_setups():
    w, h = CONTENT_W, 92
    d = Drawing(w, h)
    steps = [("Stocks in play", "relative volume ≥ 1.5, gap or range ≥ 0.5 ATR, liquid", C_DATA),
             ("Setups", "opening-range breakouts (5 and 15 min), VWAP fade", C_FEAT),
             ("Triple barrier", "+0.5 ATR target, −0.25 ATR stop, exit 15:10", C_FEAT),
             ("Meta-label model", "learns which setups to take", C_MODEL),
             ("Costs and verdict", "0.13% round trip at ₹1 lakh; walk-forward", C_CHECK)]
    bw = (w - 4 * 14) / 5
    for i, (t, s, pal) in enumerate(steps):
        x = i * (bw + 14)
        box(d, x, 26, bw, 52, t, s, pal)
        if i < 4:
            arrow(d, [(x + bw, 52), (x + bw + 12, 52)])
    note(d, 0, 8, "Five years of Upstox bars, 60,477 setups: about −0.11% per trade after costs. Verdict: NO EDGE, so "
         "the setups are no longer scanned live.", size=6.8)
    return d


IMG = Path(__file__).resolve().parent / "img"


def shot(name, width, caption=None):
    """A screenshot of the website, scaled to `width` points, with a thin frame."""
    from PIL import Image as PILImage
    path = IMG / name
    w0, h0 = PILImage.open(path).size
    img = RLImage(str(path), width=width, height=width * h0 / w0)
    t = Table([[img]], colWidths=[width + 2])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 1),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return [t, P(caption, "cap")] if caption else [t]


def fig_web():
    w, h = CONTENT_W, 120
    d = Drawing(w, h)
    steps = [("Model outputs", "plan sheet, tracker, filings, backtests (server, every evening)", C_MODEL),
             ("web-export", "7 JSON files; daily ones refreshed at 20:40 IST", C_FEAT),
             ("Static site", "React app, built once; reads the JSON at load", C_DATA),
             ("nginx on EC2", "HTTPS (Let's Encrypt), password, rate limit, gzip", C_INFRA),
             ("Your browser", "desktop or phone; dark or light", C_OUT)]
    bw = (w - 4 * 14) / 5
    for i, (t, sub, pal) in enumerate(steps):
        x = i * (bw + 14)
        box(d, x, 40, bw, 62, t, sub, pal)
        if i < 4:
            arrow(d, [(x + bw, 71), (x + bw + 12, 71)])
    note(d, 0, 18, "Nothing on the site can place an order or change the model; it only reads files the model already "
         "wrote. Every number on it comes from those files.", size=6.8)
    return d


def fig_infra():
    w, h = CONTENT_W, 210
    d = Drawing(w, h)
    box(d, 0, h - 50, 120, 44, "GitHub repository", "Mrigankar1134/MASCOM, branch with every change", C_INFRA)
    box(d, 0, h - 120, 120, 44, "S3 code bundle", "latest.tar.gz, published after each change", C_INFRA)
    arrow(d, [(60, h - 50), (60, h - 74)])
    sx, sw = 150, w - 150 - 130
    d.add(Rect(sx, h - 190, sw, 184, rx=5, ry=5, fillColor=C_INFRA[0], strokeColor=C_INFRA[1], strokeWidth=0.9))
    note(d, sx + sw / 2, h - 20, "EC2 server (Mumbai, ap-south-1)", size=8.2, color=C_INFRA[1], anchor="middle",
         bold=True)
    inner = [("cron (IST)", "the daily schedule"), ("quantmodel-run <job>", "lock, logs, secrets for that job only"),
             ("Python package", "quantmodel, in a virtual environment"),
             ("Data disk", "bar store, caches, outputs, ledgers")]
    for i, (t, s) in enumerate(inner):
        y = h - 58 - i * 33
        box(d, sx + 14, y, sw - 28, 27, t, s, (colors.white, C_INFRA[1]), title_size=7.4, sub_size=6.4)
        if i < 3:
            arrow(d, [(sx + sw / 2, y), (sx + sw / 2, y - 5)])
    arrow(d, [(120, h - 98), (sx - 2, h - 98)])
    note(d, 124, h - 93, "update", size=6.4)
    rx = w - 116
    box(d, rx, h - 50, 116, 44, "SSM Parameter Store", "Upstox and Fyers credentials, encrypted", C_CHECK)
    box(d, rx, h - 120, 116, 44, "Market data APIs", "Yahoo, Upstox, Fyers, NSE archives", C_DATA)
    box(d, rx, h - 190, 116, 44, "S3 backup", "bar store and outputs, nightly", C_INFRA)
    arrow(d, [(rx, h - 28), (sx + sw + 2, h - 28)], color=C_CHECK[1])
    arrow(d, [(rx, h - 98), (sx + sw + 2, h - 98)], color=C_DATA[1])
    arrow(d, [(sx + sw, h - 168), (rx - 2, h - 168)])
    note(d, 0, 6, "Managed through AWS Systems Manager (no SSH, no open inbound ports). Nothing on the server can place "
         "an order.", size=6.8)
    return d


# --------------------------------------------------------------------------- #
# Page furniture
# --------------------------------------------------------------------------- #

def on_page(c, doc):
    c.saveState()
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5)
    c.line(18 * mm, H - 14 * mm, W - 18 * mm, H - 14 * mm)
    c.setFont("Sans", 7.5)
    c.setFillColor(MUTED)
    c.drawString(18 * mm, H - 12 * mm, "quantmodel: how the system works")
    c.drawRightString(W - 18 * mm, H - 12 * mm, "9 December 2026")
    c.drawString(18 * mm, 10 * mm, "Research output, not investment advice. The system never places orders.")
    c.drawRightString(W - 18 * mm, 10 * mm, f"{doc.page}")
    c.restoreState()


def on_first(c, doc):
    c.saveState()
    c.setFillColor(NAVY)
    c.rect(0, H - 8 * mm, W, 8 * mm, fill=1, stroke=0)
    c.restoreState()


# --------------------------------------------------------------------------- #
# Content
# --------------------------------------------------------------------------- #

TRACKER_TEST = Spacer(1, 1)


def build():
    st = []
    cw = CONTENT_W

    # Cover
    st += [Spacer(1, 40 * mm), P("quantmodel", "title"), Spacer(1, 4),
           P("How the whole system works: data, features, models, validation, decisions, live tracking and the "
             "server that runs it, with flow diagrams", "subtitle"), Spacer(1, 14 * mm)]
    st.append(table([
        ["What it is", "A research system that ranks Indian stocks and records predictions at several horizons, "
                       "from the next 30 minutes to a year, and tests every claim on history it has not seen."],
        ["What it is not", "A trading bot. It never places orders, and it shows a call only where a horizon has "
                           "passed its tests."],
        ["Market", "NSE India. 74 large caps for the daily horizons; 183 liquid stocks for the 3-month engine and "
                   "the intraday tracker."],
        ["Data", "Free: Yahoo Finance, Upstox and Fyers (5-minute bars), NSE archives, IIM Ahmedabad factors."],
        ["Headline result", "On NSE's point-in-time universe (delisted stocks included), the 3-month plan made "
                            "11.5% a year after tax in 2018-2026 (dividends included), level with NIFTYBEES (11.3%) and "
                            "far below a Momentum 30 replica (20.9%). Its 17.9% on today's stock list over the same "
                            "years was mostly survivorship."],
        ["Where it runs", "One small AWS EC2 server in Mumbai, on a cron schedule in Indian time."],
        ["Code", "GitHub Mrigankar1134/MASCOM, folder quant/ (Python package quantmodel)."],
    ], [32 * mm, cw - 32 * mm], header=False))
    st += [Spacer(1, 12 * mm), P("Contents", "h2")]
    toc = ["1. The system at a glance", "2. Data", "3. Features", "4. What is predicted",
           "5. How models are trained and tested", "6. Status of each horizon",
           "7. The 3-month engine and the portfolio plan", "8. The rebalance sheet", "9. Company news",
           "10. Intraday: setups and the live tracker", "11. Is the edge real?",
           "12. Infrastructure and daily schedule", "13. The website", "14. Commands",
           "15. Limits, and how to read the results"]
    st += bullets(toc)
    st.append(PageBreak())

    # 1
    st += [P("1. The system at a glance", "h1"),
           P("Everything flows one way:"),
           *bullets([
               "<b>Free data</b> is cleaned and lined up so that each day only sees what was known that day.",
               "<b>Features</b> turn prices and volumes into comparable numbers for every stock.",
               "<b>Models</b> are trained on the past and scored on the future, one step at a time.",
               "<b>Decisions</b> (calls, a portfolio plan, a live record) are only produced where the tests "
               "support them.",
           ]),
           P("A validation layer sits beside every model, and an audit can switch a horizon off."),
           figure(fig_overview(), "Figure 1. The whole system. Arrows show data moving from sources to decisions; "
                  "the validation layer checks each model before it may make calls.")]
    st += [P("Three ideas run through every part:", "body"),
           *bullets([
               "<b>Point in time.</b> A prediction for day t uses only data that existed at the close of day t (or at "
               "the snapshot minute, intraday). Files published in the evening, such as NSE delivery data, are lagged "
               "a day.",
               "<b>Out of sample.</b> Every number quoted comes from predictions made by a model that had never seen "
               "the period being predicted.",
               "<b>Prove it or stay quiet.</b> A horizon gets BUY / AVOID calls only if its out-of-sample record "
               "passes the significance and cost tests. Otherwise it shows NEUTRAL, with the reason.",
           ])]
    st.append(PageBreak())

    # 2 Data
    st += [P("2. Data", "h1"),
           table([
               ["Source", "What", "Used for", "Point-in-time handling"],
               ["Yahoo Finance", "Daily open, high, low, close, volume for each stock; NIFTY 50 index; NIFTYBEES ETF",
                "All daily horizons, the 3-month engine, benchmarks", "Holiday-filled bars get no label; impossible "
                "opens (outside the day's range or beyond the 20% circuit) are masked"],
               ["Upstox (v3 API)", "5-minute bars since January 2022; today's bars live", "Intraday tests and the "
                "live tracker", "Bars after 15:25 dropped; sessions gapping more than 20% skipped (bars are not "
                "split-adjusted)"],
               ["Fyers (v3 API)", "5-minute bars for recent months; today's bars live", "Live cross-check and gap "
                "filling", "Needs a daily login; slow pacing (1.2 s per request) to avoid rate limits"],
               ["NSE archives", "Delivery % (MTO files) and stock futures (F&amp;O bhavcopy), 2016 onward",
                "Tested as features (v5)", "Published after the close, so lagged one trading day"],
               ["IIM Ahmedabad", "India market, size, value and momentum factor returns, survivorship-adjusted",
                "Checking whether returns are skill or factor exposure", "Daily, 1993-2025"],
           ], [31 * mm, 45 * mm, 38 * mm, cw - 114 * mm]),
           Spacer(1, 8),
           P("Universes", "h2"),
           *bullets([
               "<b>india</b> (74 stocks): large caps, used by the daily horizon models and the forecast commands.",
               "<b>india_wide</b> (183 stocks): liquid NSE stocks with sectors (hand-assigned for the 109 added "
               "names), used by the 3-month engine and the intraday tracker. One, ICICIPRULI, has under 300 days "
               "of Yahoo history and is dropped by the daily loader, so screens built from Yahoo show 182.",
               "<b>Point-in-time</b> (pit-backtest): the 200 most traded stocks on each date from NSE's bhavcopy, "
               "delisted companies included; 1,038 companies since 2013. Research is judged on this one.",
               "<b>Liquid at the time</b>: for portfolio decisions, only the 100 most traded stocks on each date "
               "(63-day average traded value) are eligible. This reduces the bias from using today's list of "
               "stocks but does not remove it: the point-in-time re-run shows how much is left (section 11).",
           ]),
           P("The intraday bar store", "h2"),
           P("5-minute bars are kept in monthly compressed files, one per field (open, high, low, close, volume), "
             "aligned so every field has the same timestamps. New bars are merged in after each session and "
             "backed up to S3 every night. Only the regular session, 09:15 to 15:25 bar starts, is kept.")]
    st.append(PageBreak())

    # 3 Features
    st += [P("3. Features", "h1"),
           P("Each feature is computed at the close of day t from data up to t. On every date, stock features are "
             "converted to ranks between 0 and 1 across stocks, so a feature means 'where this stock stands today'. "
             "This removes outliers and changes in market-wide scale (the Gu, Kelly and Xiu practice). Market "
             "backdrop features are the same for every stock and are left as they are."),
           table([
               ["Group", "Features", "Plain meaning"],
               ["Momentum and trend", "12-1, 6-1 and 3-1 month momentum; distance from 52-week high; price vs "
                "200-day average; 50 vs 200-day average", "Has the stock been rising, and is it in an uptrend?"],
               ["Recent moves (reversal)", "1-month, 5-day and 1-day return; RSI(14); distance from the 20-day "
                "high and low", "Short-term overreaction that tends to reverse"],
               ["Volatility and risk", "63 and 252-day volatility; downside volatility; max drawdown; beta; "
                "idiosyncratic volatility; skew; 21-day volatility", "How risky and how jumpy the stock is"],
               ["Liquidity and size", "63-day traded value; Amihud illiquidity", "How big and how easy to trade"],
               ["Today's bar", "Gap; open-to-close; range; close location; relative volume",
                "What happened in the latest session"],
               ["Market backdrop", "NIFTY's 1-day, 5-day, 1-month and 1-year returns; NIFTY volatility; NIFTY vs "
                "its 200-day average; day of week", "The environment every stock shares"],
           ], [30 * mm, 78 * mm, cw - 108 * mm]),
           Spacer(1, 8),
           P("Size and beta neutralisation (3-month engine)", "h2"),
           P("On each date every ranked feature is regressed on the stock's size (traded value) and beta, and only "
             "the residual is kept. Size and beta themselves are then dropped. This stops the model from simply "
             "buying smaller, riskier stocks. That tilt looked like skill in backtests but was mostly survivorship."),
           P("Features tested and not adopted", "h2"),
           *bullets([
               "<b>NSE delivery % and futures positioning</b> (delivery %, its z-score and trend; open-interest "
               "change; price-OI build-up; futures basis): slightly worse than without them.",
               "<b>12 formulaic price-volume alphas</b> (Kakushadze, '101 Formulaic Alphas'): a small, consistent "
               "gain at 1 month, within noise at 3 months. On watch, not adopted.",
               "<b>Stock-specific macro tailwinds (v10)</b>: each stock's sensitivity to copper, Brent, gold, "
               "USD/INR and the US 10-year yield times the commodity's recent move. Feature IC 0.00-0.01; "
               "size-neutral spread +2.18% vs +2.20% a quarter. Rejected.",
               "<b>Quality-value score</b> from NSE's own filings (earnings yield, margin change, profit growth, "
               "promoter change, ROE, cash backing as CFO / PAT; ranked within sector): IC +0.009 (t 0.6) alone; "
               "blended 25% it lowered the 3-month spread (+2.86% vs +3.04%). Rejected.",
               "<b>63-day + 126-day target blend</b>: +2.27% vs +2.20% a quarter in selection, but the after-tax "
               "plan fell to 19.8% from 20.0%. Rejected.",
           ]),
           P("Intraday tracker features", "h2"),
           P("13 features at each snapshot (sector-relative set, December 2026): for each stock, the return "
             "since the open, the last 30 and 5 minutes, the overnight gap, the previous day's and 5-session "
             "returns, the day's range and position in it, distance from VWAP and relative volume; against its "
             "sector, the return since the open and over 30 minutes minus the sector's move (replacing NIFTY's "
             "moves and the time of day); and conviction, (close - VWAP) / ATR x log relative volume. Each "
             "prediction is also tagged when the company filed that day (a flag, not an input).")]
    st.append(CondPageBreak(150 * mm))

    # 4 Predicted
    st += [P("4. What is predicted", "h1"),
           P("The basic question at every horizon is: <i>will this stock beat NIFTY over the next period?</i> "
             "The label is the stock's return minus NIFTY's over the same window. A probability of 60% means that, "
             "historically, stocks given that score beat NIFTY about 60% of the time."),
           table([
               ["Horizon", "Label", "Training refit", "Notes"],
               ["Intraday (tracker)", "Beat NIFTY in the next 60 minutes, and by the close", "Each morning, last "
                "500 sessions (half-life 120)", "Snapshots every 30 minutes, 09:45-14:45"],
               ["Next session", "Open-to-close of the next day vs NIFTY", "Monthly", "Uses the NIFTY index "
                "for opens (NIFTYBEES opens had errors)"],
               ["1 day", "Close-to-close, next day", "Monthly", ""],
               ["1 week", "5 trading days", "Monthly", ""],
               ["1 month", "21 trading days", "Quarterly", "Trees + Ridge blend"],
               ["3 months", "63 trading days", "Quarterly", "v3 engine: sector-neutral, volatility-scaled target"],
               ["1 year", "252 trading days", "Half-yearly", ""],
           ], [27 * mm, 48 * mm, 30 * mm, cw - 105 * mm]),
           Spacer(1, 8),
           P("The 3-month target", "h2"),
           P("The v3 engine predicts a cleaner target: the stock's return minus its <b>sector's</b> median return, "
             "divided by its own recent volatility over the horizon. This takes out sector swings (the whole "
             "banking sector rallying) and stops a few very volatile stocks from dominating the fit.")]

    # 5 Training
    st += [CondPageBreak(120 * mm), P("5. How models are trained and tested", "h1"),
           figure(fig_walkforward(), "Figure 2. Walk-forward with a purge gap. Each model is trained only on the past, "
                  "then predicts a period it has never seen."),
           figure(fig_daily_pipeline(), "Figure 3. The daily forecast pipeline, from prices to a call.")]
    st += [P("Models", "h2"),
           table([
               ["Model", "What it is", "Where used"],
               ["Boosted trees", "Gradient-boosted decision trees (scikit-learn), shallow, regularised",
                "Next session, 1 day, 1 week, 1 year"],
               ["Ridge / logistic", "Regularised linear models on standardised ranked features",
                "Baseline; 3-month engine"],
               ["Blend", "Trees and Ridge combined as within-date ranks, 50/50", "1 month"],
               ["Residual Ridge (v3)", "Ridge on the sector-neutral, volatility-scaled target, size-neutral features",
                "3-month engine and the plan"],
               ["LightGBM (tested)", "Huber loss and LambdaRank ranking objective", "Not adopted: re-learns the "
                "small-cap tilt"],
           ], [32 * mm, 85 * mm, cw - 117 * mm]),
           P("From score to probability and confidence", "h2"),
           P("Raw scores are mapped to probabilities with isotonic calibration, fitted on earlier years only. "
             "Confidence is measured against the horizon's base rate, the share of stocks that beat NIFTY "
             "historically:"),
           *bullets([
               "<b>BUY High</b> ≥ 10 points above the base rate; <b>Medium</b> ≥ 5; <b>Low</b> ≥ 2.",
               "AVOID mirrors these below the base rate; anything between is <b>NEUTRAL</b>.",
           ]),
           P("When a horizon is allowed to make calls (PROVEN)", "h2"),
           *bullets([
               "Rank correlation between score and outcome (IC) has a t-statistic of at least 2, and is positive in "
               "both halves of the history.",
               "Stocks called BUY beat NIFTY net of trading costs with t ≥ 2, <b>and</b> beat the average stock "
               "with t ≥ 2 (so a rising market alone cannot pass).",
               "AVOID calls are proven separately.",
               "Audit gates can still switch a horizon off when its edge comes from size or survivorship.",
           ]),
           P("Guard rails on calls", "h2"),
           *bullets(["Low-confidence BUYs are shown as HOLD (conviction floor).",
                     "With fewer than 4 BUYs, none takes more than 25% of the BUY money; the rest stays in the "
                     "index fund (breadth limit).",
                     "No sector takes more than 35%."])]
    st.append(CondPageBreak(90 * mm))

    # 6 Status
    st += [P("6. Status of each horizon (December 2026)", "h1"),
           table([
               ["Horizon", "Status", "Why"],
               ["Intraday setups (ORB / VWAP)", "No edge", "5 years, 60,477 setups: about −0.11% per trade after "
                "costs"],
               ["Intraday tracker", "Tracking only", "Real but small signal: the adopted sector-relative set has IC "
                "+0.048 (t 9.0) over 250 sessions and a top-vs-bottom spread of +0.08% a day, below the ~0.15% "
                "cost of a round trip"],
               ["Next session", "AVOID calls only", "The AVOID side passed its tests; BUY did not"],
               ["1 day, 1 week", "No calls", "Not significant"],
               ["1 month", "Gated (probation)", "Edge did not clear a 0.40% round trip after survivorship"],
               ["3 months (forecast command)", "Gated", "Old engine's edge was a small-cap tilt"],
               ["3 months (v3 plan)", "Research only", "On today's list: +2.2% a quarter vs the average stock (t 5.4). "
                "On the point-in-time universe: IC 0.033, and 0.012 since 2020; the plan made 11.5% after tax vs "
                "20.9% for a Momentum 30 replica, with dividends (section 11)"],
               ["1 year", "Gated", "Edge came from size, mostly survivorship"],
           ], [38 * mm, 32 * mm, cw - 70 * mm]),
           Spacer(1, 6),
           P("'Gated' means the horizon is still computed and recorded, so its live record keeps growing, but it "
             "shows NEUTRAL instead of BUY / AVOID.", "small"), PageBreak()]

    # 7 plan
    st += [P("7. The 3-month engine and the portfolio plan", "h1"),
           P("The engine was rebuilt in steps, each tested on its own. The column that matters is the size-neutral "
             "one: returns after removing the model's lean toward small stocks."),
           table([
               ["Step", "Change", "Top fifth vs average stock, per quarter", "Size-neutral (t)"],
               ["v0", "74 large caps, Ridge (old engine)", "+1.90%", "+0.44% (1.0)"],
               ["v1", "183 liquid stocks", "+3.23%", "+0.92% (1.9)"],
               ["v2", "+ sector-neutral, volatility-scaled target", "+3.91%", "+1.33% (2.6)"],
               ["v3", "+ size and beta removed from features", "+2.20%", "+2.20% (5.4)"],
               ["v4-v9", "pruning, NSE data, alphas, LightGBM, blends", "+1.8% to +2.4%", "none better than v3"],
           ], [14 * mm, 70 * mm, 50 * mm, cw - 134 * mm]),
           Spacer(1, 6),
           figure(fig_plan(), "Figure 4. How the 3-month plan turns scores into weights. The optimiser trades off "
                  "expected return, risk relative to an equal-weight basket, and the cost of changing last time's "
                  "holdings."),
           P("Backtest 2013-2026 on today's stock list, apples to apples (section 11 shows the same plan on NSE's "
             "point-in-time universe, where most of this edge disappears):"),
           *bullets([
               "every strategy pays 0.20% a side and Indian capital-gains tax by financial year (short-term 15%, "
               "then 20% from July 2024; long-term 10% from April 2018, then 12.5%), and is sold at the end so "
               "unrealised gains are taxed too;",
               "funds bought once pay long-term tax on the whole gain at the sale, plus their expense ratio.",
           ]),
           table([
               ["Strategy", "Before tax", "After tax", "Sharpe", "Max drawdown", "Turnover a year"],
               ["Top 15, capped (old plan)", "19.7%", "16.5%", "0.94", "−42.5%", "5.8x"],
               ["Optimiser", "20.6%", "18.7%", "1.07", "−38.6%", "1.4x"],
               ["Optimiser + tax-aware selling + crash guard (current plan)", "19.5%", "18.3%", "1.04", "−36.7%",
                "1.3x"],
               ["Equal-weight top 100, same costs and tax", "17.8%", "16.4%", "1.00", "−39.3%", "0.9x"],
               ["NIFTY 200 Momentum 30 fund (replica, same stocks)", "23.1%", "22.0%", "1.14", "−37.4%", ""],
               ["NIFTYBEES", "12.3%", "11.5%", "0.88", "−36.3%", ""],
           ], [74 * mm, 20 * mm, 18 * mm, 15 * mm, 22 * mm, cw - 149 * mm]),
           P("With the optimiser's alpha scaled to its 20-day horizon (December 2026 fix). On today's list the "
             "plan beats an equal-weight basket by about 1.9 points a year after tax, and a momentum index fund "
             "built the same way did better. The real Momentum 30 ETF (since September 2022) made 10.3% after tax, "
             "against 18.2% for the plan; that window is short and the plan's figure carries survivorship. On NSE's "
             "point-in-time universe (delisted stocks and dividends included, 2018-2026) the plan made 11.5% a year after tax, "
             "not the 17.9% it shows on today's list over the same years, below NIFTYBEES (11.3%); a Momentum 30 "
             "replica made 20.9% (section 11).", "small"),
           P("Account size", "h2"),
           P("With whole shares, a ₹15.93 depository charge per stock sold, and only stocks priced under 5% of the "
             "account: ₹1 lakh loses about 1.2 points a year after tax, ₹3 lakh about 0.4, ₹10 lakh almost nothing. "
             "A 15-stock version matches the full plan from ₹3 lakh.")]
    st.append(CondPageBreak(150 * mm))

    # 8 sheet
    st += [P("8. The rebalance sheet", "h1"),
           P("The plan's output is one page that answers three questions in order. Is the data good enough to act "
             "on? Is this a normal market? What exactly should be bought and sold, in whole shares, against what "
             "you already hold?"),
           figure(fig_sheet(), "Figure 7. How plan_latest.md is built. Any failed data or model check pauses the "
                  "sheet; the crash-risk state halves the sleeve."),
           *bullets([
               "<b>Tiers, not probabilities.</b> Each stock shows its decile among the 100 most traded (10 = best) "
               "and a size-neutral z-score, because raw probabilities suggest false precision.",
               "<b>Drivers by feature group</b> (momentum, volatility, reversal...), since correlated features "
               "get offsetting weights in Ridge and single features would mislead.",
               "<b>Tax lots.</b> holdings.json can hold several lots per stock; sales are first-in, first-out and "
               "each lot keeps its own date. Tax estimates are marginal to the year so far (realised results in "
               "holdings.json), with the ₹1.25 lakh long-term exemption, loss set-off and 4% cess.",
               "<b>Tax cliffs and harvesting.</b> A profitable lot held 300-364 days is flagged with the days "
               "left to the 12.5% rate, and the optimiser charges extra for selling it. When gains have been "
               "realised, the sheet suggests selling and buying back short-term losers; from January, it "
               "suggests using any unused long-term exemption.",
               "<b>Crash-risk state.</b> Half size applies at the next rebalance. Trimming the day the state "
               "starts was tested and did worse (19.3% vs 20.0% after tax, before the alpha fix), because the state "
               "flickers.",
               "<b>holdings.json</b> is the single source of truth for what you own. Update it after trading; the "
               "live scorecard tracks its value against NIFTYBEES, the Momentum 30 ETF and an equal-weight "
               "basket.",
           ])]
    st.append(CondPageBreak(120 * mm))

    # 9 news
    st += [P("9. Company news", "h1"),
           P("News is kept out of the 3-month model's features. Price data is dense across 13 years; filings are "
             "sparse and decay in days, and mixing them would dilute the model. Instead, two lanes:"),
           figure(fig_news(), "Figure 8. Company news: a live risk gate now, a forward-only test of news "
                  "features later."),
           P("Rules were tightened after reading samples. The first version matched routine filings: debt-security "
             "suspensions, foreign delistings, borrowers' insolvencies, standard litigation disclosures. All 102,000 "
             "stored filings were reclassified, and each class was then tested from the first trade a 20:15 plan "
             "run could make:"),
           table([
               ["Class (2023-2026)", "Events", "Already gone", "5 days after first possible trade",
                "Share < −5% (control)", "Rule in plan"],
               ["HARD_VETO: auditor resignation, SEBI order, fraud, default, raid, pledge invocation", "37",
                "−1.40% (t −1.8)", "+0.5% (t 0.6)", "13.5% (6.5%)", "No adding; review the filing. No forced sale"],
               ["CATALYST_NEG: warning letter, plant shutdown, downgrade, order cancellation", "22", "−0.41%",
                "−0.2% (t −0.5)", "0% (5.5%)", "Flag only"],
               ["CATALYST_POS: order wins, approvals, upgrades", "382", "+0.59% (t 6.0)", "−0.04% (t −0.2)", "8.4% (6.5%)", "Flag only"],
               ["EARNINGS", "4,767", "+0.08%", "−0.1% (t −1.5)", "11.5% (7.4%)", "Flag only"],
           ], [55 * mm, 16 * mm, 22 * mm, 26 * mm, 24 * mm, cw - 143 * mm]),
           P("The damage from a filing happens before the system could trade, and there is no drift after it to "
             "avoid. A veto still marks a fatter short-term left tail (about 5 events), so it stops new buying and "
             "asks for a human read.", "small"),
           P("Bulk and block deals", "h2"),
           *bullets([
               "History since 2016 and the daily snapshot. Each client is classed as institution, promoter, "
               "prop or HFT desk, or other; a client buying and selling the same day is a round trip and dropped.",
               "Sizes are in traded units: raw quantity × raw price, over the share count reported at the time × "
               "the raw close. Splits and bonuses after the deal cannot shrink it.",
               "Tested: a net institutional or promoter sale of at least 0.5% of market cap in 10 sessions, at "
               "least 1% below the previous close (38 events since 2016). No weakness after the first possible "
               "trade (+0.5% at 5 days, t 0.5); a wider tail in both directions (15.8% vs 8.3% fell over 5%, "
               "p 0.09). So it is a flag, not a cap. The JSON history stops at 70 rows; the CSV form is complete.",
           ]),
           P("Details and the step-by-step plan: docs/NEWS.md.", "small"),
           CondPageBreak(110 * mm),
           P("The language-model reading (adopted December 2026)", "h2"),
           Table([[shot("news-llm.jpg", 52 * mm),
                   [P("About a third of filings match no rule (OTHER), or match one with no clear direction. At 20:05 "
                      "these go to Gemini 3.5 Flash-Lite through Google's API, with the classes and their meanings; it "
                      "returns a class and a one-line reason for each. Duplicates are sent once: the same filing "
                      "from two feeds, NSE's companion '-XBRL' copy, or the same text under another category."),
                    *bullets([
                        "<b>HARD_VETO from the model blocks adding</b> to that stock for 10 sessions, exactly like a "
                        "rule-based veto: the optimiser caps it at the weight already held. It never forces a sale, "
                        "and the sheet asks for a human read.",
                        "CATALYST_NEG from the model is a flag on the sheet; the other classes are shown on the "
                        "website's News page.",
                        "<b>Fail-open:</b> with no key, a timeout or an answer outside the classes, the rules' result "
                        "stands and the plan runs as before.",
                        "Scored forward: news-study runs the same event study on the model's labels as on the "
                        "rules', from the first trade the plan could make. The model's veto stays only if its "
                        "record holds up.",
                        "Never used: inside v3's features, the optimiser's numbers, or the intraday snapshots.",
                    ]),
                    P("First run (9 Dec 2026): 60 ambiguous filings, 32 read as routine (investor meets, bond "
                      "certificates, ESOP allotments), 27 as material (fund-raising, disposals, acquisitions), one as "
                      "a positive catalyst, no vetoes.", "small")]]],
                 colWidths=[56 * mm, cw - 56 * mm],
                 style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)])),
           Spacer(1, 4),
           P("Two other uses, same rules (fail-open, never a model input): a plain-English brief of the "
             "rebalance sheet, built from labelled, pre-formatted facts and dropped if it shows any number not in "
             "the sheet; and a contract-note reader for sync-trades, which keeps a trade only if its price appears "
             "in the note.", "small"),
           *shot("plan-brief.jpg", cw, "The brief on the website's Today page, under the paper orders (9 Dec 2026).")]
    st.append(PageBreak())

    # 10 intraday
    st += [P("10. Intraday: setups and the live tracker", "h1"),
           P("10.1 Setup model (research only; no longer scanned live)", "h2"),
           figure(fig_setups(), "Figure 9. The intraday setup pipeline, following a classic 'stocks in play' "
                  "blueprint with triple-barrier exits and meta-labelling."),
           P("10.2 The live tracker", "h2"),
           P("The tracker asks a narrower question than a trading system: at each half hour, which stocks are more "
             "likely than the average stock to beat NIFTY, in the next hour and by the close? It records every "
             "prediction and scores it against what happened."),
           figure(fig_tracker(), "Figure 10. One trading day of the intraday tracker.")]
    st += [P("How it is scored", "h2"),
           *bullets([
               "<b>Right vs the average stock</b>: a stock predicted in the top tier should beat the average stock "
               "(not NIFTY), so a broad rally cannot make every call look right.",
               "<b>Rank correlation (IC)</b> between predicted probability and the actual move, per snapshot.",
               "<b>Top fifth minus bottom fifth</b>: the spread a long-short trader would capture before costs.",
               "Only snapshots up to 15:00 count as tradable; later ones have no time to act.",
               "The multi-day report gives daily t-statistics and slices by market regime (trend or reversal days) "
               "and by relative volume.",
           ]),
           CondPageBreak(70 * mm),
           P("10.3 Upstox and Fyers", "h2"),
           *bullets([
               "<b>Live snapshots read Upstox only</b> (seconds), so a 09:46 prediction is not delayed by Fyers' "
               "four-minute pacing. Fyers is used live only if Upstox fails or misses over 10% of stocks.",
               "<b>After the close</b> both feeds are compared bar by bar; Fyers fills any gap and closes that "
               "differ by over 0.2% are logged. On 8 December 2026 they agreed on 14,061 bars, with 10 "
               "differences and a median difference of zero.",
               "<b>Corporate actions.</b> Broker bars are not adjusted for splits, bonuses or demergers. Each "
               "session's last bar is compared with Yahoo's adjusted close, and wherever that ratio steps by more "
               "than 4%, the earlier bars are rescaled.",
               "<b>Plan timing.</b> Each snapshot checks the sheet's pending orders. A stock that opened more than "
               "1.5 ATR up gets a capped limit at the previous close + 0.5 ATR (it fills only if the gap fades). A "
               "stock that rallied intraday to more than 1.5 ATR above VWAP with an intraday rank of 5 or lower is "
               "marked 'wait for the afternoon'; with a strong rank, 'buy half now, half later'. Pending sells and trims "
               "get the mirror rule: a weak intraday rank or a pop of more than 1 ATR above VWAP says 'sell this "
               "morning'; a strong rank says 'sell in the afternoon (13:46-14:46)'.",
               "<b>Completed bars only.</b> A 09:46 run drops the half-formed 09:45 bar before it reaches features, "
               "labels or the bar store.",
               "<b>Filings.</b> Each snapshot row records whether the stock has a fresh material filing, so "
               "news-driven moves can be separated from the rest.",
           ]),
           P("Training window and features", "h2"),
           table([
               ["250 sessions, Dec 2025 - Dec 2026", "IC (t)", "Top fifth − bottom fifth (t)", "Status"],
               ["120 sessions of training (old)", "+0.037 (6.9)", "t 4.2", ""],
               ["500 sessions, half-life 120", "+0.041 (6.9)", "t 4.8", "Adopted"],
               ["+ sector-relative moves + VWAP × volume conviction, no NIFTY-level inputs", "+0.048 (9.0)", "t 5.9",
                "Adopted"],
               ["NIFTY-level inputs simply dropped (120 sessions)", "+0.035 (6.9)", "t 4.0", "Not better"],
           ], [80 * mm, 24 * mm, 36 * mm, cw - 140 * mm]),
           figure(fig_fyers_login(), "Figure 11. The daily Fyers login, kept out of chat and code.")]
    st.append(CondPageBreak(110 * mm))

    # 11 robustness
    st += [P("11. Is the edge real?", "h1"),
           P("Several independent checks were run on the 3-month engine and the plan."),
           table([
               ["Check", "Result", "Meaning"],
               ["Alpha after India market, size, value and momentum factors (IIM Ahmedabad)",
                "+1.6% a year, t 0.7", "Not significant. Most of the active return is momentum exposure "
                "(beta 0.23, t 11.8)."],
               ["Against plain 12-1 momentum on the same stocks", "Active Sharpe 0.63 vs 0.33",
                "The model is a better momentum strategy; what it adds beyond momentum (+3.3% a year, t 1.4) is "
                "unproven."],
               ["Survivorship in today's stock list", "+6.8% a year (t 4.5)", "Holding today's 100 most liquid "
                "stocks shows this much 'alpha' against survivorship-free factors. Every backtest on today's list "
                "is flattered by about this much."],
               ["Probability of backtest overfitting, model variants", "62%", "Choosing between variants by "
                "backtest is no better than chance, although almost all of them make money."],
               ["Same, portfolio constructions", "26%", "Choosing by backtest carries some information."],
               ["Deflated Sharpe ratio (46 to 200 trials)", "60-74% (model), 55-70% (plan)",
                "Positive, but short of the 95% bar once the number of things tried is counted."],
           ], [52 * mm, 34 * mm, cw - 86 * mm]),
           CondPageBreak(95 * mm),
           P("Round 3: gaps closed", "h2"),
           table([
               ["Addition", "Test", "Result", "Status"],
               ["Stock-specific macro tailwinds (copper, Brent, gold, USD/INR, US 10y)", "v10 walk-forward, 3m and 1m",
                "Size-neutral +2.18% vs +2.20% (3m); feature IC 0.00-0.01, t ≤ 1", "Rejected"],
               ["Company filings gate", "Event study from the first possible trade", "No drift after any class",
                "Veto blocks adding; rest flags"],
               ["Institutional block-sale overhang (58,775 deal rows since 2016)", "Event study, raw units, "
                "from the first possible trade", "38 events: +0.5% after 5 days (t 0.5); tail 15.8% vs 8.3% "
                "(p 0.09)", "Flag only"],
               ["Quality-value score from NSE filings (earnings yield, margin change, profit growth, promoter "
                "change, ROE, cash backing; ranked within sector)", "0.75 v3 + 0.25 quality, 3m and 1m, 2019-2026",
                "Alone IC +0.009 (t 0.6); blend +2.86% vs +3.04% (3m); no help in crashes; no sector tilt",
                "Rejected"],
               ["Point-in-time universe (bhavcopy since 2013)", "Today's list vs each year's top 100",
                "18-43% of each year's top 100 missing from today's list", "Re-run below"],
               ["Intraday sector-relative + VWAP × volume features", "Tracker walk-forward, 250 sessions",
                "IC +0.048 (t 9.0) vs +0.041 (t 6.9); top-bottom t 5.9 vs 4.8", "Adopted (still below the cost floor)"],
               ["63-day + 126-day target blend", "Selection and the after-tax plan",
                "+2.27% vs +2.20% a quarter; plan 19.8% vs 20.0% after tax (before the alpha fix)", "Rejected"],
               ["Immediate crash-risk trim", "The plan as run, 2013-2026", "19.3% vs 20.0% after tax (before the alpha fix); deeper "
                "drawdown", "Rejected"],
           ], [52 * mm, 34 * mm, 50 * mm, cw - 136 * mm]),
           CondPageBreak(120 * mm),
           P("Round 4: the point-in-time re-run", "h2"),
           P("v3 and the plan were re-run on NSE's own daily bhavcopy: on each date the 200 stocks with the highest "
             "traded value, 1,038 companies in all, 148 of which later stopped trading. Split re-issues (a split "
             "changes the ISIN) are chained into one company, bonus days NSE did not adjust are corrected, a "
             "delisted stock exits at its last traded price, and sectors come from NSE's industry codes (else "
             "'Unclassified'). Prices are checked against Yahoo for the current stocks; they are price-only, which "
             "understates every point-in-time row by about 1% a year."),
           table([
               ["3-month selection, out of sample (2018-2026)", "IC (t)", "Top fifth vs average (t)"],
               ["Point-in-time universe", "+0.033 (1.8)", "+0.70% (1.5)"],
               ["Point-in-time universe, 2020 onward", "+0.012 (0.7)", "+0.32% (0.7)"],
               ["Same predictions, only stocks in today's list", "+0.029 (1.5)", "+1.11% (2.3)"],
               ["Control: today's list, also trained only from 2013", "+0.067 (3.3)", "+2.97% (5.7)"],
               ["Published v3 (today's list, trained from 2006)", "+0.069 (3.4)", "+2.97% (5.5)"],
           ], [92 * mm, 30 * mm, cw - 122 * mm]),
           Spacer(1, 6),
           table([
               ["2018-03 to 2026-12, 0.20% a side (price only)", "Before tax", "After tax", "Sharpe", "Max drawdown"],
               ["The plan, point-in-time universe", "11.2%", "10.1%", "0.62", "−45.8%"],
               ["Equal-weight 100 most traded, point-in-time", "10.2%", "9.1%", "0.59", "−49.4%"],
               ["Momentum 30 replica, point-in-time universe", "21.9%", "20.4%", "0.98", "−37.5%"],
               ["NIFTYBEES", "12.4%", "11.3%", "0.86", "−36.3%"],
               ["The plan on today's list, same window", "19.7%", "17.9%", "1.00", "−38.0%"],
           ], [80 * mm, 22 * mm, 22 * mm, 18 * mm, cw - 142 * mm]),
           Spacer(1, 6),
           P("What this adds up to: most of the 3-month engine's edge was survivorship. The control rules out "
             "the shorter history; trained on the stocks that really were liquid at the time, v3's signal is weak "
             "and, since 2020, indistinguishable from zero. What it learned from today's list ('stocks that fell "
             "tend to come back') is true of survivors, not of the market. The momentum factor itself survives: a "
             "Momentum 30 replica earns the same on both universes. So a low-cost NIFTY 200 Momentum 30 fund is "
             "the default; the plan stays a research tool, and any new model is developed and judged on the "
             "point-in-time panel (pit-backtest)."),
           P("Also in round 4: sell and trim timing in the tracker; a liquidity-scaled market-impact term in the "
             "optimiser (tested: no effect below ₹5 crore, slightly worse at ₹50 crore, so off); sync-trades for "
             "broker tradebooks; and Gemini as a fail-open reader of ambiguous filings, whose veto blocks adding "
             "like the rules' (section 9), plus a brief of the sheet and a contract-note reader.", "small"),
           CondPageBreak(150 * mm),
           P("Round 5: why v3 failed there, and what to build instead", "h2"),
           P("Each feature's rank correlation with the 3-month excess return, 2014-2026 (t adjusted for "
             "overlapping windows), on the point-in-time universe and on today's list:"),
           table([
               ["Feature", "Point-in-time", "Today's list"],
               ["12-1 / 6-1 momentum", "+0.047 / +0.039", "+0.056 / +0.047"],
               ["52-week-high proximity", "+0.061 (t 2.2)", "+0.030 (t 1.2)"],
               ["1-month and 5-day return (reversal)", "+0.013 / +0.008", "+0.008 / −0.001"],
               ["Idiosyncratic volatility", "−0.066 (t −2.2)", "+0.030 (t 1.1)"],
               ["Max drawdown, 1 year (higher = shallower)", "+0.071 (t 2.1)", "+0.025 (t 0.8)"],
               ["Size (traded value)", "−0.010 (t −0.7)", "−0.097 (t −5.9)"],
           ], [80 * mm, 40 * mm, cw - 120 * mm]),
           P("Reversal was not the problem: it is near zero on both. What flips is risk and size. On today's list "
             "small, volatile, beaten-down stocks look good because they are the ones that came back; on the real "
             "universe low idiosyncratic volatility, shallow drawdowns and nearness to the 52-week high win.",
             "small"),
           table([
               ["On the point-in-time panel, 2018-2026", "IC (t)", "Since 2020", "After tax"],
               ["v3 as published", "+0.033 (1.8)", "+0.012", "10.1%"],
               ["v3 without the reversal features", "+0.033 (1.8)", "+0.012", "10.1%"],
               ["v3 with no sector median in the target", "+0.034 (1.9)", "+0.013", "10.8%"],
               ["Trend + low-volatility Ridge", "+0.041 (1.5)", "+0.013", "10.7%"],
               ["Trend + low-volatility score, no model", "+0.069 (2.7)", "+0.032", "12.8%"],
               ["Momentum 30 replica + 52-week-high tilt (fund)", "", "", "20.6%"],
               ["Momentum 30 replica (fund)", "", "", "20.4%"],
               ["Momentum 30 replica, run yourself (taxed each rebalance)", "", "", "19.7%"],
           ], [90 * mm, 26 * mm, 22 * mm, cw - 138 * mm]),
           Spacer(1, 4),
           P("A plain score of momentum, 52-week-high proximity and low idiosyncratic volatility doubles the IC of "
             "every Ridge variant, but the optimiser, which stays close to an equal-weight basket of the 100 most "
             "traded stocks (9.1%), still turns it into 12.8%. Added to the Momentum 30 construction, the same "
             "signals raise the Sharpe ratio slightly and the return not at all. Nothing passes the gate; the "
             "Momentum 30 fund stays the default, and holding the fund beats running its holdings yourself by "
             "about 0.7 points a year after tax.", "small"),
           *bullets([
               "<b>Optimiser units fixed.</b> The IC is for 63 days but the risk is per 20-day rebalance, so alpha "
               "was 1.78x too large (as if gamma were 5.6, not 10). Scaled by √(20/63): 10.1% after tax and 1.3x "
               "turnover on the point-in-time panel, against 10.7% and 1.8x; the same conclusion. All plan figures in "
               "this guide now use the fix.",
               "<b>Construction is not the whole gap.</b> The trend score through three constructions, after "
               "tax: the optimiser as run 12.8% (it held about 65 names close to the equal-weight basket); the "
               "optimiser on total risk instead of risk against that basket 10.3% (drawdown −30.7% instead of "
               "−44.5%, but a low-volatility tilt that gave up return); a rank buffer (top 20, kept while in the "
               "top 35, sectors at most 35%) 13.9%. All far below the Momentum 30 replica's 20.4%.",
               "<b>Delisting haircut.</b> 23 members stopped trading in distress (DHFL, Jet Airways, Future Retail, "
               "HDIL, Lakshmi Vilas Bank and others; share-swap bank mergers excluded). Valuing them 30% or 50% "
               "below their last trade changes nothing: no strategy held one when it stopped trading.",
               "<b>Quality as a junk gate</b>: see round 6.",
           ]),
           CondPageBreak(160 * mm),
           P("Round 6: total returns, constructions, the replica's recipe", "h2"),
           P("Point-in-time prices now include NSE's dividends on their ex-dates (17,828 dividends since 2013; the "
             "median gap to Yahoo's total-return prices for current stocks is now 0.0% a year, from 0.9%), and "
             "sectors fall back to NSE's company names (unclassified members 6-14%, from about 20%). The headline "
             "results, re-run on that basis:"),
           table([
               ["2018-03 to 2026-12, total return", "Before tax", "After tax", "Sharpe", "Max drawdown"],
               ["The plan, point-in-time universe", "12.7%", "11.5%", "0.69", "−44.9%"],
               ["Equal-weight 100 most traded", "11.7%", "10.4%", "0.66", "−48.0%"],
               ["Momentum 30 replica (fund)", "22.4%", "20.9%", "1.01", "−37.7%"],
               ["NIFTYBEES", "12.4%", "11.3%", "0.86", "−36.3%"],
           ], [80 * mm, 22 * mm, 22 * mm, 18 * mm, cw - 142 * mm]),
           Spacer(1, 4),
           table([
               ["Test (price only unless stated)", "After tax", "Max drawdown", "Verdict"],
               ["Trend score, enter top 20 / exit below 40, monthly", "12.7%", "−38.0%", "Below the fund"],
               ["Same, twice a year", "11.6%", "−35.0%", "Below the fund"],
               ["Optimiser on total risk, 25 largest weights", "10.6%", "−30.4%", "Below the fund"],
               ["70% Momentum 30 fund + 30% trend sleeve", "18.5%", "−37.5%", "Worse than the fund alone"],
               ["Replica, weighted by score only / 20 names / 50 names", "21.8% / 23.2% / 15.8%", "", "Concentrated momentum is the engine"],
               ["Quality junk gate on the replica, from 2021 (bottom 15%)", "17.8% vs 16.5%", "−32.2% vs −35.3%", "On watch: small gain, unproven, not usable with an ETF"],
           ], [72 * mm, 32 * mm, 28 * mm, cw - 132 * mm]),
           Spacer(1, 4),
           *bullets([
               "<b>The replica's recipe.</b> Its return survives changing the weights, the skip month, the "
               "volatility scaling and the rebalance frequency (19.5-21.8%); it comes from concentrated, plain 6- "
               "and 12-month momentum. The trend + low-volatility score dilutes exactly that, which is why no "
               "construction of it gets close.",
               "<b>Quality gate.</b> Members without filings stay eligible (84 of the 500 companies collected have "
               "no XBRL at all); treating them as junk removed most of the early universe and cut the return to "
               "14%: survivorship again.",
               "<b>Intraday, 250 sessions.</b> The 9 December time-of-day pattern does not hold: the bottom tier "
               "lags most in the morning (t −4.6 at 09:45), so 'sell weak names early' stays. Stocks at 2x their "
               "usual volume double the spread (+0.146%, t 3.2), still below two round trips. Holding overnight "
               "adds only the next session's drift and costs more (delivery charges).",
               "<b>Operations.</b> Gemini logs order size as a share of market cap and guidance direction for the "
               "forward news test; sync-trades measures every fill against the sheet it followed, shown on the "
               "System page; Fyers is optional (the 15:50 cross-check is skipped without a login).",
           ]),
           CondPageBreak(120 * mm),
           P("Round 7: fund allocation and a quality gate", "h2"),
           table([
               ["Taxed account, 2018-2026 (point-in-time, total return)", "After tax", "Sharpe", "Max drawdown"],
               ["Hold the Momentum 30 fund", "21.0%", "1.01", "−37.7%"],
               ["Switch to low-vol 30 while NIFTY is below its 200-day average (month-end)", "21.2%", "1.17", "−29.7%"],
               ["Same, 100 / 150 / 250-day average", "21.2 / 21.7 / 19.9%", "1.21 / 1.21 / 1.06", "−29.7 / −29.7 / −32.0%"],
               ["Switch to arbitrage / liquid instead (200-day)", "18.0%", "1.14", "−25.1%"],
               ["Switch on the crash state (vol + trend) to low-vol 30", "19.3%", "1.02", "−35.0%"],
           ], [92 * mm, 28 * mm, 26 * mm, cw - 146 * mm]),
           Spacer(1, 4),
           table([
               ["Run yourself, taxed, from 2021-06 (fund held: 17.2%)", "No gate", "Bottom 15% quality out", "Bottom 20% out"],
               ["15 names", "12.3%", "13.7%", "13.8%"],
               ["20 names", "16.8%", "20.7%", "21.0%"],
               ["25 names", "16.8%", "16.9%", "17.4%"],
               ["30 names", "15.8%", "17.6%", "17.9%"],
           ], [72 * mm, 28 * mm, 40 * mm, cw - 140 * mm]),
           Spacer(1, 4),
           *bullets([
               "<b>Trend switch to low volatility:</b> the same return as holding the fund with a higher Sharpe "
               "ratio and a drawdown 8 points shallower, stable across 100-200 days. The crash-state switch loses "
               "(it fires after the fall). Caveats: a replica low-volatility sleeve, the best of nine combinations, "
               "about eight switches each way. Kept as a paper record: the 20:15 sheet logs the month-end signal.",
               "<b>Quality gate:</b> helps at every size (0.7-4 points), so it looks real; the 20-name peak does "
               "not (15 names is far worse), so it is luck. The robust version beats holding the fund by under a "
               "point: not worth running yourself yet.",
               "<b>Production stays frozen until June 2027</b> so the execution log, the tracker and the Gemini "
               "facts build a clean forward record.",
           ])]
    st.append(PageBreak())

    # 12 infra
    st += [P("12. Infrastructure and daily schedule", "h1"),
           figure(fig_infra(), "Figure 12. Where the system runs and how code, secrets and data move."),
           table([
               ["Time (IST)", "Job", "What happens"],
               ["08:00-14:59, every minute", "fyers-auto", "Picks up today's Fyers login from SSM if you saved one"],
               ["09:05", "track-train", "Trains the intraday tracker on the last 500 sessions (recent ones count "
                "more)"],
               ["09:00-15:45, every 15 min; 16:05-21:05 hourly", "news", "NSE filings into the news ledger"],
               ["09:46, 10:16 ... 14:46", "track-snapshot", "Upstox bars (Fyers as fallback), predictions recorded"],
               ["15:45", "collect", "Adds the day's 5-minute bars to the store"],
               ["15:50", "track-report", "Upstox vs Fyers cross-check; predicted vs actual, today and all days"],
               ["18:30", "picks", "Daily-horizon calls for the 74 large caps"],
               ["20:05", "news-report", "Material filings; Gemini reads the ambiguous ones; forward-logged news "
                "features"],
               ["20:15", "plan", "The rebalance sheet (after NSE publishes the bhavcopy)"],
               ["20:40 daily", "web", "Refreshes the website's plan, universe, filings and tracker data"],
               ["16:00-23:30, every 30 min", "sync-trades", "Applies any new tradebook dropped in the S3 trades/ "
                "folder to holdings.json, then refreshes the website"],
               ["Saturday 10:00", "review", "Look-back: what each horizon said a month ago vs what happened"],
               ["First Saturday", "forecast-test, intraday-test, audit", "Full re-tests of every horizon"],
               ["Sunday 09:00", "update", "Pulls the latest code bundle from S3"],
               ["23:30 daily", "backup", "Bar store and outputs to S3"],
           ], [38 * mm, 42 * mm, cw - 80 * mm]),
           Spacer(1, 6),
           P("Secrets", "h2"),
           *bullets(["Broker credentials are typed into AWS CloudShell with hidden input and stored encrypted in SSM "
                     "Parameter Store.",
                     "Each job reads only the secret it needs, at run time, and never writes it to disk or logs.",
                     "The Upstox token is a read-only analytics token, valid to December 2027. Upstox refuses "
                     "account-level requests from the server, so it cannot trade from there.",
                     "The Fyers login is optional: refresh it (Figure 11) when you want the 15:50 Upstox-vs-Fyers "
                     "cross-check or a backup feed; without it, snapshots and reports run on Upstox alone."])]
    st.append(PageBreak())

    # 13 website
    half = (cw - 8) / 2
    st += [P("13. The website", "h1"),
           P("Everything in this guide can be read in a browser, on the EC2 server, over HTTPS and behind a "
             "password. The address and the password are not printed here (this guide is public): read both in AWS "
             "CloudShell from SSM Parameter Store, where the setup saved them."),
           figure(fig_web(), "Figure 13. How the website gets its data. It is a read-only window on files the model "
                  "already wrote."),
           table([
               ["Page", "What it answers"],
               ["Today", "One status strip (mode, sheet, regime, guardrails, data checks; each opens its numbers). In "
                "research mode, the amber default: the default allocation is a Momentum 30 fund and the orders are "
                "paper. Then the account row, the paper orders with plain-English reasons ('Trend helps') and an "
                "Action column from the intraday tracker, the Gemini brief, the gate card, and the tradebook drop "
                "zone with recent imports."],
               ["Universe", "A screener of all 182 stocks: search, sector filter, one rank column, returns, in-plan "
                "marks; tier and z in the row detail."],
               ["Evidence", "Performance opens on the point-in-time universe (the plan, Momentum 30, NIFTYBEES, "
                "equal weight; growth, drawdowns, years); today's list is a toggle. Research: what is running, "
                "what was adopted, the rejected and flag-only experiments, the ladder and robustness checks."],
               ["Live signals", "Intraday: the tracker against the cost floor. News: one row per disclosure "
                "(repeats folded in), in-plan and actionable first, and the Gemini reading."],
               ["System", "Data freshness, the daily job timeline, the pipeline and each horizon's status."],
           ], [26 * mm, cw - 26 * mm]),
           Spacer(1, 6),
           P("How it was built", "h2"),
           *bullets([
               "Six agents planned and built it; a seventh simplified it in December 2026 (eight pages into five, "
               "research mode, the drop zone, plain-English labels, light theme by default).",
               "React and TypeScript with Recharts, light and dark themes, desktop and phone layouts, Indian "
               "number formats. Old page addresses redirect to the new ones.",
               "Checked before release: 98 unit tests, 42 screenshots, 82 accessibility runs with no violations, 81 "
               "resilience checks (each data file missing in turn), a keyboard and phone-size audit, bundle budgets.",
               "Tradebook drop zone: the site checks a CSV's columns in the browser, then sends it with one PUT to a "
               "fixed upload folder (same password, 2 MB, .csv or .pdf, PUT only: nothing can be listed or read "
               "back). The server applies it within 10 minutes and logs the result, which the page shows.",
               "Hosted on the same EC2 server: nginx with a Let's Encrypt certificate (renews itself), a password, "
               "rate limiting, security headers and compression. Ports 80 and 443 are open for it; plain HTTP "
               "redirects to HTTPS.",
               "fail2ban bans an address for an hour after 5 failed passwords or repeated rate-limit hits "
               "(jails nginx-http-auth, nginx-limit-req; sshd too). The address and the login name are kept in "
               "SSM, not in the code or this guide.",
               "Optional next layer: put the site behind Cloudflare (needs your own domain instead of the free "
               "wildcard-DNS name used now). Its proxy hides the server's address, and Cloudflare Access can replace the "
               "password with a one-time e-mail code. Then allow ports 80/443 only from Cloudflare's ranges.",
           ]),
           PageBreak(),
           P("What it looks like (live data, 9 December 2026)", "h2"),
           *shot("overview.jpg", cw, "Today: the status strip with research mode, the default allocation, the drop zone, "
                 "the account row and the paper orders with plain-English reasons and the Action column."),
           *shot("performance.jpg", cw, "Evidence opens on the point-in-time universe: the plan 11.5% a year after tax "
                 "against 20.9% for a Momentum 30 fund (dividends included); today's list is behind a toggle."),
           PageBreak(),
           Table([[shot("research.jpg", half), shot("news.jpg", half)],
                  [P("Evidence, Research: what is running, then adopted, then the rejected experiments.", "cap"),
                   P("Live signals, News: one row per disclosure, in-plan first, and the Gemini reading.", "cap")],
                  [shot("intraday.jpg", half), shot("universe.jpg", half)],
                  [P("Live signals, Intraday: the tracker's edge against the cost floor.", "cap"),
                   P("Universe: the 182-stock screener with one rank column.", "cap")],
                  [shot("system.jpg", half), ""],
                  [P("System: data freshness and the daily schedule.", "cap"), ""]],
                 colWidths=[half + 4, half + 4],
                 style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 4)])),
           Spacer(1, 4),
           Table([[shot("phone.jpg", 52 * mm),
                   [P("On a phone", "h2"),
                    P("Every page has a phone layout with a five-tab bottom bar. Tables become cards, and charts "
                      "keep their labels. The evening check (mode, orders, filings) fits on the first screen."),
                    P("The site's data refreshes every evening at 20:40 IST; the Performance and Research pages "
                      "change only when the research is re-run; imports appear within 10 minutes. The System page shows how fresh "
                      "each file is.",
                      "small")]]],
                 colWidths=[56 * mm, cw - 56 * mm],
                 style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)])),
           PageBreak()]

    # 14 commands
    st += [P("14. Commands", "h1"),
           P("Run from the quant/ folder as <font face='Mono'>python -m quantmodel &lt;command&gt;</font>. "
             "On the server, scheduled jobs run through <font face='Mono'>quantmodel-run &lt;job&gt;</font>."),
           table([
               ["Command", "What it does"],
               ["forecast-test --universe india", "Builds the out-of-sample record for every daily horizon (slow)"],
               ["predict RELIANCE.NS --universe india", "One stock, every horizon, with confidence and the reason"],
               ["picks --universe india", "Today's calls for all stocks, horizons that are proven only"],
               ["review --universe india", "What it said a month ago vs what happened"],
               ["audit --universe india", "The 74-stock audit checklist (docs/AUDIT.md)"],
               ["upgrade-run / upgrade-report", "The model-upgrade variants v0-v10 and their comparison"],
               ["web-export [--daily]", "Writes the website's data files (all seven, or only the daily ones)"],
               ["plan [--capital N] [--force]", "The rebalance sheet: status, orders against holdings.json, "
                "rationale, guardrails, scorecard"],
               ["sync-trades FILE [--cash N]", "Broker tradebook or contract-note CSV into holdings.json: FIFO lots, "
                "realised short/long-term gains, charges, cash; skips trades already applied"],
               ["construct-backtest / construct-finetune", "Portfolio construction with costs and tax; after-tax "
                "comparison with index funds, tax-aware and crash-guard variants, account sizes"],
               ["news-collect / news-report", "NSE filings into the ledger; today's material events"],
               ["news-backfill / news-reclassify / news-study", "Filing history; re-apply rules; event study"],
               ["deals-collect / deals-study", "Bulk and block deals; overhang event study"],
               ["fund-collect / fund-test", "Quarterly results and shareholding from NSE; quality-value test"],
               ["pit-collect / pit-universe", "Daily bhavcopy archive; point-in-time top-N and the survivorship gap"],
               ["pit-backtest [--top 200]", "v3 and the plan on the point-in-time bhavcopy universe (delisted "
                "stocks included)"],
               ["pit-experiments / pit-momentum / pit-quality", "Feature diagnosis and model variants; Momentum 30 "
                "with tilts, fund vs self-run; quality junk gate (all point-in-time)"],
               ["horizon-blend", "63-day vs 126-day targets, as selection and as the after-tax plan"],
               ["robustness", "Factor alpha, probability of backtest overfitting, deflated Sharpe"],
               ["intraday-collect --source upstox", "Grows the 5-minute bar store"],
               ["intraday-test", "Walk-forward test of the intraday setups"],
               ["track-snapshot --source auto", "Live tracker snapshot (Upstox; Fyers as fallback)"],
               ["track-backtest [--train-sessions N --half-life H --no-market --feature-set sector]",
                "Walk-forward test of the tracker"],
               ["track-report [--all]", "Predicted vs actual for today, or all days"],
               ["track-replay --date YYYY-MM-DD", "Replays a past session snapshot by snapshot"],
               ["nse-collect", "Downloads NSE delivery and futures files (run on the server)"],
               ["fyers-login --print-url / --code", "Fyers login, in two halves for use over SSM"],
           ], [62 * mm, cw - 62 * mm]),
           Spacer(1, 6),
           P("Write-ups with every number: docs/FORECAST.md, docs/AUDIT.md, docs/INTRADAY.md, docs/UPGRADES.md, "
             "docs/ROBUSTNESS.md, docs/NEWS.md.", "small")]

    # 15 limits
    st += [P("15. Limits, and how to read the results", "h1"),
           *bullets([
               "<b>Survivorship.</b> Backtests on today's stock list leave out the companies that faded or were "
               "delisted. Measured on NSE's point-in-time universe with dividends, that flattered the plan by about 6 "
               "points a year after tax (11.5% vs 17.9%, 2018-2026). Only the point-in-time results should be used.",
               "<b>Quality did not help.</b> A point-in-time quality-value score from NSE's own filings (with ROE "
               "and cash backing from 2019) showed no signal and no crash protection; it is kept for re-testing "
               "as history grows.",
               "<b>Costs and size.</b> The plan holds 30-40 stocks. With ₹10,000, most cannot be bought in whole "
               "shares, and per-stock depository charges would take 5-6%. From about ₹3 lakh it works almost as "
               "well as with unlimited money.",
               "<b>The benchmark to beat is a momentum index fund.</b> On the point-in-time universe the plan "
               "does not beat NIFTYBEES and trails a Momentum 30 replica by about 10 points a year. A new model "
               "earns a place only by beating that replica on the point-in-time panel, after tax.",
               "<b>Point-in-time data still has gaps.</b> It starts in 2013, so out-of-sample results start in "
               "2018; rights issues are not adjusted; and 6-14% of members still have no sector (older companies with "
               "neither an NSE industry nor a telling name).",
               "<b>Probabilities are modest by design.</b> 55% means a small, real tilt, not a near-certainty. "
               "Losing days and months are normal even when the edge is real.",
               "<b>Live record first.</b> Backtests set expectations; the live tracker and the weekly review show "
               "whether they hold. Judge the system on that record.",
           ]),
           Spacer(1, 10),
           P("This document describes research software. It is not investment advice, and the system never places "
             "orders.", "small")]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm,
                            bottomMargin=17 * mm, title="quantmodel: how the system works",
                            author="quantmodel", subject="Model guide with flow diagrams")
    doc.build(st, onFirstPage=on_first, onLaterPages=on_page)
    return OUT


if __name__ == "__main__":
    print(build())
