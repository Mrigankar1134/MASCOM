"""Market regime: how much equity risk to take, and which way to lean.

From the guide:
  * "Volatility isn't a bug... it's part of how markets function" (p6) and
    "be honest about drawdowns" (p43): cut exposure when the market is in a
    downtrend with elevated volatility, as trend-following studies (Faber 2007)
    and volatility-managed portfolios (Moreira & Muir 2017) suggest.
  * Rates and the yield curve drive the 2026 outlook (p7, p13, p20, p32):
    the 10y-2y slope and high-yield credit spreads from FRED.
  * Small caps outperform when rates fall (p13): small vs large relative trend.
  * The S&P 500 / commodity ratio hit a record (p29): equity vs commodity
    relative valuation as a contrarian tilt toward resources.

All inputs are lagged one day so a signal at date t uses only data known at t.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def regime_frame(bench: pd.Series, fred: dict[str, pd.Series] | None = None,
                 min_exposure: float = 0.4,
                 extras: dict[str, pd.Series] | None = None) -> pd.DataFrame:
    """Daily regime indicators and a risk multiplier in [min_exposure, 1].

    `extras` adds local-market signals:
      * "vix": an implied-volatility index (India VIX). Above 1.4x its one-year
        median counts as volatility stress, like realised vol at 1.5x.
      * "fx": local currency per USD (INR=X). A fall of more than 4% in the
        local currency over three months (-0.10) flags the foreign-outflow
        episodes that hit Indian equities in 2008, 2013, 2018 and 2022.
    """
    b = bench.dropna().astype(float)
    r = b / b.shift(1) - 1
    out = pd.DataFrame(index=b.index)
    out["above_200d"] = (b > b.rolling(200, min_periods=180).mean()).astype(float)
    out["drawdown"] = b / b.cummax() - 1
    vol21 = r.rolling(21).std() * np.sqrt(252)
    vol252 = r.rolling(252, min_periods=200).std() * np.sqrt(252)
    out["vol_21"] = vol21
    out["vol_ratio"] = vol21 / vol252

    mult = pd.Series(1.0, index=b.index)
    mult -= 0.30 * (out["above_200d"] == 0)
    vol_stress = out["vol_ratio"] > 1.5
    extras = extras or {}
    if "vix" in extras and extras["vix"] is not None:
        vix = extras["vix"].reindex(b.index).ffill()
        out["vix"] = vix
        out["vix_vs_median"] = vix / vix.rolling(252, min_periods=120).median()
        vol_stress = vol_stress | (out["vix_vs_median"] > 1.4)
    out["vol_stress"] = vol_stress.astype(float)
    mult -= 0.20 * vol_stress
    if "fx" in extras and extras["fx"] is not None:
        fx = extras["fx"].reindex(b.index).ffill()
        out["fx_3m"] = fx / fx.shift(63) - 1
        out["fx_stress"] = (out["fx_3m"] > 0.04).astype(float)
        mult -= 0.10 * out["fx_stress"]

    if fred:
        if "T10Y2Y" in fred:
            curve = fred["T10Y2Y"].reindex(b.index).ffill().shift(1)
            out["curve_10y2y"] = curve
            # Re-steepening after an inversion has historically preceded
            # recessions; treat "recently inverted and now steepening fast" as caution.
            was_inverted = (curve.rolling(252, min_periods=60).min() < 0)
            steepening = curve - curve.shift(63) > 0.5
            out["curve_warning"] = (was_inverted & steepening).astype(float)
            mult -= 0.10 * out["curve_warning"]
        if "BAMLH0A0HYM2" in fred:
            hy = fred["BAMLH0A0HYM2"].reindex(b.index).ffill().shift(1)
            out["hy_spread"] = hy
            out["hy_widening"] = (hy - hy.rolling(252, min_periods=60).mean() > 1.0).astype(float)
            mult -= 0.15 * out["hy_widening"]

    out["risk_multiplier"] = mult.clip(lower=min_exposure, upper=1.0)
    # Shift so the multiplier applied on day t uses information up to t-1.
    out["risk_multiplier"] = out["risk_multiplier"].shift(1).fillna(1.0)
    out["label"] = np.select(
        [out["risk_multiplier"] >= 0.95, out["risk_multiplier"] >= 0.7],
        ["risk-on", "neutral"], default="risk-off")
    return out


def relative_trend(a: pd.Series, b: pd.Series, window: int = 126) -> pd.Series:
    """Return of `a` relative to `b` over `window` days (positive: a leading)."""
    ratio = (a / b.reindex(a.index).ffill()).dropna()
    return ratio / ratio.shift(window) - 1


def ratio_percentile(a: pd.Series, b: pd.Series, lookback_years: int = 15) -> float:
    """Percentile of today's a/b ratio within its own history (0-1)."""
    ratio = (a / b.reindex(a.index).ffill()).dropna()
    ratio = ratio[ratio.index >= ratio.index[-1] - pd.DateOffset(years=lookback_years)]
    return float((ratio <= ratio.iloc[-1]).mean())


def regime_summary(bench: pd.Series, fred: dict[str, pd.Series] | None = None,
                   small: pd.Series | None = None, large: pd.Series | None = None,
                   commodity: pd.Series | None = None,
                   extras: dict[str, pd.Series] | None = None) -> dict[str, object]:
    rf = regime_frame(bench, fred, extras=extras)
    last = rf.iloc[-1]
    s: dict[str, object] = {
        "date": str(rf.index[-1].date()),
        "label": last["label"],
        "risk_multiplier": round(float(last["risk_multiplier"]), 2),
        "benchmark_above_200d": bool(last["above_200d"]),
        "benchmark_drawdown": round(float(last["drawdown"]), 3),
        "vol_21d_annualised": round(float(last["vol_21"]), 3),
        "vol_ratio_21d_vs_1y": round(float(last["vol_ratio"]), 2),
    }
    for col in ("curve_10y2y", "hy_spread", "vix", "vix_vs_median"):
        if col in rf and not pd.isna(rf[col].iloc[-1]):
            s[col] = round(float(rf[col].iloc[-1]), 2)
    if "fx_3m" in rf and not pd.isna(rf["fx_3m"].iloc[-1]):
        s["local_ccy_vs_usd_3m"] = round(-float(rf["fx_3m"].iloc[-1]), 3)
        s["fx_stress"] = bool(rf["fx_stress"].iloc[-1])
    if small is not None and large is not None:
        rt = relative_trend(small, large).dropna()
        if len(rt):
            s["small_vs_large_6m"] = round(float(rt.iloc[-1]), 3)
            s["size_tilt"] = "small caps leading" if rt.iloc[-1] > 0 else "large caps leading"
    if commodity is not None:
        pct = ratio_percentile(bench, commodity)
        s["equity_commodity_ratio_pctile"] = round(pct, 2)
        s["resources_tilt"] = ("commodities historically cheap vs equities (book p29)"
                               if pct > 0.9 else "no extreme")
    return s
