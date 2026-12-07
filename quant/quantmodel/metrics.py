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


def india_after_tax(daily: pd.Series, stcg: float = 0.20, ltcg: float = 0.125,
                    realised: bool = True) -> float:
    """Approximate after-tax CAGR for an Indian resident investor.

    * `realised=True` (a strategy that rebalances monthly): almost every
      position is held under 12 months, so each financial year's (April-March)
      net gain is taxed as short-term capital gain at `stcg`, with losses
      carried forward against later gains (the law allows 8 years). Tax is paid
      out of the portfolio at year end.
    * `realised=False` (buy and hold, e.g. a NIFTY ETF): one long-term gain
      taxed at `ltcg` when sold at the end.

    Ignores the Rs 1.25 lakh LTCG exemption, surcharge and cess, and treats
    every gain as realised. It is a yardstick for the tax drag of turnover,
    not tax advice.
    """
    daily = daily.dropna()
    if daily.empty:
        return float("nan")
    years = (daily.index[-1] - daily.index[0]).days / 365.25
    if years <= 0:
        return float("nan")
    if not realised:
        growth = float((1 + daily).prod())
        after = 1 + (growth - 1) * (1 - ltcg) if growth > 1 else growth
        return after ** (1 / years) - 1
    fy = daily.index.year - (daily.index.month < 4)        # Indian financial year
    value, carry = 1.0, 0.0
    for _, r in daily.groupby(fy):
        start = value
        value *= float((1 + r).prod())
        gain = value - start
        if gain < 0:
            carry += -gain
            continue
        offset = min(carry, gain)
        carry -= offset
        value -= stcg * (gain - offset)
    return value ** (1 / years) - 1
