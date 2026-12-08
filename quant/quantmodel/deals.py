"""Bulk and block deals: institutional supply overhang (docs/NEWS.md, "Deals").

    python -m quantmodel deals-collect --start 2016-01-01    # server: monthly history, resumable
    python -m quantmodel deals-study                         # does an institutional dump predict weakness?

A large institutional sale at a discount is a discrete supply shock, not a continuous signal. It
was tested as an optimiser cap (no adding for 15 sessions). The event study (2016-2026) found no
weakness after the first possible trade, so it is a flag in the rebalance sheet, not a cap.

Classification by client name:
* institutional: mutual funds and AMCs, insurers, foreign portfolio investors and funds,
  banks, pension and provident funds, sovereign funds;
* promoters: the client name shares a distinctive word with the company's name;
* proprietary / high-frequency desks (most bulk-deal rows) and individuals are excluded;
* a client that both buys and sells the same stock on the same day is a round trip and dropped.

Size: net institutional value over 10 sessions as a % of market cap. Shares outstanding come from
the quarterly results (paid-up capital / face value, `fundamentals_pit.py`); without them, the
fallback is a % of 63-day average daily traded value.
"""

from __future__ import annotations

import re
import sys

import numpy as np
import pandas as pd

from .data import CACHE_DIR, _atomic_csv

DIR = CACHE_DIR / "nse" / "deals"
INST = re.compile(r"mutual fund|\bmf\b|asset management|\bamc\b|insurance|assurance|\blife\b|pension|provident|"
                  r"\bfund\b|\bfunds\b|investment trust|sovereign|\bfpi\b|portfolio|capital group|vanguard|"
                  r"blackrock|norges|government of singapore|gic\b|abu dhabi|\badia\b|fidelity|nomura|goldman|"
                  r"morgan stanley|citigroup|jpmorgan|societe generale|bnp paribas|ubs\b|hsbc|bank\b|"
                  r"\bllc\b|\blp\b|pte\.? ?ltd|plc\b|\bsicav\b|trust\b", re.I)
PROP = re.compile(r"graviton|junomoneta|nk securities|hrti|irage|musigma|tower research|jump trading|qe securities|"
                  r"silverleaf|dovetail|alphagrep|mathisys|puma securities|share india|arthkumbh|sunshine|"
                  r"securities pvt|securities private|broking|stock broking|finvest|trading", re.I)
STOP = {"limited", "ltd", "india", "the", "and", "of", "company", "industries", "corporation", "private", "pvt",
        "group", "holdings", "enterprises", "co", "bank", "power", "energy", "finance", "services", "&"}


def _log(m: str) -> None:
    print(f"[deals] {m}", file=sys.stderr, flush=True)


def client_type(client: str, company: str) -> str:
    c = str(client).lower()
    words = {w for w in re.findall(r"[a-z]+", str(company).lower()) if w not in STOP and len(w) > 3}
    if words and any(w in c for w in words):
        return "promoter"
    if PROP.search(c):
        return "prop"
    if INST.search(c):
        return "institution"
    return "other"


def collect(start: str = "2016-01-01", end: str | None = None) -> None:
    from .nseapi import Client, deals_history_csv as deals_history
    c = Client()
    DIR.mkdir(parents=True, exist_ok=True)
    end_ts = pd.Timestamp(end) if end else pd.Timestamp.now().normalize()
    months = pd.period_range(pd.Timestamp(start), end_ts, freq="M")
    for kind in ("block_deals", "bulk_deals"):
        for m in months:
            path = DIR / f"{kind}_{m}.csv.gz"
            current = m == months[-1]
            if path.exists() and not current and not _truncated(path):
                continue
            a, b = m.start_time, min(m.end_time.normalize(), end_ts)
            rows = deals_history(c, kind, a, b, cache=not current)
            df = pd.DataFrame(rows)
            _atomic_csv(df, path)
            _log(f"{kind} {m}: {len(df)} rows")


def _truncated(path) -> bool:
    """Files from the JSON endpoint stopped at 70 rows; fetch those months again."""
    try:
        return len(pd.read_csv(path)) == 70
    except Exception:                     # noqa: BLE001
        return True


