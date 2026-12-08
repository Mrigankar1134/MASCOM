"""Upstox API: free 5-minute NSE history (from January 2022) and today's bars.

Upstox's v3 historical-candle and intraday-candle endpoints need no login
(the official ``upstox-python-sdk`` sends them without authentication), so
this works in any environment that can reach ``api.upstox.com`` and
``assets.upstox.com``:

    python -m quantmodel intraday-collect --source upstox --start 2022-01-01
    python -m quantmodel intraday-scan --source upstox

Stocks are addressed by instrument key (``NSE_EQ|<ISIN>``), looked up in
Upstox's public instrument file; NIFTY 50 is ``NSE_INDEX|Nifty 50``.
Minute-resolution history is served one calendar month per request.
If ``UPSTOX_ACCESS_TOKEN`` is set it is sent as a bearer token (not needed
for candles).
"""

from __future__ import annotations

import gzip
import json
import os
import sys
import time
import urllib.parse

import pandas as pd

from .data import CACHE_DIR, _atomic_csv

API = "https://api.upstox.com"
INSTRUMENTS = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
INDEX_KEYS = {"^NSEI": "NSE_INDEX|Nifty 50"}
FIRST_MINUTE_DATA = pd.Timestamp("2022-01-01")
PAUSE = 0.25


def _log(m: str) -> None:
    print(f"[upstox] {m}", file=sys.stderr, flush=True)


def _headers() -> dict:
    h = {"Accept": "application/json"}
    tok = os.environ.get("UPSTOX_ACCESS_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def instrument_keys(get=None) -> dict[str, str]:
    """Yahoo-style ticker (RELIANCE.NS) -> Upstox instrument key, from the
    public instrument file (cached for the day)."""
    import requests
    get = get or requests.get
    path = CACHE_DIR / f"upstox_NSE_{pd.Timestamp.today():%Y%m%d}.json.gz"
    if not path.exists():
        r = get(INSTRUMENTS, timeout=120)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(r.content)
        os.replace(tmp, path)
    rows = json.loads(gzip.decompress(path.read_bytes()))
    keys = {f"{x['trading_symbol']}.NS": x["instrument_key"] for x in rows
            if x.get("segment") == "NSE_EQ" and x.get("instrument_type") == "EQ"}
    keys.update(INDEX_KEYS)
    return keys


def _parse(candles: list) -> pd.DataFrame:
    if not candles:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    df = pd.DataFrame([c[:6] for c in candles], columns=["t", "open", "high", "low", "close", "volume"])
    idx = pd.to_datetime(df["t"]).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    out = df.drop(columns="t").set_index(pd.DatetimeIndex(idx)).astype(float)
    return out[~out.index.duplicated()].sort_index()


def _get(url: str, get, pause: float) -> dict:
    for attempt in range(6):
        resp = get(url, headers=_headers(), timeout=30)
        if getattr(resp, "status_code", 200) == 429:
            time.sleep(2 ** attempt)
            continue
        time.sleep(pause)
        try:
            return resp.json()
        except ValueError:
            return {"status": "error", "errors": [{"message": f"HTTP {getattr(resp, 'status_code', '?')}"}]}
    raise SystemExit("Upstox kept rate-limiting; try again later.")


def history(key: str, start: str, end: str, interval: int = 5, get=None, pause: float = PAUSE) -> pd.DataFrame:
    """5-minute (or other minute) candles between two dates, one calendar month
    per request. Index: bar start in IST (tz-naive)."""
    import requests
    get = get or requests.get
    a = max(pd.Timestamp(start), FIRST_MINUTE_DATA)
    b = pd.Timestamp(end)
    k = urllib.parse.quote(key, safe="")
    parts = []
    while a <= b:
        e = min(a + pd.offsets.MonthEnd(0), b)
        url = f"{API}/v3/historical-candle/{k}/minutes/{interval}/{e:%Y-%m-%d}/{a:%Y-%m-%d}"
        r = _get(url, get, pause)
        if r.get("status") == "success":
            parts.append(_parse(r.get("data", {}).get("candles", [])))
        else:
            _log(f"{key} {a:%Y-%m}: {r.get('errors', r)}")
        a = e + pd.Timedelta(days=1)
    parts = [p for p in parts if len(p)]
    if not parts:
        return _parse([])
    df = pd.concat(parts)
    return df[~df.index.duplicated()].sort_index()


def backfill(tickers: list[str], start: str, end: str | None = None, interval: int = 5,
             get=None, pause: float = PAUSE) -> dict[str, pd.DataFrame]:
    """Download every ticker (resumable: each finished ticker is cached), then
    merge into the intraday bar store."""
    from . import intraday as I
    end = end or str(pd.Timestamp.now("Asia/Kolkata").date())
    keys = instrument_keys(get)
    cache = CACHE_DIR / "upstox" / f"{interval}m_{start}_{end}"
    cache.mkdir(parents=True, exist_ok=True)
    frames, missing = {}, []
    for i, t in enumerate(tickers, 1):
        if t not in keys:
            missing.append(t)
            continue
        path = cache / f"{t.replace('^', 'IDX_')}.csv.gz"
        if path.exists():
            df = pd.read_csv(path, index_col=0, parse_dates=True)
        else:
            df = history(keys[t], start, end, interval, get=get, pause=pause)
            _atomic_csv(df, path)
            _log(f"{i}/{len(tickers)} {t}: {len(df):,} bars")
        if len(df):
            frames[t] = df
    if missing:
        _log(f"not in Upstox's instrument file (skipped): {', '.join(missing)}")
    if not frames:
        raise SystemExit("Upstox returned no data.")
    new = {f: pd.DataFrame({t: df[f] for t, df in frames.items()}) for f in I.FIELDS}
    return I.merge_into_store(new, f"{interval}m")


def today_bars(tickers: list[str], interval: int = 5, get=None) -> dict[str, pd.DataFrame]:
    """Today's bars so far, for a live scan."""
    from . import intraday as I
    import requests
    get = get or requests.get
    keys = instrument_keys(get)
    frames = {}
    for t in tickers:
        if t not in keys:
            continue
        url = f"{API}/v3/historical-candle/intraday/{urllib.parse.quote(keys[t], safe='')}/minutes/{interval}"
        r = _get(url, get, 0.1)
        if r.get("status") == "success":
            df = _parse(r.get("data", {}).get("candles", []))
            if len(df):
                frames[t] = df
    return {f: pd.DataFrame({t: df[f] for t, df in frames.items()}) for f in I.FIELDS}
