"""Portfolio construction and risk management.

Book principles encoded here:
  * "In equity income, diversification is the only free lunch" (p11) and
    "no single asset class carried portfolios" (p2): a minimum number of
    holdings, a per-stock cap and a per-sector cap.
  * Concentration risk (p7: top 10 stocks ~35-40% of the S&P 500): the caps
    stop a handful of mega-caps dominating.
  * "Sized with its volatility in mind" (p40) and "be honest about drawdowns"
    (p43): inverse-volatility weights, then portfolio volatility targeting.
  * Flags from the fundamental screen (dividend traps, concept stocks) are
    hard exclusions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import Config


def _cap_weights(w: pd.Series, cap: float, iters: int = 50) -> pd.Series:
    """Cap each weight at `cap`, redistributing the excess pro rata."""
    total = w.sum()
    w = w / total
    if cap * len(w) < 1:          # cap infeasible: fall back to equal weight
        return pd.Series(1 / len(w), index=w.index)
    for _ in range(iters):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        under = ~over & (w < cap)
        if not under.any():
            break
        w[under] += excess * w[under] / w[under].sum()
    return w * min(total, 1.0) if total < 1 else w


def _cap_sectors(w: pd.Series, sectors: dict[str, str], cap: float, iters: int = 50) -> pd.Series:
    """Scale sectors above `cap` down and spread the excess over the others."""
    w = w.copy()
    sec = pd.Series({t: sectors.get(t, "Other") for t in w.index})
    for _ in range(iters):
        totals = w.groupby(sec).sum()
        over = totals[totals > cap + 1e-9]
        if over.empty:
            break
        for s, tot in over.items():
            names = sec[sec == s].index
            w[names] *= cap / tot
        free = sec[~sec.isin(over.index)].index
        deficit = 1 - w.sum()
        if len(free) == 0 or w[free].sum() == 0:
            break
        w[free] += deficit * w[free] / w[free].sum()
    return w


def _pick(scores: pd.Series, n: int, sectors: dict[str, str] | None,
          sector_cap: float) -> list[str]:
    """Best `n` names, at most floor(sector_cap * n) from any one sector."""
    ranked = scores.sort_values(ascending=False).index
    if not sectors:
        return list(ranked[:n])
    per_sector = max(1, int(np.floor(sector_cap * n + 1e-9)))
    counts: dict[str, int] = {}
    picks = []
    for t in ranked:
        sec = sectors.get(t, "Other")
        if counts.get(sec, 0) < per_sector:
            picks.append(t)
            counts[sec] = counts.get(sec, 0) + 1
        if len(picks) == n:
            break
    return picks


def select_and_weight(scores: pd.Series, vols: pd.Series, cfg: Config,
                      sectors: dict[str, str] | None = None,
                      exclude: set[str] | None = None) -> pd.Series:
    """Top-N names by score, inverse-volatility weighted, with stock and sector caps.

    Weights sum to 1 when the caps can be met; otherwise the part that cannot
    be placed without breaking a cap stays in cash (sum < 1). Caps are never
    violated.
    """
    s = scores.dropna()
    if exclude:
        s = s[~s.index.isin(exclude)]
    if s.empty:
        return pd.Series(dtype=float)
    picks = _pick(s, cfg.top_n, sectors, cfg.sector_cap)
    v = vols.reindex(picks).astype(float)
    v = v.fillna(v.median() if v.notna().any() else 0.25).clip(lower=0.05)
    w = 1.0 / v
    w = _cap_weights(w / w.sum(), cfg.max_weight)
    if sectors:
        for _ in range(10):
            w = _cap_weights(_cap_sectors(w, sectors, cfg.sector_cap), cfg.max_weight)
        # Hard enforcement: anything still over a cap is scaled down into cash.
        sec = pd.Series({t: sectors.get(t, "Other") for t in w.index})
        totals = w.groupby(sec).sum()
        scale = (cfg.sector_cap / totals).clip(upper=1.0)
        w = w * sec.map(scale)
    return w.clip(lower=0, upper=cfg.max_weight)


def vol_target_scale(weights: pd.Series, returns: pd.DataFrame, target: float | None,
                     lookback: int = 63) -> float:
    """Scale (<= 1) that brings forecast portfolio volatility down to `target`."""
    if target is None or weights.empty:
        return 1.0
    hist = returns[weights.index].iloc[-lookback:].fillna(0.0)
    if len(hist) < 20:
        return 1.0
    cov = hist.cov().to_numpy() * 252
    w = weights.to_numpy()
    vol = float(np.sqrt(max(w @ cov @ w, 0)))
    return float(min(1.0, target / vol)) if vol > 0 else 1.0
