"""Intraday tracker: features use only bars up to the snapshot; labels are the future."""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantmodel import intraday as I
from quantmodel import tracker as TR


def _bars(n_days=30, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2026-01-05", periods=n_days)
    idx = pd.DatetimeIndex([d + pd.Timedelta(hours=9, minutes=15 + 5 * k) for d in days for k in range(75)])
    cols = [f"S{i}.NS" for i in range(20)] + [I.INDEX]
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.002, (len(idx), len(cols))), axis=0)), index=idx, columns=cols)
    o = c.shift(1).fillna(100.0)
    return {"open": o, "high": np.maximum(o, c) * 1.001, "low": np.minimum(o, c) * 0.999, "close": c,
            "volume": pd.DataFrame(rng.lognormal(10, 0.3, c.shape), index=idx, columns=cols)}


def test_snapshot_features_ignore_later_bars():
    bars = _bars()
    day = bars["close"].index.normalize()[-1]
    full = TR.build(bars, [day])
    k = TR.SNAP_K[3]                                     # 11:15 snapshot
    cut = {f: v[v.index <= day + pd.Timedelta(hours=9, minutes=15 + 5 * k)] for f, v in bars.items()}
    part = TR.build(cut, [day], partial_day=day, upto_k=k)
    a = full[full["minute"] == (k + 1) * 5].set_index("ticker")
    b = part.set_index("ticker")
    for f in TR.FEATURES + ["price"]:
        assert np.allclose(a[f].to_numpy(float), b.loc[a.index, f].to_numpy(float), equal_nan=True), f


def test_labels_are_excess_over_nifty():
    bars = _bars()
    day = bars["close"].index.normalize()[-1]
    rows = TR.build(bars, [day])
    r = rows[(rows["minute"] == 30)].iloc[0]
    c = bars["close"][bars["close"].index.normalize() == day]
    fwd = c[r["ticker"]].iloc[-1] / c[r["ticker"]].iloc[5] - 1
    nf = c[I.INDEX].iloc[-1] / c[I.INDEX].iloc[5] - 1
    assert r["exc"] == pytest_approx(fwd - nf)


def pytest_approx(x):
    import pytest
    return pytest.approx(x)


def test_train_uses_only_earlier_sessions(monkeypatch):
    bars = _bars(n_days=40)
    days = sorted(set(bars["close"].index.normalize()))
    monkeypatch.setattr(TR, "TRAIN_SESSIONS", 20)
    monkeypatch.setattr(TR, "MIN_TRAIN_ROWS", 1000)
    m = TR.train(bars, days[-1])
    assert pd.Timestamp(m.trained_through) < days[-1]
