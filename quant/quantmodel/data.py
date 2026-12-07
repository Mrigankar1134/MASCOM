"""Market data: Yahoo Finance prices, FRED macro series, and a synthetic
generator for offline testing.

Prices are dividend-adjusted closes (total-return proxies), cached on disk so
repeated runs do not hit the network.
"""

from __future__ import annotations

import hashlib
import io
import os
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

CACHE_DIR = Path(os.environ.get("QUANTMODEL_CACHE",
                                Path(__file__).resolve().parent.parent / ".cache"))


@dataclass
class PriceData:
    close: pd.DataFrame                   # dates x tickers, adjusted close
    volume: pd.DataFrame | None = None    # dates x tickers, shares traded
    open: pd.DataFrame | None = None      # adjusted with the same factor as close
    high: pd.DataFrame | None = None
    low: pd.DataFrame | None = None
    repaired: pd.DataFrame | None = None  # True where a bar was filled, clipped or repaired

    @property
    def has_ohlc(self) -> bool:
        return self.open is not None and self.high is not None and self.low is not None

    def tickers(self) -> list[str]:
        return list(self.close.columns)

    def subset(self, tickers: list[str]) -> "PriceData":
        cols = [t for t in tickers if t in self.close.columns]

        def pick(df):
            return df[cols] if df is not None else None
        return PriceData(self.close[cols], pick(self.volume), pick(self.open),
                         pick(self.high), pick(self.low), pick(self.repaired))


# --------------------------------------------------------------------------- #
# Yahoo Finance
# --------------------------------------------------------------------------- #

def _atomic_csv(df: pd.DataFrame, path) -> None:
    """Write then rename, so a parallel reader never sees a half-written cache file."""
    import os
    tmp = f"{path}.{os.getpid()}.tmp"
    df.to_csv(tmp, compression="gzip" if str(path).endswith(".gz") else "infer")
    os.replace(tmp, path)


def _cache_key(tickers: list[str], start: str, end: str | None, version: str = "") -> str:
    raw = ",".join(sorted(tickers)) + f"|{start}|{end}" + (f"|{version}" if version else "")
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


_OHLC_FIELDS = ("open", "high", "low", "close", "volume", "repaired")


def _download_ohlc(tickers: list[str], start: str, end: str | None, use_cache: bool,
                   min_obs: int) -> PriceData:
    """Open, high, low, close and volume from one Yahoo call.

    All four prices come from the same `auto_adjust=True` download, so they
    share one adjustment factor. Old close-only cache files are never mixed
    with new O/H/L, because Yahoo re-bases adjusted history at every dividend.
    Holiday gaps forward-filled in the close get O = H = L = C, no volume, and
    a `repaired` flag, so candle and gap logic skips them.
    """
    key = _cache_key(tickers, start, end, version="ohlcv2")
    paths = {f: CACHE_DIR / f"{f}_{key}.csv.gz" for f in _OHLC_FIELDS}
    if use_cache and all(pth.exists() for pth in paths.values()):
        frames = {f: pd.read_csv(pth, index_col=0, parse_dates=True) for f, pth in paths.items()}
        frames["repaired"] = frames["repaired"].astype(bool)
        return PriceData(frames["close"], frames["volume"], frames["open"], frames["high"],
                         frames["low"], frames["repaired"])

    import yfinance as yf

    raw = yf.download(tickers, start=start, end=end, auto_adjust=True,
                      progress=False, group_by="column", threads=True)
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo Finance returned no data. Check network access.")
    frames = {}
    for f in ("Open", "High", "Low", "Close", "Volume"):
        if isinstance(raw.columns, pd.MultiIndex):
            df = raw[f].copy()
        else:
            df = raw[[f]].rename(columns={f: tickers[0]})
        df.index = pd.DatetimeIndex(df.index).tz_localize(None)
        frames[f.lower()] = df
    close = frames["close"].dropna(how="all")
    keep = [t for t in close.columns if close[t].notna().sum() >= min_obs]
    dropped = sorted(set(close.columns) - set(keep))
    if dropped:
        warnings.warn(f"Dropped tickers with < {min_obs} observations: {dropped}")
    out = {f: frames[f].reindex(close.index)[keep] for f in ("open", "high", "low", "close", "volume")}
    filled = out["close"].ffill(limit=5)
    repaired = out["close"].isna() & filled.notna()
    out["close"] = filled
    for f in ("open", "high", "low"):
        out[f] = out[f].mask(repaired, filled)
    out["volume"] = out["volume"].mask(repaired)
    out["repaired"] = repaired
    for f, pth in paths.items():
        _atomic_csv(out[f], pth)
    return PriceData(out["close"], out["volume"], out["open"], out["high"], out["low"],
                     out["repaired"])


