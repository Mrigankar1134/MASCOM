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


def test_live_snapshot_on_a_complete_session_records_one_moment():
    bars = _bars()
    day = bars["close"].index.normalize()[-1]
    rows = TR.build(bars, [day], partial_day=day, upto_k=70)      # 15:10, session already complete
    assert set(rows["minute"]) == {355}
    assert "exc" not in rows.columns                              # no outcome attached to a live prediction


def test_store_fields_share_rows_and_session_hours(tmp_path, monkeypatch):
    from quantmodel import intraday as I
    bars = _bars(n_days=2)
    extra = bars["close"].index[-1] + pd.Timedelta(minutes=5)     # a 15:30 bar
    monkeypatch.setattr(I, "STORE", tmp_path)
    vol = bars["volume"].copy()
    vol.loc[extra] = 1.0                                          # one field has an extra row
    I.merge_into_store({**bars, "volume": vol})
    out = I.load_store()
    assert all(v.index.equals(out["close"].index) for v in out.values())
    assert out["close"].index.max().strftime("%H:%M") == "15:25"


def test_centering_keeps_ranks_and_moves_the_mean_to_half():
    df = pd.DataFrame({"date": pd.Timestamp("2026-01-05"), "minute": [330] * 5,
                       "pclose": [0.47, 0.30, 0.25, 0.20, 0.17]})
    c = TR.center_logits(df, "pclose")
    assert list(c.rank()) == list(df["pclose"].rank())
    lg = np.log(c / (1 - c))
    assert abs(lg.mean()) < 1e-9 and c.iloc[0] > 0.5                  # the top pick is back above 0.50


def test_records_score_tiers_against_the_average_stock():
    m = pd.DataFrame({"date": pd.Timestamp("2026-01-05"), "minute": 330, "ticker": list("ABCDEFGHIJ"),
                      "price": 1.0, "pclose": np.linspace(0.6, 0.2, 10), "tierclose": list(range(10, 0, -1)),
                      "exc": [0.004, 0.003, 0, 0, 0, 0, 0, 0, -0.001, -0.002], "p60": 0.5, "ex60": 0.0})
    r = TR.records(m)
    assert r.loc[r["ticker"] == "A", "right_tier"].item() == 1          # top tier beat the average
    assert r.loc[r["ticker"] == "J", "right_tier"].item() == 1          # bottom tier lagged it
    assert np.isnan(r.loc[r["ticker"] == "E", "right_tier"].item())     # middle tier: no call
    late = TR.records(m.assign(minute=355))                              # 15:10
    assert not late["tradable"].any()


def test_multi_day_uses_one_observation_per_day(monkeypatch):
    bars = _bars(n_days=50)
    monkeypatch.setattr(TR, "TRAIN_SESSIONS", 20)
    monkeypatch.setattr(TR, "MIN_TRAIN_ROWS", 1000)
    rec = TR.backtest(bars, sessions=10, refit_every=5)
    out = TR.multi_day(rec)
    assert int(out["summary"]["days"].iloc[0]) == rec["date"].nunique() == 10
    assert set(out["by_time"].index) <= {TR._snap_time(m) for m in TR.SNAP_MIN}


def test_partial_bar_is_dropped():
    import pandas as pd

    from quantmodel.tracker import completed_only
    idx = pd.date_range("2026-12-09 09:15", periods=8, freq="5min")     # 09:15 ... 09:50
    live = {"close": pd.DataFrame({"A": range(8)}, index=idx)}
    out = completed_only(live, pd.Timestamp("2026-12-09 09:46"))
    assert out["close"].index[-1] == pd.Timestamp("2026-12-09 09:40")  # the 09:45 bar is still forming


def test_gap_up_gets_a_capped_limit():
    from quantmodel.tracker import timing_advice
    a = timing_advice(gap_atr=2.0, k_atr=0.3, tier=8, price=104.0, gap=0.04, dso=0.0, atr=0.02)
    assert a.startswith("gap-up: limit at ₹101.00")
    assert timing_advice(0.2, 2.0, 3, 100.0, 0.0, 0.03, 0.015).startswith("wait for the afternoon")
    assert timing_advice(0.2, 0.5, 3, 100.0, 0.0, 0.01, 0.015) == "fine to buy"


def test_sell_timing_mirrors_buy_timing():
    from quantmodel.tracker import sell_timing_advice
    assert sell_timing_advice(0.2, 1).startswith("sell this morning")
    assert sell_timing_advice(1.4, 5).startswith("sell this morning")
    assert sell_timing_advice(0.1, 9).startswith("strong intraday")
    assert sell_timing_advice(0.1, 5) == "fine to sell"