def load() -> pd.DataFrame:
    parts = []
    for f in sorted(DIR.glob("*_deals_*.csv.gz")):
        df = pd.read_csv(f)
        if len(df):
            parts.append(df.assign(kind="block" if f.name.startswith("block") else "bulk"))
    if not parts:
        return pd.DataFrame()
    d = pd.concat(parts, ignore_index=True)
    d = d.rename(columns={"BD_DT_DATE": "date", "BD_SYMBOL": "symbol", "BD_SCRIP_NAME": "company",
                          "BD_CLIENT_NAME": "client", "BD_BUY_SELL": "side", "BD_QTY_TRD": "qty", "BD_TP_WATP": "price"})
    d["date"] = pd.to_datetime(d["date"], format="%d-%b-%Y", errors="coerce")
    d["qty"] = pd.to_numeric(d["qty"], errors="coerce")
    d["price"] = pd.to_numeric(d["price"], errors="coerce")
    d["side"] = d["side"].astype(str).str.upper().str.strip()
    d = d.dropna(subset=["date", "qty", "price"])
    d["type"] = [client_type(a, b) for a, b in zip(d["client"], d["company"])]
    # a client buying and selling the same stock the same day is a round trip
    both = d.groupby(["date", "symbol", "client"])["side"].transform("nunique") > 1
    return d[~both].drop_duplicates()


def net_flows(d: pd.DataFrame, types=("institution", "promoter")) -> pd.DataFrame:
    """(date, symbol) net value (rupees) and value-weighted price by type of seller/buyer."""
    x = d[d["type"].isin(types)].copy()
    x["sign"] = np.where(x["side"] == "BUY", 1.0, -1.0)
    x["value"] = x["qty"] * x["price"] * x["sign"]
    x["sell_value"] = np.where(x["sign"] < 0, x["qty"] * x["price"], 0.0)
    x["sell_px_x_val"] = x["sell_value"] * x["price"]
    g = x.groupby(["date", "symbol"]).agg(net_value=("value", "sum"), sell_value=("sell_value", "sum"),
                                          spv=("sell_px_x_val", "sum"))
    g["sell_price"] = g["spv"] / g["sell_value"].replace(0, np.nan)
    return g.drop(columns="spv").reset_index()


def overhang(d: pd.DataFrame, close: pd.DataFrame, shares: pd.DataFrame | None, window: int = 10,
             min_pct: float = 0.005, min_discount: float = 0.01, k: pd.DataFrame | None = None) -> pd.DataFrame:
    """All sizes in traded (unadjusted) units: deal value = raw quantity x raw price; market cap =
    shares as reported at the time x the raw close (Yahoo's adjusted close x k, where k undoes
    later splits and bonuses). `shares` must be the raw point-in-time count (`raw_shares_panel`)."""
    """Event rows: dates where the trailing `window`-session net institutional/promoter sale is at
    least `min_pct` of market cap (or of 63-day traded value x 20 without share counts) and the
    sales were done at least `min_discount` below the previous close."""
    f = net_flows(d)
    f["ticker"] = f["symbol"] + ".NS"
    f = f[f["ticker"].isin(close.columns)]
    if f.empty:
        return pd.DataFrame()
    idx = close.index
    net = f.pivot_table(index="date", columns="ticker", values="net_value", aggfunc="sum").reindex(idx).fillna(0)
    sv = f.pivot_table(index="date", columns="ticker", values="sell_value", aggfunc="sum").reindex(idx).fillna(0)
    sp = f.pivot_table(index="date", columns="ticker", values="sell_price", aggfunc="mean").reindex(idx)
    kk = k.reindex(index=idx, columns=net.columns).ffill().fillna(1.0) if k is not None else 1.0
    raw_close = close[net.columns] * kk
    if shares is not None:
        mcap = shares.reindex(index=idx, columns=net.columns).ffill() * raw_close
    else:
        mcap = pd.DataFrame(np.nan, index=idx, columns=net.columns)
    size_pct = net.rolling(window, min_periods=1).sum() / mcap
    disc = sp / raw_close.shift(1) - 1
    disc10 = disc.where(sv > 0).rolling(window, min_periods=1).min()
    hit = (size_pct <= -min_pct) & (disc10 <= -min_discount)
    prev = hit.astype(float).shift(1).rolling(15, min_periods=1).max().fillna(0) > 0
    first = hit & ~prev
    ev = first.stack()
    ev = ev[ev].reset_index()
    ev.columns = ["date", "ticker", "hit"]
    ev["size_pct"] = [size_pct.at[a, b] for a, b in zip(ev["date"], ev["ticker"])]
    ev["discount"] = [disc10.at[a, b] for a, b in zip(ev["date"], ev["ticker"])]
    return ev.drop(columns="hit")


