"""Intraday forecasts from hourly bars: from the latest bar to today's close.

Yahoo serves about two years of 60-minute bars (on the NSE, seven per session,
starting 09:15 IST). Every feature uses only bars up to and including the
current one. The label is the return from the current bar's close to the
session's close, in excess of the benchmark over the same span.
"""

from __future__ import annotations

import hashlib
import warnings

import numpy as np
import pandas as pd

from .data import CACHE_DIR, _atomic_csv
from .forecast import Horizon, long_panel

INTRADAY = Horizon("intraday", "Rest of today (from the latest hourly bar)", h=7, kind="hourly",
                   refit=7 * 20, sample=1, eval_every=1, train_years=2.0, min_train_years=0.9,
                   embargo=0, intraday=True)
BARS_PER_YEAR = 252 * 7
HOURLY_WARMUP_YEARS = 0.1

HOURLY_INFO = {
    "h_dso": "Return since today's open",
    "h_r1": "Return over the last bar",
    "h_r3": "Return over the last three bars",
    "h_gap": "Today's opening gap",
    "h_prev_day": "Yesterday's return",
    "h_ret_5s": "Return over the last five sessions",
    "h_rng": "Today's high-low range so far, relative to price",
    "h_pos": "Where price sits in today's range so far (0 low, 1 high)",
    "h_relvol": "This bar's volume relative to the same bar's 20-session median",
}
HOURLY_MARKET = {
    "hm_dso": "Index return since today's open",
    "hm_r1": "Index return over the last bar",
    "hm_gap": "Index opening gap",
    "bar_no": "Bar of the session (0 = first)",
    "dow": "Day of the week",
}
HOURLY_FEATURES = list(HOURLY_INFO) + list(HOURLY_MARKET)
RAW_HOURLY = frozenset(HOURLY_MARKET)


def download_hourly(tickers: list[str], period: str = "730d", use_cache: bool = True,
                    stamp: str | None = None) -> dict[str, pd.DataFrame]:
    """Open, high, low, close and volume of 60-minute bars, index in exchange
    local time (tz-naive). The cache is keyed by `stamp` (default: this hour),
    so a run within the same hour reuses the download."""
    stamp = stamp or pd.Timestamp.now("UTC").strftime("%Y%m%d%H")
    key = hashlib.sha1((",".join(sorted(tickers)) + f"|{period}|{stamp}").encode()).hexdigest()[:16]
    fields = ("open", "high", "low", "close", "volume")
    paths = {f: CACHE_DIR / f"h{f}_{key}.csv.gz" for f in fields}
    if use_cache and all(p.exists() for p in paths.values()):
        return {f: pd.read_csv(p, index_col=0, parse_dates=True) for f, p in paths.items()}
    import yfinance as yf
    raw = yf.download(tickers, period=period, interval="60m", auto_adjust=True,
                      progress=False, group_by="column", threads=True)
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo Finance returned no hourly data.")
    out = {}
    for f in fields:
        df = raw[f.capitalize()].copy() if isinstance(raw.columns, pd.MultiIndex) \
            else raw[[f.capitalize()]].rename(columns={f.capitalize(): tickers[0]})
        idx = pd.DatetimeIndex(df.index)
        df.index = idx.tz_localize(None) if idx.tz is None else idx.tz_convert(idx.tz).tz_localize(None)
        out[f] = df.reindex(columns=tickers)
    keep = out["close"].dropna(how="all").index
    out = {f: v.loc[keep] for f, v in out.items()}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for f, p in paths.items():
        _atomic_csv(out[f], p)
    return out


def _session_info(index: pd.DatetimeIndex) -> tuple[pd.Index, np.ndarray, pd.Series]:
    session = index.normalize()
    bar_no = pd.Series(1, index=index).groupby(session).cumsum().to_numpy() - 1
    full = pd.Series(1, index=index).groupby(session).transform("size")
    return session, bar_no, full


def hourly_features(bars: dict[str, pd.DataFrame], bench_ticker: str) -> dict[str, pd.DataFrame]:
    """Features for every bar. `bars` holds the stocks and the benchmark."""
    o, h, lo, c, v = (bars[k].astype(float) for k in ("open", "high", "low", "close", "volume"))
    c = c.ffill(limit=2)
    idx = c.index
    session, bar_no, _ = _session_info(idx)
    g = lambda df: df.groupby(session)
    day_open = g(o).transform("first")
    s_close = g(c).last()                                  # one row per session
    prev_close = s_close.shift(1).reindex(session).set_axis(idx)
    prev2 = s_close.shift(2).reindex(session).set_axis(idx)
    close_5 = s_close.shift(5).reindex(session).set_axis(idx)
    hi = g(h).cummax()
    low = g(lo).cummin()
    f: dict[str, pd.DataFrame] = {}
    with np.errstate(divide="ignore", invalid="ignore"):
        f["h_dso"] = c / day_open - 1
        f["h_r1"] = c / c.shift(1) - 1
        f["h_r3"] = c / c.shift(3) - 1
        f["h_gap"] = day_open / prev_close - 1
        f["h_prev_day"] = prev_close / prev2 - 1
        f["h_ret_5s"] = c / close_5 - 1
        f["h_rng"] = (hi - low) / c
        f["h_pos"] = (c - low) / (hi - low).where(hi > low)
        med = v.groupby(bar_no).transform(lambda x: x.shift(1).rolling(20, min_periods=10).median())
        f["h_relvol"] = v / med
    stocks = [t for t in c.columns if t != bench_ticker]
    f = {k: x[stocks] for k, x in f.items()}

    def bcast(s: pd.Series) -> pd.DataFrame:
        return pd.DataFrame(np.repeat(s.to_numpy()[:, None], len(stocks), axis=1), index=idx, columns=stocks)
    b = bench_ticker
    with np.errstate(divide="ignore", invalid="ignore"):
        f["hm_dso"] = bcast(c[b] / day_open[b] - 1)
        f["hm_r1"] = bcast(c[b] / c[b].shift(1) - 1)
        f["hm_gap"] = bcast(day_open[b] / prev_close[b] - 1)
    f["bar_no"] = bcast(pd.Series(bar_no.astype(float), index=idx))
    f["dow"] = bcast(pd.Series(idx.dayofweek.astype(float), index=idx))
    return {k: f[k] for k in HOURLY_FEATURES}


def hourly_labels(bars: dict[str, pd.DataFrame], bench_ticker: str,
                  full_session: int = 7) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return from each bar's close to the session close, and its excess over
    the benchmark. NaN on a session's last bar and on incomplete sessions."""
    c = bars["close"].astype(float).ffill(limit=2)
    idx = c.index
    session, bar_no, size = _session_info(idx)
    day_close = c.groupby(session).transform("last")
    fwd = day_close / c - 1
    ok = (size.to_numpy() == full_session) & (bar_no < full_session - 1)
    fwd = fwd.where(pd.Series(ok, index=idx), np.nan, axis=0)
    stocks = [t for t in c.columns if t != bench_ticker]
    return fwd[stocks], fwd[stocks].sub(fwd[bench_ticker], axis=0)


def hourly_panel(bars: dict[str, pd.DataFrame], bench_ticker: str,
                 full_session: int = 7) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """(panel, steps): the long frame of ranked features and labels, and the bar index."""
    feats = hourly_features(bars, bench_ticker)
    fwd, ex = hourly_labels(bars, bench_ticker, full_session)
    steps = pd.DatetimeIndex(bars["close"].index)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        panel = long_panel(feats, RAW_HOURLY, steps, fwd, ex)
    panel = panel[panel["h_dso"].notna() | panel["h_r1"].notna()]
    return panel, steps
