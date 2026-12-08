"""Intraday model: costs, barrier logic and no look-ahead."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantmodel import intraday as I


def test_round_trip_cost_at_one_lakh():
    c = I.round_trip_cost(100_000, entry_minute=30)
    # brokerage 0.04% + STT 0.025% + exchange 0.00594% + SEBI 0.0002% + stamp 0.003%
    # + GST 18% of (brokerage + exchange + SEBI) + slippage 0.05%
    expected = 0.0004 + 0.00025 + 0.0000594 + 0.000002 + 0.00003 + 0.18 * (0.0004 + 0.0000594 + 0.000002) + 0.0005
    assert c == pytest.approx(expected)
    assert I.round_trip_cost(100_000, entry_minute=5) == pytest.approx(expected + 0.0003)
    assert I.round_trip_cost(20_000, 30) > c            # the flat Rs 20 fee bites on small trades


def test_barrier_stop_first_and_time_exit():
    o = np.array([100, 100, 100, 100.0])
    h = np.array([100.2, 101.0, 100.1, 100.1])
    lo = np.array([99.9, 98.0, 99.9, 99.9])
    c = np.array([100, 100, 100, 100.0])
    g, out, _ = I._barrier(o, h, lo, c, 1, 3, +1, tp=0.005, sl=0.005)   # bar 1 touches both
    assert out == "stop" and g == pytest.approx(-0.005)
    g, out, _ = I._barrier(o, h, lo, c, 2, 3, -1, tp=0.05, sl=0.05)     # nothing hit: exit at open
    assert out == "time" and g == pytest.approx(0.0)


def _bars(n_days=25, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2026-01-05", periods=n_days)
    idx = pd.DatetimeIndex([d + pd.Timedelta(hours=9, minutes=15 + 5 * k) for d in days for k in range(75)])
    cols = ["AAA.NS", "BBB.NS", I.INDEX]
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.002, (len(idx), 3)), axis=0)), index=idx, columns=cols)
    o = c.shift(1).fillna(100.0)
    h, lo = np.maximum(o, c) * 1.001, np.minimum(o, c) * 0.999
    v = pd.DataFrame(rng.lognormal(10, 0.3, c.shape), index=idx, columns=cols)
    v.iloc[-74, 0] *= 5                                  # a volume spike in the last session's 09:20 bar
    h.iloc[-75, 0] *= 1.004                              # and a wide opening candle
    bars = {"open": o, "high": h, "low": lo, "close": c, "volume": v}
    ctx = {"atr": pd.DataFrame(0.02, index=days, columns=cols),
           "traded_value": pd.DataFrame(1e10, index=days, columns=cols),
           "ret_5d": pd.DataFrame(0.0, index=days, columns=cols),
           "ret_20d": pd.DataFrame(0.0, index=days, columns=cols), "vix": pd.Series(14.0, index=days)}
    return bars, ctx, days


def test_opening_volume_history_excludes_the_session():
    bars, _, days = _bars()
    hv = I._hist_volume(bars, days[-1])
    v = bars["volume"]["AAA.NS"]
    prior = v[(v.index.normalize() < days[-1]) & (v.index.normalize() >= days[-15])]
    first = prior[prior.index.time == pd.Timestamp("09:20").time()]
    assert hv[("AAA.NS", 5)] == pytest.approx(first.mean())


def test_live_setups_match_completed_session_features():
    """A setup found live (bars up to the decision) has the same features as
    the same setup found after the session: nothing after the decision is used."""
    bars, ctx, days = _bars()
    day = days[-1]
    hv = I._hist_volume(bars, day)
    full = pd.DataFrame(I.session_setups(day, bars, ctx, hv))
    assert not full.empty
    r = full.iloc[0]
    live = pd.DataFrame(I.session_setups(day, bars, ctx, hv, upto=r["decision"] + pd.Timedelta(minutes=5)))
    lr = live[(live["ticker"] == r["ticker"]) & (live["setup"] == r["setup"])].iloc[0]
    for f in ["rvol5", "rvol15", "gap_atr", "since_open", "rel_nifty", "vwap_dist_atr", "direction"]:
        assert lr[f] == pytest.approx(r[f], nan_ok=True), f


def test_batch_setups_match_single_session_scan():
    """build_setups' precomputed previous close and opening-volume history give
    the same setups as scanning one session on its own."""
    bars, ctx, days = _bars()
    batch = I.build_setups(bars, ctx)
    day = days[-1]
    single = pd.DataFrame(I.session_setups(day, bars, ctx, I._hist_volume(bars, day)))
    b = batch[batch["date"] == day].reset_index(drop=True)
    assert len(b) == len(single) > 0
    for f in ["rvol5", "rvol15", "gap_atr", "net", "direction"]:
        assert np.allclose(b[f].astype(float), single[f].astype(float), equal_nan=True), f


def test_corporate_action_adjustment_removes_a_bonus_step():
    import numpy as np
    import pandas as pd

    from quantmodel import intraday as I
    days = pd.bdate_range("2025-01-01", periods=40)
    idx = pd.DatetimeIndex([d + pd.Timedelta(minutes=9 * 60 + 15 + 5 * k) for d in days for k in range(75)])
    rng = np.random.default_rng(0)
    true = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.001, len(idx)))), index=idx)
    raw = true.copy()
    raw[idx.normalize() < days[25]] *= 1.2          # before the 1:5 bonus... a 16.7% step in raw prices
    close5 = pd.DataFrame({"A.NS": raw, "B.NS": true})
    daily = close5.groupby(close5.index.normalize()).last() * (1 + rng.normal(0, 0.002, (40, 2)))
    daily["A.NS"] = true.groupby(true.index.normalize()).last() * (1 + rng.normal(0, 0.002, 40))
    bars = {f: close5.copy() for f in I.FIELDS}
    adj = I.adjust_corporate_actions(bars, daily)
    r = adj["close"]["A.NS"]
    assert abs(r.iloc[-1] / true.iloc[-1] - 1) < 1e-9
    assert (r / true).std() < 0.01                    # the step is gone
    assert (adj["close"]["B.NS"] == true).all()       # untouched stock unchanged
