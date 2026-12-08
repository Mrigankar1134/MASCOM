"""Point-in-time universe from NSE's daily bhavcopy archive (removes survivorship).

    python -m quantmodel pit-collect --start 2013-01-01     # server: one file per session, resumable
    python -m quantmodel pit-universe                       # membership by date + survivorship gap report

Every listed stock appears in the bhavcopy on each day it traded, including companies later
delisted, merged or renamed. Safeguards:

* equities only: series EQ, and ISINs beginning INE (company shares). ETFs such as NIFTYBEES and
  LIQUIDBEES also trade in series EQ, but their ISINs begin INF, so they are dropped;
* keyed on ISIN, not symbol, so renames (ZOMATO -> ETERNAL, LTI -> LTIM, TATAMOTORS -> TMPV)
  join across the legacy (to July 2024) and UDiFF (after) formats;
* NSE's delisted-companies list is saved, to tell a real delisting or merger from a missing file;
* returns are close / previous close, where NSE's previous close is already adjusted on the
  ex-date of splits and bonuses, so a corporate action does not show up as a crash.

Membership: on each date, the N most traded companies by 63-session average traded value (known
at that close).
"""

from __future__ import annotations

import io
import sys
import zipfile

import numpy as np
import pandas as pd

from .data import CACHE_DIR, _atomic_csv
from .nsedata import BASE, UDIFF_FROM, _get

DIR = CACHE_DIR / "nse" / "bhav"
COLS = ["isin", "symbol", "open", "high", "low", "close", "prevclose", "volume", "value"]


def _log(m: str) -> None:
    print(f"[pit] {m}", file=sys.stderr, flush=True)


def _url(d: pd.Timestamp) -> str:
    if d >= UDIFF_FROM:
        return f"{BASE}/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    mon = d.strftime("%b").upper()
    return f"{BASE}/content/historical/EQUITIES/{d:%Y}/{mon}/cm{d:%d}{mon}{d:%Y}bhav.csv.zip"


def parse(raw: bytes) -> pd.DataFrame:
    z = zipfile.ZipFile(io.BytesIO(raw))
    df = pd.read_csv(z.open(z.namelist()[0]))
    df.columns = [c.strip() for c in df.columns]
    if "SERIES" in df.columns:                                   # legacy
        df = df.rename(columns={"SYMBOL": "symbol", "SERIES": "series", "OPEN": "open", "HIGH": "high", "LOW": "low",
                                "CLOSE": "close", "PREVCLOSE": "prevclose", "TOTTRDQTY": "volume",
                                "TOTTRDVAL": "value", "ISIN": "isin"})
    else:                                                        # UDiFF
        df = df.rename(columns={"TckrSymb": "symbol", "SctySrs": "series", "OpnPric": "open", "HghPric": "high",
                                "LwPric": "low", "ClsPric": "close", "PrvsClsgPric": "prevclose",
                                "TtlTradgVol": "volume", "TtlTrfVal": "value", "ISIN": "isin"})
    df["series"] = df["series"].astype(str).str.strip()
    df["isin"] = df["isin"].astype(str).str.strip()
    df = df[(df["series"] == "EQ") & df["isin"].str.startswith("INE")]
    df["symbol"] = df["symbol"].astype(str).str.strip()
    for c in COLS[2:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df[COLS].drop_duplicates("isin")


def collect(start: str = "2013-01-01", end: str | None = None) -> None:
    """One file per NSE session (session dates from NIFTY's history, so a failed download is
    retried next time instead of being mistaken for a holiday)."""
    import time

    from .data import download_series
    DIR.mkdir(parents=True, exist_ok=True)
    days = [d for d in download_series("^NSEI", start=start).dropna().index
            if d >= pd.Timestamp(start) and (end is None or d <= pd.Timestamp(end))]
    done, failed = 0, []
    for i, d in enumerate(days, 1):
        path = DIR / f"{d:%Y%m%d}.csv.gz"
        if path.exists():
            continue
        raw = _get(_url(d))
        if raw:
            _atomic_csv(parse(raw), path)
            done += 1
        else:
            failed.append(d)
        time.sleep(0.4)
        if i % 250 == 0:
            _log(f"{i}/{len(days)} sessions checked ({done} new files, {len(failed)} failed)")
    raw = _get(f"{BASE}/content/equities/delisted.xlsx")
    if raw:
        (DIR / "delisted.xlsx").write_bytes(raw)
    _log(f"done: {done} new files, {len(failed)} failed (re-run to retry); delisted list "
         f"{'saved' if raw else 'not available'}")


def panel(field: str = "value", start: str | None = None) -> pd.DataFrame:
    files = sorted(DIR.glob("*.csv.gz"))
    if start:
        files = [f for f in files if f.name[:8] >= start.replace("-", "")]
    parts = []
    for f in files:
        df = pd.read_csv(f, usecols=["isin", field])
        parts.append(df.assign(date=pd.Timestamp(f.name[:8])))
    x = pd.concat(parts)
    return x.pivot_table(index="date", columns="isin", values=field, aggfunc="last").sort_index()


def returns(start: str | None = None) -> pd.DataFrame:
    """Daily close / NSE previous close - 1 (previous close is adjusted for splits and bonuses)."""
    c, pc = panel("close", start), panel("prevclose", start)
    return (c / pc - 1).where(lambda r: r.abs() < 0.5)


def membership(top: int = 200, start: str | None = None) -> pd.DataFrame:
    tv = panel("value", start).rolling(63, min_periods=40).mean()
    return tv.rank(axis=1, ascending=False) <= top


def latest_symbols() -> pd.Series:
    files = sorted(DIR.glob("*.csv.gz"))
    out = {}
    for f in files[::20] + files[-5:]:
        df = pd.read_csv(f, usecols=["isin", "symbol"])
        out.update(dict(zip(df["isin"], df["symbol"])))
    return pd.Series(out)


def survivorship_report(our: list[str], top: int = 100) -> str:
    """How much of each year's point-in-time top-`top` is missing from today's stock list."""
    mem = membership(top)
    sym = latest_symbols()
    ours = {t.removesuffix(".NS") for t in our}
    rows = []
    for y, g in mem.groupby(mem.index.year):
        isins = g.columns[g.any()]
        names = sym.reindex(isins)
        missing = [s for s in names if s not in ours]
        rows.append({"year": y, f"in the top {top} at some point": len(isins), "not in today's list": len(missing),
                     "share missing": len(missing) / max(len(isins), 1), "examples": ", ".join(map(str, missing[:6]))})
    df = pd.DataFrame(rows)
    return ("# Survivorship gap: point-in-time top stocks missing from today's list\n\n"
            + df.to_markdown(index=False, floatfmt=".2f"))


def cmd_collect(args) -> None:
    collect(args.start, args.end)


def cmd_universe(args) -> None:
    from .universes import get_universe
    text = survivorship_report(list(get_universe("india_wide").tickers), args.top)
    from .forecast_cli import OUT
    (OUT.parent / "pit_survivorship.md").write_text(text)
    print(text)


def add_commands(sub) -> None:
    c = sub.add_parser("pit-collect", help="NSE daily bhavcopy archive for a point-in-time universe (server)")
    c.add_argument("--start", default="2013-01-01")
    c.add_argument("--end", default=None)
    c.set_defaults(func=cmd_collect)
    u = sub.add_parser("pit-universe", help="point-in-time top-N membership; survivorship gap of today's list")
    u.add_argument("--top", type=int, default=100)
    u.set_defaults(func=cmd_universe)