def download_prices(tickers: list[str], start: str = "2005-01-01",
                    end: str | None = None, use_cache: bool = True,
                    min_obs: int = 300, ohlc: bool = False) -> PriceData:
    """Download adjusted daily closes and volumes (and, with `ohlc`, open/high/low)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if ohlc:
        return _download_ohlc(tickers, start, end, use_cache, min_obs)
    key = _cache_key(tickers, start, end)
    c_path, v_path = CACHE_DIR / f"close_{key}.csv.gz", CACHE_DIR / f"volume_{key}.csv.gz"
    if use_cache and c_path.exists() and v_path.exists():
        close = pd.read_csv(c_path, index_col=0, parse_dates=True)
        volume = pd.read_csv(v_path, index_col=0, parse_dates=True)
        return PriceData(close, volume)

    import yfinance as yf  # imported lazily so tests run without it

    raw = yf.download(tickers, start=start, end=end, auto_adjust=True,
                      progress=False, group_by="column", threads=True)
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo Finance returned no data. Check network access.")
    if isinstance(raw.columns, pd.MultiIndex):
        close, volume = raw["Close"].copy(), raw["Volume"].copy()
    else:  # single ticker
        close = raw[["Close"]].rename(columns={"Close": tickers[0]})
        volume = raw[["Volume"]].rename(columns={"Volume": tickers[0]})
    close.index = pd.DatetimeIndex(close.index).tz_localize(None)
    volume.index = close.index
    close = close.dropna(how="all")
    volume = volume.reindex(close.index)

    keep = [t for t in close.columns if close[t].notna().sum() >= min_obs]
    dropped = sorted(set(close.columns) - set(keep))
    if dropped:
        warnings.warn(f"Dropped tickers with < {min_obs} observations: {dropped}")
    close, volume = close[keep], volume[keep]
    # Forward-fill short gaps (exchange holidays across markets), never backfill.
    close = close.ffill(limit=5)

    _atomic_csv(close, c_path)
    _atomic_csv(volume, v_path)
    return PriceData(close, volume)


def download_series(ticker: str, start: str = "2005-01-01",
                    use_cache: bool = True) -> pd.Series:
    data = download_prices([ticker], start=start, use_cache=use_cache, min_obs=50)
    return data.close.iloc[:, 0].rename(ticker)


# --------------------------------------------------------------------------- #
# FRED (Federal Reserve Economic Data)
# --------------------------------------------------------------------------- #

FRED_SERIES = {
    "T10Y2Y": "10y minus 2y Treasury spread (yield-curve slope)",
    "T10Y3M": "10y minus 3m Treasury spread",
    "BAMLH0A0HYM2": "ICE BofA US high-yield option-adjusted spread",
    "DGS10": "10y Treasury yield",
    "DTB3": "3m Treasury bill rate",
}


def fetch_fred(series_id: str, start: str = "2000-01-01",
               use_cache: bool = True) -> pd.Series:
    """Fetch a FRED series as a float Series (no API key needed)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"fred_{series_id}.csv"
    if use_cache and path.exists() and (pd.Timestamp.now() - pd.Timestamp(path.stat().st_mtime, unit="s")).days < 1:
        text = path.read_text()
    else:
        import requests
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        text = resp.text
        path.write_text(text)
    df = pd.read_csv(io.StringIO(text), na_values=["."])
    s = pd.Series(pd.to_numeric(df.iloc[:, 1], errors="coerce").to_numpy(),
                  index=pd.to_datetime(df.iloc[:, 0]), name=series_id)
    return s[s.index >= pd.Timestamp(start)].dropna()


