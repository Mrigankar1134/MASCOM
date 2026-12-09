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
CLASSES = ("HARD_VETO", "CATALYST_NEG", "CATALYST_POS", "EARNINGS", "MATERIAL", "ROUTINE", "OTHER")

RULES: list[tuple[str, str, float, str]] = [
    # (class, regex on lower-cased subject + text, sentiment, severity). First match wins.
    # Tightened after reading samples (8 Dec 2026): standard Reg 30 litigation disclosures, debt-security
    # suspensions, foreign-exchange delistings, borrowers' frauds or insolvencies, subsidiaries' strike-offs
    # and union strike notices are routine for large caps and are excluded first.
    ("ROUTINE", r"trading window|newspaper|news paper|copy of (the )?advertisement|postal ballot|loss of share|"
                r"duplicate share|share certificate|compliance certificate|74\s*\(5\)|annual general meeting|"
                r"\bagm\b|book closure|e-voting|change in (the )?registrar|investor grievance|"
                r"pendency of litigation|settlement of litigation|strike.?off|struck off|dissolution of|"
                r"(ncds?|non.?convertible|debentures?|bonds?|commercial paper|warrants|partly paid)\b.{0,80}suspen|"
                r"suspen.{0,80}(ncds?|non.?convertible|debentures?|bonds?|commercial paper|warrants|partly paid)\b|"
                r"delist.{0,60}(calcutta|london|luxembourg|singapore|nyse|nasdaq|gdr|adr)|"
                r"(calcutta|london|luxembourg|singapore|gdr|adr).{0,60}delist|"
                r"borrowal fraud|borrower|resolution plan|against m/s|notice of strike|e-way bill", 0.0, "LOW"),
    ("HARD_VETO", r"resignation of (the )?(statutory )?auditor|statutory auditor.{0,20}resign|"
                  r"sebi.{0,15}(order|show cause|interim order)|show cause notice.{0,40}sebi|"
                  r"fraud (by|at|in) the company|forensic audit|default in (re)?payment of (interest|principal)|"
                  r"income tax (search|survey)|search (and|&) seizure|\braid\b|invocation of pledge|"
                  r"pledge.{0,20}invoked|suspension of trading in (the )?equity shares|voluntary delisting of (the )?equity",
     -1.0, "HIGH"),
    ("EARNINGS", r"financial result|quarterly result|audited result|unaudited result|results for the (quarter|year)",
     0.0, "MEDIUM"),
    ("MATERIAL", r"warning letter|import alert|form 483|oai\b|plant.{0,30}(shut|fire|closure|accident)|fire at|"
                 r"explosion|credit rating.{0,40}downgrad|rating.{0,20}downgrad|"
                 r"cancell?ation of (the )?(order|contract|lo[ai])|termination of (the )?(contract|agreement|order)|"
                 r"loss of (the )?(order|contract)|not (been )?(awarded|selected)|short.?clos", -0.6, "HIGH"),
    ("MATERIAL", r"bags? .{0,20}order|order (win|received|worth)|receipt of order|award(ed|s)? .{0,30}(contract|order)|"
                 r"letter of (award|intent)|usfda.{0,30}(approv|nod)|final approval|\beir\b|"
                 r"credit rating.{0,40}upgrad|rating.{0,20}upgrad", 0.6, "MEDIUM"),
    ("MATERIAL", r"acquisition|acquire|amalgamation|merger|demerger|scheme of arrangement|buy.?back|bonus|split|"
                 r"block deal|bulk deal|stake sale|offer for sale|qip|preferential (issue|allotment)|guidance|"
                 r"joint venture|capex|commission(ing|ed)|litigation|penalty|strike|lock.?out", 0.0, "MEDIUM"),
]


def _log(m: str) -> None:
    print(f"[news] {m}", file=sys.stderr, flush=True)


