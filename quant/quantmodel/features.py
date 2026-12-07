"""Price-based characteristics, computed only from information available at
each date (every window looks backwards), plus forward-return labels.

Each feature maps to a published anomaly and to a principle in the guide; see
FEATURE_INFO and docs/METHODOLOGY.md.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

FEATURE_INFO: dict[str, str] = {
    "mom_12_1": "12-month return skipping the latest month (Jegadeesh-Titman momentum)",
    "mom_6_1": "6-month return skipping the latest month",
    "mom_3_1": "3-month return skipping the latest month",
    "ret_1m": "Latest 1-month return (short-term reversal)",
    "dist_52w_high": "Price relative to 52-week high (George-Hwang)",
    "trend_200": "Price relative to its 200-day average",
    "sma_50_200": "50-day vs 200-day average (trend persistence)",
    "vol_63": "3-month annualised volatility",
    "vol_252": "12-month annualised volatility",
    "downside_vol_126": "6-month downside volatility",
    "max_dd_252": "Worst peak-to-trough drawdown in the last year",
    "beta_252": "1-year beta to the benchmark (betting-against-beta)",
    "idio_vol_252": "1-year idiosyncratic volatility",
    "skew_63": "3-month return skewness (lottery / concept-stock behaviour)",
    "rsi_14": "14-day relative strength index",
    "dollar_vol_63": "log average daily traded value (liquidity / size proxy)",
    "amihud_63": "log Amihud illiquidity (|return| per dollar traded)",
}

FEATURES: list[str] = list(FEATURE_INFO)


def _rolling_max_drawdown(close: pd.DataFrame, window: int) -> pd.DataFrame:
    vals = close.to_numpy(float)
    out = np.full(vals.shape, np.nan)
    if len(vals) < window:
        return pd.DataFrame(out, index=close.index, columns=close.columns)
    with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        for j in range(vals.shape[1]):
            w = np.lib.stride_tricks.sliding_window_view(vals[:, j], window)
            dd = w / np.maximum.accumulate(w, axis=1) - 1.0
            out[window - 1:, j] = dd.min(axis=1)  # NaN if window incomplete
    return pd.DataFrame(out, index=close.index, columns=close.columns)


def _rsi(close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    diff = close.diff()
    up = diff.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-diff.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def compute_features(close: pd.DataFrame, volume: pd.DataFrame | None = None,
                     benchmark: pd.Series | None = None) -> dict[str, pd.DataFrame]:
    """Return {feature name: DataFrame(dates x tickers)} of raw characteristics."""
    close = close.astype(float)
    ret = close / close.shift(1) - 1
    logret = np.log(close).diff()
    f: dict[str, pd.DataFrame] = {}

    f["mom_12_1"] = close.shift(21) / close.shift(252) - 1
    f["mom_6_1"] = close.shift(21) / close.shift(126) - 1
    f["mom_3_1"] = close.shift(21) / close.shift(63) - 1
    f["ret_1m"] = close / close.shift(21) - 1
    f["dist_52w_high"] = close / close.rolling(252, min_periods=200).max() - 1
    sma200 = close.rolling(200, min_periods=180).mean()
    sma50 = close.rolling(50, min_periods=45).mean()
    f["trend_200"] = close / sma200 - 1
    f["sma_50_200"] = sma50 / sma200 - 1
    f["vol_63"] = logret.rolling(63, min_periods=50).std() * np.sqrt(252)
    f["vol_252"] = logret.rolling(252, min_periods=200).std() * np.sqrt(252)
    f["downside_vol_126"] = logret.clip(upper=0).rolling(126, min_periods=100).std() * np.sqrt(252)
    f["max_dd_252"] = _rolling_max_drawdown(close, 252)

    if benchmark is not None:
        b = benchmark.reindex(close.index).ffill()
        bret = b / b.shift(1) - 1
        n = 252
        mean_r = ret.rolling(n, min_periods=200).mean()
        mean_b = bret.rolling(n, min_periods=200).mean()
        cov = ret.mul(bret, axis=0).rolling(n, min_periods=200).mean() - mean_r.mul(mean_b, axis=0)
        var_b = (bret ** 2).rolling(n, min_periods=200).mean() - mean_b ** 2
        beta = cov.div(var_b, axis=0)
        var_r = (ret ** 2).rolling(n, min_periods=200).mean() - mean_r ** 2
        resid_var = (var_r - beta.pow(2).mul(var_b, axis=0)).clip(lower=0)
        f["beta_252"] = beta
        f["idio_vol_252"] = np.sqrt(resid_var * 252)
    else:
        f["beta_252"] = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
        f["idio_vol_252"] = f["vol_252"].copy()

    f["skew_63"] = logret.rolling(63, min_periods=50).skew()
    f["rsi_14"] = _rsi(close)

    if volume is not None:
        dv = (close * volume.reindex_like(close)).replace(0, np.nan)
        f["dollar_vol_63"] = np.log(dv.rolling(63, min_periods=40).mean())
        f["amihud_63"] = np.log((ret.abs() / dv).rolling(63, min_periods=40).mean() * 1e9 + 1e-12)
    else:
        nan = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
        f["dollar_vol_63"], f["amihud_63"] = nan, nan.copy()

    return {k: f[k] for k in FEATURES}


def cross_sectional_rank(df: pd.DataFrame) -> pd.DataFrame:
    """Rank each date across tickers into [-0.5, 0.5]; NaN stays NaN.

    Ranking (as in Gu, Kelly and Xiu 2020) makes features comparable across
    time and robust to outliers and to the level of the market.
    """
    r = df.rank(axis=1, pct=True)
    n = df.notna().sum(axis=1)
    # pct ranks are k/n for k = 1..n; map them onto (k-1)/(n-1) - 0.5
    return (r.sub(1.0 / n, axis=0)).mul(n / (n - 1).where(n > 1), axis=0) - 0.5


def forward_returns(close: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Return from close at t to close at t+horizon. Used only as a label."""
    return close.shift(-horizon) / close - 1


