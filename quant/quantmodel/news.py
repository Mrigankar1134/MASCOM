"""Company news, lane 1: an event gate in front of the optimiser (docs/NEWS.md).

    python -m quantmodel news-collect          # poll NSE's official RSS feeds; append to the ledger
    python -m quantmodel news-report           # today's material events and logged features

Sources: NSE's official announcement and corporate-action RSS feeds (tier 1: exchange
filings, official timestamps, no login). Media headlines are a later, optional tier.

Classification is by transparent rules on the filing's subject, not by a language model:
a model trained on text from after the events would know how prices moved (look-ahead), and
rules can be audited line by line. Classes:

    HARD_VETO          SEBI order / show cause, auditor resignation, fraud, default, insolvency,
                       search or raid, pledge invocation, delisting, suspension
    EARNINGS           financial results / board outcome with results (direction unknown to rules)
    MATERIAL           orders and contracts, approvals and warning letters, plant events, M&A,
                       credit-rating changes, guidance, block or bulk deals
    ROUTINE            trading window, newspaper copies, AGM and postal-ballot procedure, lost
                       share certificates, compliance certificates (dropped before scoring)

Point in time: every row keeps the publication and ingestion times; anything published after
15:30 IST belongs to the next session. Features (attention shock, decayed sentiment, news-price
divergence) are logged forward every day so they can be tested later on data no model has seen;
they are not used by the model yet. Only the gate acts now: a HARD_VETO stock cannot be held,
and a stock with a severe negative filing cannot be added to.
"""

from __future__ import annotations

import hashlib
import re
import sys

import numpy as np
import pandas as pd

from .forecast_cli import OUT as FC_OUT

OUT = FC_OUT.parent / "news"
CLASSES = ("HARD_VETO", "EARNINGS", "MATERIAL", "ROUTINE", "OTHER")

RULES: list[tuple[str, str, float, str]] = [
    # (class, regex on lower-cased subject + text, sentiment, severity)
    ("ROUTINE", r"trading window|newspaper|news paper|copy of (the )?advertisement|postal ballot|loss of share|"
                r"duplicate share|share certificate|compliance certificate|74\s*\(5\)|annual general meeting|"
                r"\bagm\b|book closure|e-voting|change in (the )?registrar|investor grievance", 0.0, "LOW"),
    ("HARD_VETO", r"show cause|sebi.{0,40}(order|investigation|probe|penalt)|resignation of (the )?(statutory )?auditor|"
                  r"auditor.{0,20}resign|\bfraud\b|default in (re)?payment|\bdefault(ed)?\b.{0,30}(loan|interest|"
                  r"debenture|ncd)|insolvency|\bcirp\b|\bnclt\b.{0,40}(admit|initiat)|income tax search|\bsearch\b.{0,30}"
                  r"(premises|operation)|\braid\b|invocation of pledge|pledge.{0,20}invoked|delist|suspension of trading",
     -1.0, "HIGH"),
    ("EARNINGS", r"financial result|quarterly result|audited result|unaudited result|results for the (quarter|year)",
     0.0, "MEDIUM"),
    ("MATERIAL", r"warning letter|import alert|form 483|plant.{0,30}(shut|fire|closure|accident)|fire at|"
                 r"credit rating.{0,40}downgrad|downgrad|penalty|adverse|litigation|strike|lock.?out",
     -0.6, "HIGH"),
    ("MATERIAL", r"bags? .{0,20}order|order (win|received|worth)|receipt of order|award(ed|s)? .{0,30}(contract|order)|"
                 r"letter of (award|intent)|usfda.{0,30}(approv|nod)|final approval|eir\b|credit rating.{0,40}upgrad|"
                 r"upgrad", 0.6, "MEDIUM"),
    ("MATERIAL", r"acquisition|acquire|amalgamation|merger|demerger|scheme of arrangement|buy.?back|bonus|split|"
                 r"block deal|bulk deal|stake sale|offer for sale|qip|preferential (issue|allotment)|guidance|"
                 r"joint venture|capex|commission(ing|ed)", 0.0, "MEDIUM"),
]


def _log(m: str) -> None:
    print(f"[news] {m}", file=sys.stderr, flush=True)


def classify(text: str) -> tuple[str, float, str]:
    t = text.lower()
    for cls, pat, sent, sev in RULES:
        if re.search(pat, t):
            return cls, sent, sev
    return "OTHER", 0.0, "LOW"


