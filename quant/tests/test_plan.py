"""Decision layer: caps, breadth exposure."""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantmodel import plan as PL


def test_caps_hold_for_names_and_sectors():
    raw = pd.Series([10, 5, 1, 1, 1, 1], index=list("ABCDEF"), dtype=float)
    sectors = {"A": "S1", "B": "S1", "C": "S2", "D": "S3", "E": "S4", "F": "S5"}
    w = PL.capped_weights(raw, sectors)
    assert w.max() <= PL.MAX_NAME + 1e-9
    assert w.groupby(pd.Series(sectors)).sum().max() <= PL.MAX_SECTOR + 1e-9
    assert abs(w.sum() - 1) < 1e-6


def test_narrow_rally_halves_the_sleeve():
    d = pd.Timestamp("2024-06-03")
    idx = pd.DatetimeIndex([d])
    scores = pd.Series(np.linspace(1, 0, 40), index=[f"S{i}" for i in range(40)])
    ctx = {"ret_5d": pd.DataFrame(0.0, index=idx, columns=scores.index),
           "atr": pd.DataFrame(0.02, index=idx, columns=scores.index),
           "sectors": {t: f"X{i % 8}" for i, t in enumerate(scores.index)},
           "bench": pd.Series([100.0], index=idx), "bench_high": pd.Series([101.0], index=idx),
           "breadth": pd.Series([0.3], index=idx)}
    w, sleeve = PL.basket(scores, d, "S3", ctx)
    assert sleeve == 0.5 and len(w) == PL.N_NAMES
    ctx["breadth"] = pd.Series([0.6], index=idx)
    assert PL.basket(scores, d, "S3", ctx)[1] == 1.0
