"""Price-volume formulas from "101 Formulaic Alphas" (Kakushadze, 2016), daily bars.

Twelve of the 101, chosen because they need only open, high, low, close and
volume (the paper's VWAP is approximated by the typical price (H+L+C)/3) and
because they are not near-copies of features the model already has. The paper
designed them for holding periods of about a day; here each is averaged over
the last 10 sessions so it describes the recent pattern rather than one bar,
which suits 1-month and 3-month horizons better. Formulas are numbered as in
the paper. Everything looks backwards from the close at t.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

ALPHA_FEATURES = ["a002", "a003", "a006", "a012", "a033", "a034", "a038", "a041", "a053", "a054", "a101", "a004"]
SMOOTH = 10


def _rank(x: pd.DataFrame) -> pd.DataFrame:
    return x.rank(axis=1, pct=True)


def _corr(a: pd.DataFrame, b: pd.DataFrame, n: int) -> pd.DataFrame:
    return a.rolling(n, min_periods=max(3, n - 2)).corr(b)


def _ts_rank(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).rank(pct=True)


def formulaic_alphas(data) -> dict[str, pd.DataFrame]:
    c = data.close.astype(float)
    o = (data.open if data.open is not None else c.shift(1)).astype(float)
    h = (data.high if data.high is not None else c).astype(float)
    lo = (data.low if data.low is not None else c).astype(float)
    v = data.volume.astype(float).replace(0, np.nan)
    ret = c.pct_change()
    vwap = (h + lo + c) / 3
    with np.errstate(divide="ignore", invalid="ignore"):
        a = {
            # 2: -corr(rank(delta(log volume, 2)), rank((close - open) / open), 6)
            "a002": -_corr(_rank(np.log(v).diff(2)), _rank((c - o) / o), 6),
            # 3: -corr(rank(open), rank(volume), 10)
            "a003": -_corr(_rank(o), _rank(v), 10),
            # 6: -corr(open, volume, 10)
            "a006": -_corr(o, v, 10),
            # 12: sign(delta(volume, 1)) * -delta(close, 1), scaled by price
            "a012": np.sign(v.diff()) * -(c.diff() / c.shift()),
            # 33: rank(-(1 - open / close))
            "a033": _rank(-(1 - o / c)),
            # 34: rank((1 - rank(stddev(ret, 2) / stddev(ret, 5))) + (1 - rank(delta(close, 1))))
            "a034": _rank((1 - _rank(ret.rolling(2).std() / ret.rolling(5).std())) + (1 - _rank(c.diff()))),
            # 38: -rank(ts_rank(close, 10)) * rank(close / open)
            "a038": -_rank(_ts_rank(c, 10)) * _rank(c / o),
            # 41: sqrt(high * low) - vwap, scaled by price
            "a041": (np.sqrt(h * lo) - vwap) / c,
            # 53: -delta(((close - low) - (high - close)) / (close - low), 9)
            "a053": -(((c - lo) - (h - c)) / (c - lo).where((c - lo) > 0)).clip(-50, 50).diff(9),
            # 54: -((low - close) * open^5) / ((low - high) * close^5)
            "a054": -((lo - c) * (o / c) ** 5) / (lo - h).where(h > lo),
            # 101: (close - open) / (high - low + 0.001 * close)
            "a101": (c - o) / ((h - lo) + 0.001 * c),
            # 4: -ts_rank(rank(low), 9)
            "a004": -_ts_rank(_rank(lo), 9),
        }
    out = {}
    for k, x in a.items():
        x = x.replace([np.inf, -np.inf], np.nan)
        out[k] = x.rolling(SMOOTH, min_periods=SMOOTH // 2).mean()
    return out