def _norm(name: str) -> str:
    n = re.sub(r"[^a-z0-9 ]", " ", str(name).lower())
    n = re.sub(r"\b(limited|ltd|the|india|co|company|corporation|corp)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def ticker_map(tickers: list[str], equity: pd.DataFrame | None) -> dict[str, str]:
    """Normalised company name (and plain symbol) -> our ticker."""
    syms = {t.removesuffix(".NS"): t for t in tickers}
    out = {s.lower(): t for s, t in syms.items()}
    if equity is not None:
        for s, n in zip(equity["symbol"], equity["name"]):
            if s in syms:
                out[_norm(n)] = syms[s]
    return out


def match(title: str, desc: str, tmap: dict[str, str]) -> str | None:
    for key in (_norm(title), title.strip().lower()):
        if key in tmap:
            return tmap[key]
    m = re.search(r"\b([A-Z][A-Z0-9&\-]{1,19})\b", desc or "")
    if m and m.group(1).lower() in tmap:
        return tmap[m.group(1).lower()]
    return None


def session_for(ts: pd.Timestamp) -> pd.Timestamp:
    """The session a piece of news can first act on: same day if before 15:30, else the next weekday."""
    d = ts.normalize()
    if ts.hour * 60 + ts.minute > 15 * 60 + 30 or d.weekday() >= 5:
        d = d + pd.offsets.BDay(1)
    return d


def _parse_time(s: str) -> pd.Timestamp | None:
    for fmt in ("%d-%b-%Y %H:%M:%S", "%a, %d %b %Y %H:%M:%S %z", "%d-%b-%Y %H:%M"):
        try:
            t = pd.to_datetime(s, format=fmt)
            return t.tz_convert("Asia/Kolkata").tz_localize(None) if t.tzinfo else t
        except (ValueError, TypeError):
            continue
    t = pd.to_datetime(s, errors="coerce")
    if pd.isna(t):
        return None
    return t.tz_convert("Asia/Kolkata").tz_localize(None) if t.tzinfo else t


def rows_from_feed(items: list[dict], feed: str, tmap: dict[str, str], now: pd.Timestamp) -> pd.DataFrame:
    rows = []
    for it in items:
        tk = match(it["title"], it["description"], tmap)
        if tk is None:
            continue
        pub = _parse_time(it["pubDate"]) or now
        text = f"{it['title']} | {it['description']}"
        cls, sent, sev = classify(it["description"] or it["title"])
        if feed == "Corporate_action" and cls in ("OTHER", "ROUTINE"):
            cls, sev = "MATERIAL", "MEDIUM"
        rows.append({"id": hashlib.sha1(f"{feed}|{it['link']}|{it['title']}|{it['pubDate']}".encode()).hexdigest()[:16],
                     "ticker": tk, "feed": feed, "published_at_ist": pub, "ingested_at_ist": now,
                     "session": session_for(pub), "event_class": cls, "sentiment": sent, "severity": sev,
                     "summary": re.sub(r"\s+", " ", it["description"] or it["title"])[:240], "link": it["link"],
                     "text": text[:600]})
    return pd.DataFrame(rows)


def ledger() -> pd.DataFrame:
    files = sorted(OUT.glob("ledger_*.csv"))
    if not files:
        return pd.DataFrame(columns=["id", "ticker", "session", "event_class", "sentiment", "severity", "summary"])
    df = pd.concat([pd.read_csv(f, parse_dates=["published_at_ist", "ingested_at_ist", "session"]) for f in files])
    return df.drop_duplicates("id")


def append(df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    old = ledger()
    new = df[~df["id"].isin(set(old["id"]))]
    for m, part in new.groupby(pd.to_datetime(new["published_at_ist"]).dt.to_period("M")):
        path = OUT / f"ledger_{m}.csv"
        part.to_csv(path, mode="a", header=not path.exists(), index=False)
    return len(new)


def features(day: pd.Timestamp, close: pd.DataFrame | None = None) -> pd.DataFrame:
    """Per ticker, known at the close of `day`: attention shock, decayed sentiment, divergence."""
    led = ledger()
    led = led[(led["event_class"] != "ROUTINE") & (pd.to_datetime(led["session"]) <= day)]
    sess = pd.bdate_range(day - pd.Timedelta(days=120), day)
    if led.empty:
        return pd.DataFrame()
    counts = led.groupby([pd.to_datetime(led["session"]), "ticker"]).size().unstack(fill_value=0)
    counts = counts.reindex(sess, fill_value=0)
    c5 = counts.rolling(5).sum().iloc[-1]
    base = counts.rolling(5).sum().iloc[-65:-5]
    z = (c5 - base.mean()) / base.std().replace(0, np.nan)
    sent = led.groupby([pd.to_datetime(led["session"]), "ticker"])["sentiment"].sum().unstack(fill_value=0)
    sent = sent.reindex(sess, fill_value=0)
    age = np.arange(len(sess))[::-1]
    out = pd.DataFrame({"news_count_5d": c5, "news_intensity_z": z,
                        "sent_5d": sent.mul(0.5 ** (age / 5), axis=0).sum(),
                        "sent_21d": sent.mul(0.5 ** (age / 21), axis=0).sum()})
    if close is not None and day in close.index:
        r5 = (close.loc[:day].iloc[-1] / close.loc[:day].iloc[-6] - 1).reindex(out.index)
        out["divergence_5d"] = out["sent_5d"].rank(pct=True) - r5.rank(pct=True)
    return out


def guardrails(tickers, w_prev: dict, day: pd.Timestamp, lookback: int = 10) -> tuple[dict, dict, dict]:
    """(weight caps, alpha multipliers, flags) for the optimiser. HARD_VETO in the last
    `lookback` sessions: cap 0. A HIGH-severity negative filing in the last 5 sessions: no adding
    (cap = current weight) and half the expected return."""
    led = ledger()
    caps, mult, flags = {}, {}, {}
    if led.empty:
        return caps, mult, flags
    led = led[pd.to_datetime(led["session"]) <= day]
    recent = led[pd.to_datetime(led["session"]) >= day - pd.offsets.BDay(lookback)]
    for t, g in recent.groupby("ticker"):
        if t not in tickers:
            continue
        g = g.sort_values("published_at_ist")
        veto = g[g["event_class"] == "HARD_VETO"]
        last5 = g[pd.to_datetime(g["session"]) >= day - pd.offsets.BDay(5)]
        neg = last5[(last5["severity"] == "HIGH") & (last5["sentiment"] < -0.5)]
        if len(veto):
            caps[t] = 0.0
            flags[t] = f"HARD_VETO: {veto['summary'].iloc[-1][:90]}"
        elif len(neg):
            caps[t] = float(w_prev.get(t, 0.0))
            mult[t] = 0.5
            flags[t] = f"Negative filing: {neg['summary'].iloc[-1][:90]}"
        else:
            mat = g[g["event_class"].isin(["EARNINGS", "MATERIAL"])]
            if len(mat):
                flags[t] = f"{mat['event_class'].iloc[-1]}: {mat['summary'].iloc[-1][:90]}"
    return caps, mult, flags


def collect(tickers: list[str]) -> str:
    from .nsefeeds import equity_list, rss
    now = pd.Timestamp.now("Asia/Kolkata").tz_localize(None).floor("s")
    tmap = ticker_map(tickers, equity_list())
    added, notes = 0, []
    for feed in ("Online_announcements", "Corporate_action"):
        items = rss(feed)
        if items is None:
            notes.append(f"{feed}: not reachable")
            continue
        df = rows_from_feed(items, feed, tmap, now)
        n = append(df)
        added += n
        notes.append(f"{feed}: {len(items)} items, {len(df)} for our stocks, {n} new")
    msg = f"{now}: " + "; ".join(notes)
    _log(msg)
    return msg


def cmd_collect(args) -> None:
    from .universes import get_universe
    print(collect(list(get_universe("india_wide").tickers)))


def cmd_report(args) -> None:
    day = pd.Timestamp(args.date) if args.date else pd.Timestamp.now("Asia/Kolkata").tz_localize(None).normalize()
    led = ledger()
    today = led[pd.to_datetime(led["session"]) == day]
    today = today[today["event_class"] != "ROUTINE"]
    print(f"# Material filings for the {day.date()} session: {len(today)}\n")
    for r in today.sort_values(["event_class", "ticker"]).itertuples():
        print(f"- {r.ticker.replace('.NS', '')} [{r.event_class}, {r.severity}] {r.summary[:140]}")
    f = features(day)
    if len(f):
        OUT.mkdir(parents=True, exist_ok=True)
        f.to_csv(OUT / f"features_{day.date()}.csv")
        print(f"\nFeatures logged for {len(f)} stocks (forward record; not used by the model yet).")


def add_commands(sub) -> None:
    c = sub.add_parser("news-collect", help="poll NSE's official announcement and corporate-action RSS feeds")
    c.set_defaults(func=cmd_collect)
    r = sub.add_parser("news-report", help="today's material filings; logs the forward news features")
    r.add_argument("--date", default=None)
    r.set_defaults(func=cmd_report)