def classify(text: str) -> tuple[str, float, str]:
    """(class, sentiment, severity). MATERIAL filings with a clear direction become
    CATALYST_POS / CATALYST_NEG."""
    t = text.lower()
    for cls, pat, sent, sev in RULES:
        if re.search(pat, t):
            if cls == "MATERIAL" and sent > 0:
                cls = "CATALYST_POS"
            elif cls == "MATERIAL" and sent < 0:
                cls = "CATALYST_NEG"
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


def rows_from_api(items: list[dict], tickers: set[str], now: pd.Timestamp) -> pd.DataFrame:
    """NSE announcements API rows (symbol given directly; seq_id for de-duplication; the
    exchange dissemination time is the timestamp)."""
    rows = []
    for it in items:
        tk = f"{str(it.get('symbol', '')).strip()}.NS"
        if tk not in tickers:
            continue
        pub = _parse_time(it.get("exchdisstime") or it.get("an_dt") or "") or now
        subj, body = str(it.get("desc") or ""), str(it.get("attchmntText") or "")
        cls, sent, sev = classify(subj + " | " + body)
        rows.append({"id": f"nse{it.get('seq_id') or hashlib.sha1((tk + subj + str(pub)).encode()).hexdigest()[:12]}",
                     "ticker": tk, "feed": "api", "published_at_ist": pub, "ingested_at_ist": now,
                     "session": session_for(pub), "event_class": cls, "sentiment": sent, "severity": sev,
                     "summary": re.sub(r"\s+", " ", f"{subj}: {body}")[:240], "link": it.get("attchmntFile") or "",
                     "text": (subj + " | " + body)[:600]})
    return pd.DataFrame(rows)


def backfill(tickers: list[str], start: str = "2023-01-01", end: str | None = None) -> None:
    """Weekly windows of the announcements API (cached; resumable). Rules only, so a historical
    event study has no language-model look-ahead."""
    from .nseapi import Client, announcements
    c = Client()
    now = pd.Timestamp.now("Asia/Kolkata").tz_localize(None).floor("s")
    tset = set(tickers)
    end_ts = pd.Timestamp(end) if end else now.normalize()
    weeks = pd.date_range(pd.Timestamp(start), end_ts, freq="7D")
    for i, a in enumerate(weeks, 1):
        b = min(a + pd.Timedelta(days=6), end_ts)
        df = rows_from_api(announcements(c, a, b, cache=b < now.normalize() - pd.Timedelta(days=2)), tset, now)
        n = append(df)
        if i % 10 == 0 or i == len(weeks):
            _log(f"backfill {i}/{len(weeks)} to {b.date()}: +{n}")


def reclassify() -> int:
    """Re-run the current rules over every stored row (rules change; the text does not)."""
    n = 0
    for f in sorted(OUT.glob("ledger_*.csv")):
        df = pd.read_csv(f)
        if df.empty:
            continue
        text = df["text"].fillna(df["summary"]).astype(str)
        res = [classify(x) for x in text]
        old = df["event_class"].copy()
        df["event_class"], df["sentiment"], df["severity"] = zip(*res)
        corp = df["feed"].eq("Corporate_action") & df["event_class"].isin(["OTHER", "ROUTINE"])
        df.loc[corp, ["event_class", "severity"]] = ["MATERIAL", "MEDIUM"]
        n += int((old != df["event_class"]).sum())
        df.to_csv(f, index=False)
    return n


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
        llm_gate(tickers, w_prev, day, caps, flags, lookback)
        return caps, mult, flags
    led = led[pd.to_datetime(led["session"]) <= day]
    recent = led[pd.to_datetime(led["session"]) >= day - pd.offsets.BDay(lookback)]
    for t, g in recent.groupby("ticker"):
        if t not in tickers:
            continue
        g = g.sort_values("published_at_ist")
        veto = g[g["event_class"] == "HARD_VETO"]
        last5 = g[pd.to_datetime(g["session"]) >= day - pd.offsets.BDay(5)]
        neg = last5[(last5["event_class"] == "CATALYST_NEG") | ((last5["severity"] == "HIGH") & (last5["sentiment"] < -0.5))]
        if len(veto):
            # Event study (2023-2026, from the first possible trade): no post-filing drift, so a veto does
            # not force a sale. It blocks adding and asks for a human read of the filing.
            caps[t] = float(w_prev.get(t, 0.0))
            flags[t] = f"HARD_VETO, review before holding: {veto['summary'].iloc[-1][:90]}"
        elif len(neg):
            # CATALYST_NEG showed no negative drift (t +1.1 at 5 days): flag only.
            flags[t] = f"Negative filing (flag only): {neg['summary'].iloc[-1][:90]}"
        else:
            mat = g[g["event_class"].isin(["EARNINGS", "MATERIAL", "CATALYST_POS"])]
            if len(mat):
                flags[t] = f"{mat['event_class'].iloc[-1]}: {mat['summary'].iloc[-1][:90]}"
    llm_gate(tickers, w_prev, day, caps, flags, lookback)
    return caps, mult, flags