def fetch_fred_bundle(start: str = "2000-01-01") -> dict[str, pd.Series]:
    out = {}
    for sid in ("T10Y2Y", "BAMLH0A0HYM2"):
        try:
            out[sid] = fetch_fred(sid, start)
        except Exception as exc:  # network failures should not kill a run
            warnings.warn(f"FRED {sid} unavailable: {exc}")
    return out


# --------------------------------------------------------------------------- #
# Synthetic data (offline testing and sanity checks)
# --------------------------------------------------------------------------- #

def _clean_series(s: pd.Series, spike: float = 0.30, max_drop: float = -0.35
                  ) -> tuple[pd.Series, list[pd.Timestamp], pd.Series, list[str]]:
    """Clean one close series. Returns (cleaned, bad-tick dates, factor, log).

    `factor` is the cumulative back-adjustment applied to each date (1.0 where
    nothing was changed), so open, high and low can be scaled identically.
    """
    col = s.name
    s = s.copy()
    factor = pd.Series(1.0, index=s.index)
    bad: list[pd.Timestamp] = []
    log: list[str] = []
    valid = s.dropna()
    if len(valid) < 3:
        return s, bad, factor, log
    # 1. reversing spikes
    for _ in range(3):
        r = valid / valid.shift(1) - 1
        fixed = False
        for i in np.flatnonzero((r.abs() > spike).to_numpy()):
            for k in range(1, 4):
                if i + k >= len(valid):
                    break
                if abs(valid.iloc[i + k] / valid.iloc[i - 1] - 1) < 0.15:
                    log.append(f"{col}: bad tick {valid.index[i].date()} ({r.iloc[i]:+.0%}) removed")
                    bad.extend(valid.index[i:i + k])
                    valid.iloc[i:i + k] = np.nan
                    fixed = True
                    break
        valid = valid.ffill()
        if not fixed:
            break
    # 2. persistent drops = unadjusted corporate actions
    r = valid / valid.shift(1) - 1
    for i in np.flatnonzero((r < max_drop).to_numpy()):
        f = valid.iloc[i] / valid.iloc[i - 1]
        valid.iloc[:i] = valid.iloc[:i] * f
        factor.loc[factor.index < valid.index[i]] *= f
        log.append(f"{col}: {valid.index[i].date()} drop of {f - 1:+.0%} treated as a "
                   f"demerger/unadjusted corporate action; earlier prices scaled by {f:.3f}")
    s.loc[valid.index] = valid
    return s, bad, factor, log


def clean_prices(close: pd.DataFrame | pd.Series, spike: float = 0.30,
                 max_drop: float = -0.35) -> tuple[pd.DataFrame | pd.Series, list[str]]:
    """Repair two common faults in free price data.

    1. **Bad ticks**: a jump of more than `spike` that reverses within three
       days (for example NIFTYBEES.NS on 2019-12-19: -90% then +897%). The bad
       prices are dropped and forward-filled.
    2. **Unadjusted demergers**: Yahoo adjusts splits and bonuses but often
       not demergers, which then look like crashes (Tata Motors -40% on
       2025-10-14, Vedanta -65% on 2026-04-30). A one-day fall below
       `max_drop` that does not reverse is treated as a corporate action and
       the earlier history is scaled down, as if the spun-off shares were
       reinvested. A genuine one-day crash of that size in a large cap would
       also be smoothed away, so every repair is logged for review.
    """
    is_series = isinstance(close, pd.Series)
    df = close.to_frame() if is_series else close.copy()
    log: list[str] = []
    for col in df.columns:
        cleaned, _, _, lg = _clean_series(df[col].rename(col), spike, max_drop)
        df[col] = cleaned
        log += lg
    return (df.iloc[:, 0] if is_series else df), log


