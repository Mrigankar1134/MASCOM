"""Performance and forecast-quality statistics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def perf_stats(daily: pd.Series, periods: int = 252) -> dict[str, float]:
    r = daily.dropna()
    if len(r) < 2:
        return {}
    nav = (1 + r).cumprod()
    years = len(r) / periods
    cagr = nav.iloc[-1] ** (1 / years) - 1
    vol = r.std() * np.sqrt(periods)
    downside = r.clip(upper=0).std() * np.sqrt(periods)
    dd = nav / nav.cummax() - 1
    monthly = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    return {
        "CAGR": cagr,
        "Volatility": vol,
        "Sharpe": (r.mean() * periods) / vol if vol > 0 else np.nan,
        "Sortino": (r.mean() * periods) / downside if downside > 0 else np.nan,
        "MaxDrawdown": dd.min(),
        "Calmar": cagr / abs(dd.min()) if dd.min() < 0 else np.nan,
        "MonthlyHitRate": (monthly > 0).mean(),
        "WorstMonth": monthly.min(),
        "BestMonth": monthly.max(),
        "Years": years,
    }


def spearman(a: pd.Series, b: pd.Series) -> float:
    df = pd.concat([a, b], axis=1).dropna()
    if len(df) < 5:
        return np.nan
    return float(np.corrcoef(df.iloc[:, 0].rank(), df.iloc[:, 1].rank())[0, 1])


def information_coefficients(pred: pd.DataFrame, realized: pd.Series,
                             cols: tuple[str, ...] = ("score", "ml_score", "book_score")) -> pd.DataFrame:
    """Per-date rank correlation between each forecast and realised returns."""
    rows = {}
    for date, grp in pred.groupby(level="date"):
        real = realized.reindex(grp.index)
        rows[date] = {c: spearman(grp[c], real) for c in cols if c in grp}
    return pd.DataFrame(rows).T


def ic_summary(ic: pd.DataFrame) -> pd.DataFrame:
    out = {}
    for c in ic:
        s = ic[c].dropna()
        if len(s) < 3:
            continue
        out[c] = {
            "mean_IC": s.mean(),
            "IC_tstat": s.mean() / (s.std() / np.sqrt(len(s))) if s.std() > 0 else np.nan,
            "IC_positive_share": (s > 0).mean(),
            "periods": len(s),
        }
    return pd.DataFrame(out).T


def quantile_spread(pred: pd.DataFrame, realized: pd.Series, col: str = "score",
                    q: int = 5) -> pd.Series:
    """Mean realised return by forecast quintile (Q1 worst ... Q5 best)."""
    df = pd.DataFrame({"s": pred[col], "r": realized.reindex(pred.index)}).dropna()
    df["bucket"] = df.groupby(level="date")["s"].transform(
        lambda x: pd.qcut(x.rank(method="first"), q, labels=False) + 1 if len(x) >= q else np.nan)
    return df.groupby("bucket")["r"].mean()