def event_study(events: pd.DataFrame, close: pd.DataFrame, horizons=(1, 5, 10, 15)) -> pd.DataFrame:
    """Average return after each event (from the next close) minus the equal-weight universe."""
    r = close.pct_change()
    ew = r.mean(axis=1)
    rows = []
    for h in horizons:
        cars = []
        for dte, t in zip(events["date"], events["ticker"]):
            if dte not in close.index:
                continue
            i = close.index.get_loc(dte)
            if i + h >= len(close.index):
                continue
            seg = slice(i + 1, i + h + 1)
            car = (1 + r[t].iloc[seg]).prod() - (1 + ew.iloc[seg]).prod()
            if np.isfinite(car):
                cars.append(car)
        a = np.array(cars)
        rows.append({"days after": h, "events": len(a), "mean vs universe": a.mean() if len(a) else np.nan,
                     "t": a.mean() / a.std(ddof=1) * np.sqrt(len(a)) if len(a) > 2 else np.nan,
                     "share negative": (a < 0).mean() if len(a) else np.nan})
    return pd.DataFrame(rows)


def live_caps(tickers, w_prev: dict, day: pd.Timestamp, close: pd.DataFrame, shares: pd.DataFrame | None,
              hold: int = 15, k: pd.DataFrame | None = None) -> tuple[dict, dict]:
    d = load()
    if d.empty:
        return {}, {}
    ev = overhang(d[d["date"] >= day - pd.Timedelta(days=60)], close.loc[day - pd.Timedelta(days=120):day], shares,
                  k=k)
    caps, flags = {}, {}
    if ev.empty:
        return caps, flags
    recent = ev[ev["date"] >= close.index[max(0, close.index.get_loc(day) - hold)]]
    for r in recent.itertuples():
        if r.ticker in tickers:
            caps[r.ticker] = float(w_prev.get(r.ticker, 0.0))
            flags[r.ticker] = (f"Institutional sale overhang: {abs(r.size_pct):.2%} of market cap at "
                               f"{r.discount:+.1%} on {r.date.date()}")
    return caps, flags


def cmd_collect(args) -> None:
    collect(args.start, args.end)


def cmd_study(args) -> None:
    from .forecast_cli import load_daily
    from .fundamentals_pit import raw_shares_panel, split_factor_panel
    data, _, _, _ = load_daily("india_wide")
    d = load()
    sh = raw_shares_panel(list(data.close.columns), data.close.index)
    kf = split_factor_panel(list(data.close.columns), data.close.index)
    print(f"# Bulk and block deals: event study ({len(d):,} deal rows after removing round trips)\n")
    print(d["type"].value_counts().to_string(), "\n")
    from .eventstudy import render, study
    _, _, _, uni = load_daily("india_wide")
    lines = []
    for pct in (0.0025, 0.005, 0.01):
        ev = overhang(d, data.close, sh, min_pct=pct, k=kf)
        # deal data is published after the close: the evening plan run sees it
        ev = ev.assign(published=ev["date"] + pd.Timedelta(hours=18)) if len(ev) else ev
        title = f"Net institutional / promoter sale ≥ {pct:.2%} of market cap in 10 sessions, at ≥ 1% discount"
        lines += render(title, study(ev, data), dict(uni.sectors)) if len(ev) else [f"## {title}", "", "No events.", ""]
    text = "\n".join(lines)
    from .forecast_cli import OUT as FC_OUT
    (FC_OUT.parent / "deals_study.md").write_text(text)
    print(text)


def add_commands(sub) -> None:
    c = sub.add_parser("deals-collect", help="NSE bulk and block deal history (server; resumable)")
    c.add_argument("--start", default="2016-01-01")
    c.add_argument("--end", default=None)
    c.set_defaults(func=cmd_collect)
    s = sub.add_parser("deals-study", help="event study: returns after institutional block sales")
    s.set_defaults(func=cmd_study)