def sanitize_ohlc(data: PriceData, max_wick: float = 0.25) -> tuple[PriceData, list[str]]:
    """Make every bar internally consistent: L <= min(O, C) <= max(O, C) <= H.

    * O, H or L missing or <= 0 while the close is valid: O = H = L = C.
    * Wicks more than `max_wick` (25%) beyond the body are clipped; NSE's
      widest circuit band is 20%, so anything larger is a bad print.
    * An open more than 25% from the prior close while the close moved less
      than 15% is a bad open: set to the prior close.
    Every touched bar is flagged in `repaired`.
    """
    if not data.has_ohlc:
        return data, []
    c = data.close
    o, h, l = data.open.copy(), data.high.copy(), data.low.copy()
    rep = (data.repaired.copy() if data.repaired is not None
           else pd.DataFrame(False, index=c.index, columns=c.columns))
    bad = c.notna() & (o.isna() | h.isna() | l.isna() | (o <= 0) | (h <= 0) | (l <= 0))
    o, h, l = o.mask(bad, c), h.mask(bad, c), l.mask(bad, c)
    pc = c.shift(1)
    bad_open = ((o / pc - 1).abs() > 0.25) & ((c / pc - 1).abs() < 0.15)
    o = o.mask(bad_open, pc)
    top, bot = np.maximum(o, c), np.minimum(o, c)
    h2 = np.minimum(np.maximum(h, top), top * (1 + max_wick))
    l2 = np.maximum(np.minimum(l, bot), bot / (1 + max_wick))
    clipped = ((h2 - h).abs() > 1e-9 * c.abs()) | ((l2 - l).abs() > 1e-9 * c.abs())
    flag = (bad | bad_open | clipped) & c.notna()
    log = [f"sanitize_ohlc: {int(flag.values.sum())} bars fixed "
           f"({int(bad.values.sum())} missing, {int(bad_open.values.sum())} bad opens, "
           f"{int((clipped & ~bad).values.sum())} clipped wicks)"]
    return PriceData(c, data.volume, o, h2, l2, rep | flag), log


def clean_ohlcv(data: PriceData, spike: float = 0.30, max_drop: float = -0.35
                ) -> tuple[PriceData, list[str]]:
    """`clean_prices` applied consistently to all four prices.

    Bad-tick dates get O = H = L = C = the repaired close and no volume; a
    demerger factor multiplies O, H, L and C alike, so no fake gap appears.
    Volume is not rescaled (the close-only path never did). Invariant:
    `clean_ohlcv(d)[0].close` equals `clean_prices(d.close)[0]`.
    """
    close = data.close.copy()
    o = data.open.copy() if data.open is not None else None
    h = data.high.copy() if data.high is not None else None
    l = data.low.copy() if data.low is not None else None
    vol = data.volume.copy() if data.volume is not None else None
    rep = (data.repaired.copy() if data.repaired is not None
           else pd.DataFrame(False, index=close.index, columns=close.columns))
    log: list[str] = []
    for col in close.columns:
        cleaned, bad, factor, lg = _clean_series(close[col].rename(col), spike, max_drop)
        close[col] = cleaned
        log += lg
        if o is not None:
            for df in (o, h, l):
                df[col] = df[col] * factor
            if bad:
                for df in (o, h, l):
                    df.loc[bad, col] = cleaned.loc[bad]
                if vol is not None:
                    vol.loc[bad, col] = np.nan
                rep.loc[bad, col] = True
            changed = factor.index[(factor.diff().fillna(0) != 0).to_numpy()]
            rep.loc[changed, col] = True
    return PriceData(close, vol, o, h, l, rep), log