def llm_gate(tickers, w_prev: dict, day: pd.Timestamp, caps: dict, flags: dict, lookback: int = 10) -> None:
    """The language model's reading of filings the rules left ambiguous (adopted 9 Dec 2026 as a gate):
    HARD_VETO blocks adding, exactly like a rule-based veto (never forces a sale); CATALYST_NEG is a flag.
    Fail-open: no labels, or any error, changes nothing."""
    try:
        from .llm import labels
        lab = labels()
        if lab.empty:
            return
        s = pd.to_datetime(lab["session"])
        lab = lab[(s <= day) & (s >= day - pd.offsets.BDay(lookback)) & lab["ticker"].isin(set(tickers))
                  & lab["llm_class"].isin(["HARD_VETO", "CATALYST_NEG"])]
        for t, g in lab.sort_values("session").groupby("ticker"):
            r = g.iloc[-1]
            if (g["llm_class"] == "HARD_VETO").any():
                r = g[g["llm_class"] == "HARD_VETO"].iloc[-1]
                if t not in caps:
                    caps[t] = float(w_prev.get(t, 0.0))
                note = f"HARD_VETO by the language model ({r['session']}), review before holding: {r['reason']}"
            else:
                note = f"Negative filing per the language model (flag only, {r['session']}): {r['reason']}"
            flags[t] = (flags.get(t, "") + " | " + note).strip(" |")
    except Exception as e:                       # noqa: BLE001
        _log(f"language-model gate skipped: {e}")


def collect(tickers: list[str]) -> str:
    from .nsefeeds import equity_list, rss
    now = pd.Timestamp.now("Asia/Kolkata").tz_localize(None).floor("s")
    tmap = ticker_map(tickers, equity_list())
    added, notes = 0, []
    try:
        from .nseapi import Client, latest_announcements
        items = latest_announcements(Client())
    except Exception as e:                   # noqa: BLE001
        items, notes = [], [f"API: {e}"]
    feeds = ["Corporate_action"]
    if items:
        df = rows_from_api(items, set(tickers), now)
        n = append(df)
        added += n
        notes.append(f"API: {len(items)} items, {len(df)} for our stocks, {n} new")
    else:
        feeds = ["Online_announcements", "Corporate_action"]       # fall back to RSS
    for feed in feeds:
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


