"""NSE corporate actions (dividends) for total-return prices, and NSE's own industry codes for sectors.

    python -m quantmodel ca-collect --start 2013-01-01     # server: monthly corporate-action lists -> .cache/nse/corpact.csv
    python -m quantmodel industry-collect --symbols-file F  # server: NSE quote industry for each symbol -> isin_industry2.csv

Dividends: each record's subject ("Interim Dividend - Rs 2.50 Per Share", "Final Dividend - Rs 5 Per Share
And Special Dividend - Rs 3 Per Share") is parsed into rupees per share, booked on the ex-date. The
point-in-time panel adds dividend / previous close to that day's return (pitpanel, total_return=True).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

from .data import CACHE_DIR

OUT = CACHE_DIR / "nse" / "corpact.csv"
IND2 = CACHE_DIR / "nse" / "isin_industry2.csv"
_AMT = re.compile(r"(?:rs|re|inr|₹)\.?\s*-?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:/-)?\s*(?:per|ps|/\s*sh)", re.I)


def _log(m: str) -> None:
    print(f"[corpact] {m}", file=sys.stderr, flush=True)


def dividend_amount(subject: str) -> float:
    """Rupees per share from a dividend subject; 0 when the subject is not a dividend or has no amount."""
    s = str(subject)
    if "dividend" not in s.lower():
        return 0.0
    return float(sum(float(x) for x in _AMT.findall(s)))


def collect(start: str = "2013-01-01", end: str | None = None) -> pd.DataFrame:
    from .nseapi import WWW, Client
    c = Client()
    months = pd.period_range(start, end or pd.Timestamp.today(), freq="M")
    rows = []
    for m in months:
        a, b = m.start_time, m.end_time
        url = (f"{WWW}/api/corporates-corporateActions?index=equities&from_date={a:%d-%m-%Y}"
               f"&to_date={b:%d-%m-%Y}")
        js = c.get(url, ttl=None if m < pd.Period(pd.Timestamp.today(), "M") else 86400)
        js = js if isinstance(js, list) else (js or {}).get("data", []) if isinstance(js, dict) else []
        for x in js:
            rows.append({"symbol": x.get("symbol"), "isin": x.get("isin"), "series": x.get("series"),
                         "subject": x.get("subject"), "ex_date": x.get("exDate"), "face": x.get("faceVal")})
        _log(f"{m}: {len(js)} actions")
    df = pd.DataFrame(rows)
    df["ex_date"] = pd.to_datetime(df["ex_date"], format="%d-%b-%Y", errors="coerce")
    df["dividend"] = df["subject"].map(dividend_amount)
    df = df.dropna(subset=["ex_date"]).drop_duplicates(["symbol", "ex_date", "subject"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    _log(f"{len(df)} actions, {int((df['dividend'] > 0).sum())} dividends -> {OUT}")
    return df


def dividends() -> pd.DataFrame:
    """(isin, symbol, ex_date, dividend) for EQ-series dividends with an amount."""
    if not OUT.exists():
        return pd.DataFrame(columns=["isin", "symbol", "ex_date", "dividend"])
    df = pd.read_csv(OUT, parse_dates=["ex_date"])
    df = df[(df["dividend"] > 0) & (df["series"].fillna("EQ").isin(["EQ", "BE", "BZ"]))]
    return df.groupby(["isin", "symbol", "ex_date"], as_index=False)["dividend"].sum()


def collect_industry(symbols: list[str]) -> pd.DataFrame:
    """NSE's industry classification (macro / sector / industry / basic industry) per symbol."""
    from .nseapi import WWW, Client
    c = Client()
    rows = []
    for i, s in enumerate(symbols, 1):
        js = c.get(f"{WWW}/api/quote-equity?symbol={s}", ttl=30 * 86400)
        if not isinstance(js, dict):
            continue
        info, ind = js.get("info") or {}, js.get("industryInfo") or {}
        rows.append({"isin": info.get("isin"), "symbol": s, "name": info.get("companyName"),
                     "macro": ind.get("macro"), "sector": ind.get("sector"), "industry": ind.get("industry"),
                     "basic": ind.get("basicIndustry")})
        if i % 50 == 0:
            _log(f"industry {i}/{len(symbols)}")
    df = pd.DataFrame(rows)
    df.to_csv(IND2, index=False)
    _log(f"{len(df)} of {len(symbols)} symbols classified -> {IND2}")
    return df


def add_commands(sub) -> None:
    p = sub.add_parser("ca-collect", help="NSE corporate actions (dividends) since 2013 (server)")
    p.add_argument("--start", default="2013-01-01")
    p.set_defaults(func=lambda a: collect(a.start))
    q = sub.add_parser("industry-collect", help="NSE industry codes for the symbols in a file (server)")
    q.add_argument("--symbols-file", required=True)
    q.set_defaults(func=lambda a: collect_industry([x.strip() for x in Path(a.symbols_file).read_text().split() if x.strip()]))
