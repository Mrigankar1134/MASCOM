"""Stock-specific macro tailwinds (variant v10 in `upgrades.py`).

For each stock and each macro series (copper, Brent crude, gold, USD/INR, the US 10-year yield),
a 63-session beta of the stock's daily return to the series' previous-session move (US and LME
closes come after India's), winsorised across stocks and shrunk halfway toward the sector median.
The implied tailwind over h sessions is sum_k beta_k x (series k's move over the last h sessions).
A copper rally then lifts copper-sensitive stocks only; a weaker rupee lifts exporters only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SERIES = {"copper": "HG=F", "brent": "BZ=F", "gold": "GC=F", "usdinr": "INR=X", "us10y": "^TNX"}
MACRO_FEATURES = ["macro_tw_5", "macro_tw_21"]


def macro_moves(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Daily moves on the Indian calendar, lagged one session: returns for prices, yield change
    in percentage points (/10 from Yahoo's ^TNX quote) for the 10-year."""
    from .data import download_series
    out = {}
    for k, t in SERIES.items():
        try:
            s = download_series(t, start=str((index.min() - pd.Timedelta(days=30)).date()))
        except Exception:               # noqa: BLE001
            continue
        s = s.sort_index()
        s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
        s = s[~s.index.duplicated()]
        lvl = s.reindex(index.union(s.index)).ffill().reindex(index)
        mv = lvl.diff() / 10.0 if k == "us10y" else lvl.pct_change()
        out[k] = mv.shift(1)
    return pd.DataFrame(out)


def tailwinds(close: pd.DataFrame, sectors: dict, window: int = 63) -> dict[str, pd.DataFrame]:
    r = close.pct_change()
    m = macro_moves(close.index)
    sec = pd.Series({t: sectors.get(t, "Other") for t in close.columns})
    betas = {}
    for k in m.columns:
        x = m[k]
        mx = x.rolling(window, min_periods=40).mean()
        vx = x.rolling(window, min_periods=40).var(ddof=0)
        cov = r.mul(x, axis=0).rolling(window, min_periods=40).mean() - r.rolling(window, min_periods=40).mean().mul(mx, axis=0)
        b = cov.div(vx.replace(0, np.nan), axis=0)
        lo, hi = b.quantile(0.05, axis=1), b.quantile(0.95, axis=1)
        b = b.clip(lo, hi, axis=0)
        med = b.T.groupby(sec).transform("median").T
        betas[k] = 0.5 * b + 0.5 * med
    out = {}
    for h in (5, 21):
        tw = None
        for k in m.columns:
            move = (1 + m[k].fillna(0)).rolling(h).apply(np.prod, raw=True) - 1 if k != "us10y" else m[k].rolling(h).sum()
            part = betas[k].mul(move, axis=0)
            tw = part if tw is None else tw.add(part, fill_value=0)
        out[f"macro_tw_{h}"] = tw
    return out