def resample_ohlc(data: PriceData, rule: str = "W-FRI") -> PriceData:
    """Weekly ("W-FRI") or monthly ("ME") bars from completed periods only.

    Each bar is stamped on the last trading day it contains; the current,
    unfinished period is dropped, so a bar never includes days after its stamp.
    """
    c = data.close
    groups = c.index.to_series().resample(rule).max().dropna()
    stamp = c.index.to_series().resample(rule).transform("max")
    last_day = c.index[-1]
    complete = groups[groups < last_day] if rule.startswith("W") or rule in ("ME", "M") else groups
    agg = {}
    agg["close"] = c.groupby(stamp).last()
    if data.has_ohlc:
        agg["open"] = data.open.groupby(stamp).first()
        agg["high"] = data.high.groupby(stamp).max()
        agg["low"] = data.low.groupby(stamp).min()
    if data.volume is not None:
        agg["volume"] = data.volume.groupby(stamp).sum(min_count=1)
    keep = pd.DatetimeIndex(complete.values)
    out = {k: v.reindex(keep) for k, v in agg.items()}
    return PriceData(out["close"], out.get("volume"), out.get("open"), out.get("high"), out.get("low"))


def synthetic_prices(n_assets: int = 40, n_days: int = 252 * 10, seed: int = 0,
                     signal: float = 1.0, ohlc: bool = True
                     ) -> tuple[PriceData, pd.Series, dict[str, str]]:
    """Simulate a market in which momentum genuinely exists.

    Each asset's expected daily return follows a slow AR(1) process, so assets
    that have done well recently tend to keep doing well. `signal` scales the
    strength of that persistence (0 = pure noise market, where no model should
    find an edge). Returns (prices, benchmark, sectors).
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2012-01-02", periods=n_days)
    tickers = [f"SYN{i:02d}" for i in range(n_assets)]

    phi = 0.997
    mu_scale = 0.0006 * signal
    mu = np.zeros((n_days, n_assets))
    mu[0] = rng.normal(0, mu_scale, n_assets)
    shocks = rng.normal(0, mu_scale * np.sqrt(1 - phi ** 2), (n_days, n_assets))
    for t in range(1, n_days):
        mu[t] = phi * mu[t - 1] + shocks[t]

    market = rng.normal(0.0003, 0.011, n_days)
    beta = rng.uniform(0.6, 1.4, n_assets)
    idio_vol = rng.uniform(0.010, 0.025, n_assets)
    rets = mu + market[:, None] * beta + rng.normal(0, 1, (n_days, n_assets)) * idio_vol
    close = pd.DataFrame(100 * np.exp(np.cumsum(np.log1p(rets), axis=0)),
                         index=dates, columns=tickers)
    volume = pd.DataFrame(rng.lognormal(14, 0.5, (n_days, n_assets)),
                          index=dates, columns=tickers)
    bench = pd.Series(100 * np.cumprod(1 + market), index=dates, name="BENCH")
    sector_names = ["Tech", "Financials", "Health", "Energy", "Materials", "Staples"]
    sectors = {t: sector_names[i % len(sector_names)] for i, t in enumerate(tickers)}
    if not ohlc:
        return PriceData(close, volume), bench, sectors
    # Open/high/low from a separate generator, so close and volume stay
    # identical for a given seed. They carry no information about future
    # closes: with signal=0 no technical feature should find an edge.
    rng2 = np.random.default_rng([seed, 1])
    logr = np.log(close / close.shift(1)).fillna(0.0).to_numpy()
    sig = idio_vol[None, :]
    z1, z2, z3 = (rng2.normal(0, 1, (n_days, n_assets)) for _ in range(3))
    prev = close.shift(1).bfill().to_numpy()
    o = prev * np.exp(0.3 * logr + 0.3 * sig * z1)
    c = close.to_numpy()
    h = np.maximum(o, c) * np.exp(np.abs(0.5 * sig * z2))
    lo = np.minimum(o, c) * np.exp(-np.abs(0.5 * sig * z3))
    mk = lambda a: pd.DataFrame(a, index=dates, columns=tickers)  # noqa: E731
    return (PriceData(close, volume, mk(o), mk(h), mk(lo),
                      pd.DataFrame(False, index=dates, columns=tickers)), bench, sectors)