def build_panel(close: pd.DataFrame, features: dict[str, pd.DataFrame],
                dates: pd.DatetimeIndex, horizon: int,
                raw_features: frozenset[str] | set[str] = frozenset()) -> pd.DataFrame:
    """Long (date, ticker) frame: ranked features, raw features and labels.

    Labels are NaN where the forward window runs past the end of the data, so
    the same panel serves training (labelled rows) and prediction (latest rows).
    Names in `raw_features` (sparse event states such as +1/0/-1) are used as
    they are: ranking them would turn ties into date-dependent values.
    """
    tickers = list(close.columns)
    dates = pd.DatetimeIndex(sorted(set(dates)))
    idx = pd.MultiIndex.from_product([dates, tickers], names=["date", "ticker"])
    cols: dict[str, np.ndarray] = {}
    for name, frame in features.items():
        model_col = frame if name in raw_features else cross_sectional_rank(frame)
        cols[name] = model_col.reindex(dates).to_numpy().ravel()
        cols[f"raw_{name}"] = frame.reindex(dates).to_numpy().ravel()

    fwd = forward_returns(close, horizon)
    fwd_d = fwd.reindex(dates)
    cols["fwd_ret"] = fwd_d.to_numpy().ravel()
    cols["fwd_excess"] = fwd_d.sub(fwd_d.mean(axis=1), axis=0).to_numpy().ravel()
    cols["fwd_rank"] = cross_sectional_rank(fwd_d).to_numpy().ravel()
    cols["price"] = close.reindex(dates).to_numpy().ravel()

    panel = pd.DataFrame(cols, index=idx)
    # A row is usable once the stock has a price and a 12-month history.
    panel = panel[panel["price"].notna() & panel["raw_mom_12_1"].notna()]
    return panel
