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

    def tickers(self) -> list[str]:
        return list(self.close.columns)

    def subset(self, tickers: list[str]) -> "PriceData":
        cols = [t for t in tickers if t in self.close.columns]
        vol = self.volume[cols] if self.volume is not None else None
        return PriceData(self.close[cols], vol)


# --------------------------------------------------------------------------- #
# Yahoo Finance
# --------------------------------------------------------------------------- #

def _cache_key(tickers: list[str], start: str, end: str | None) -> str:
    raw = ",".join(sorted(tickers)) + f"|{start}|{end}"
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def download_prices(tickers: list[str], start: str = "2005-01-01",
                    end: str | None = None, use_cache: bool = True,
                    min_obs: int = 300) -> PriceData:
    """Download adjusted daily closes and volumes from Yahoo Finance."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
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

    close.to_csv(c_path)
    volume.to_csv(v_path)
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

def synthetic_prices(n_assets: int = 40, n_days: int = 252 * 10, seed: int = 0,
                     signal: float = 1.0) -> tuple[PriceData, pd.Series, dict[str, str]]:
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
    return PriceData(close, volume), bench, sectors