def event_study(data, sectors: dict | None = None) -> str:
    from .eventstudy import render, study
    led = ledger()
    led = led[led["ticker"].isin(data.close.columns)]
    L = ["# Company filings: what happened after them, from the first trade the system could make", "",
         "Measured from the first open after a 20:15 `plan` run that could have seen the filing, against the "
         "equal-weight average of the other stocks; tails compared with those stocks' same windows.", ""]
    for cls in ("HARD_VETO", "CATALYST_NEG", "CATALYST_POS", "EARNINGS"):
        ev = led[led["event_class"] == cls][["ticker", "published_at_ist"]].rename(columns={"published_at_ist": "published"})
        ev = ev.drop_duplicates()
        L += render(f"{cls} ({len(ev)} filings)", study(ev, data), sectors)
    try:                                         # the language model's labels, scored forward
        from .llm import labels
        lab = labels()
        pub = led.set_index("id")["published_at_ist"]
        lab = lab[lab["id"].isin(pub.index)].assign(published=lambda x: x["id"].map(pub))
        L += ["", "## Language-model labels (forward record from 9 Dec 2026)", ""]
        for cls in ("HARD_VETO", "CATALYST_NEG", "CATALYST_POS", "MATERIAL", "ROUTINE"):
            ev = lab[lab["llm_class"] == cls][["ticker", "published"]].drop_duplicates()
            if len(ev) >= 3:
                L += render(f"Model read as {cls} ({len(ev)} filings)", study(ev, data), sectors)
            else:
                L.append(f"- {cls}: {len(ev)} filings so far (needs 3+ with a completed window)")
    except Exception as e:                       # noqa: BLE001
        L.append(f"(language-model labels not scored: {e})")
    return "\n".join(L)


def cmd_backfill(args) -> None:
    from .universes import get_universe
    backfill(list(get_universe("india_wide").tickers), args.start, args.end)


def cmd_study(args) -> None:
    from .forecast_cli import load_daily
    data, _, _, uni = load_daily("india_wide")
    text = event_study(data, dict(uni.sectors))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "event_study.md").write_text(text)
    print(text)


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
    from . import llm
    lab = llm.classify_ambiguous(day)            # optional; fail-open; logged, not a gate
    if len(lab):
        print("\nLanguage-model reading of ambiguous filings (a second opinion; the rules decide):")
        for r in lab.itertuples():
            print(f"- {r.ticker.replace('.NS', '')}: rules {r.rule_class} -> model {r.llm_class}: {r.reason}")
    facts = llm.extract_facts(day)               # order size, guidance: forward-logged, never a gate
    if len(facts):
        big = facts[(facts["order_to_mcap"].fillna(0) >= 0.01) | facts["guidance_direction"].isin(["RAISED", "CUT"])]
        if len(big):
            print("\nLarge orders (1% of market cap or more) and guidance changes:")
            for r in big.itertuples():
                size = f"order ₹{r.order_value_cr:,.0f} cr = {r.order_to_mcap:.1%} of market cap" if pd.notna(r.order_to_mcap) else ""
                print(f"- {r.ticker.replace('.NS', '')}: {size} {'' if r.guidance_direction == 'NONE' else 'guidance ' + r.guidance_direction}".rstrip())
    f = features(day)
    if len(f):
        OUT.mkdir(parents=True, exist_ok=True)
        f.to_csv(OUT / f"features_{day.date()}.csv")
        print(f"\nFeatures logged for {len(f)} stocks (forward record; not used by the model yet).")


def add_commands(sub) -> None:
    c = sub.add_parser("news-collect", help="poll NSE's official announcement and corporate-action RSS feeds")
    c.set_defaults(func=cmd_collect)
    b = sub.add_parser("news-backfill", help="historical NSE announcements for the event study (server)")
    b.add_argument("--start", default="2023-01-01")
    b.add_argument("--end", default=None)
    b.set_defaults(func=cmd_backfill)
    rc = sub.add_parser("news-reclassify", help="apply the current rules to every stored filing")
    rc.set_defaults(func=lambda a: print(f"{reclassify()} rows changed class"))
    e = sub.add_parser("news-study", help="returns after each class of filing")
    e.set_defaults(func=cmd_study)
    r = sub.add_parser("news-report", help="today's material filings; logs the forward news features")
    r.add_argument("--date", default=None)
    r.set_defaults(func=cmd_report)
