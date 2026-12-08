"""Multi-horizon forecasts: no look-ahead, honest calibration, honest verdicts."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantmodel import forecast as F
from quantmodel import hourly as H
from quantmodel.data import PriceData, synthetic_prices


@pytest.fixture(scope="module")
def market():
    return synthetic_prices(n_assets=30, n_days=252 * 9, seed=3, signal=3.0)


def _cut(data: PriceData, n: int) -> PriceData:
    f = lambda df: None if df is None else df.iloc[:n]  # noqa: E731
    return PriceData(f(data.close), f(data.volume), f(data.open), f(data.high), f(data.low), f(data.repaired))


def test_labels_are_the_future_returns(market):
    data, bench, _ = market
    c = data.close
    t, tk = c.index[300], c.columns[0]
    fwd, ex = F.daily_labels(data, bench, None, F.HORIZONS["1w"])
    assert fwd.at[t, tk] == pytest.approx(c[tk].iloc[305] / c[tk].iloc[300] - 1)
    b = bench.reindex(c.index)
    assert ex.at[t, tk] == pytest.approx(fwd.at[t, tk] - (b.iloc[305] / b.iloc[300] - 1))
    fwd, _ = F.daily_labels(data, bench, None, F.HORIZONS["next_session"])
    assert fwd.at[t, tk] == pytest.approx(c[tk].iloc[301] / data.open[tk].iloc[301] - 1)


def test_daily_features_do_not_look_ahead(market):
    data, bench, _ = market
    n = 900
    full = F.daily_features(data, bench)
    cut = F.daily_features(_cut(data, n), bench.iloc[:n])
    t = data.close.index[n - 1]
    for k in F.DAILY_FEATURES:
        a, b = full[k].loc[t], cut[k].loc[t]
        assert np.allclose(a.to_numpy(float), b.to_numpy(float), equal_nan=True), k


def test_training_rows_end_before_the_prediction():
    steps = pd.bdate_range("2020-01-01", periods=400)
    row_pos = np.repeat(np.arange(400), 3)
    labelled = np.ones_like(row_pos, bool)
    for hz in F.HORIZONS.values():
        pt = 380
        m = F._train_mask(row_pos, labelled, pt, hz, 252)
        assert (row_pos[m] + hz.label_end < pt).all(), hz.key
        assert len(steps)  # keep the index in scope


def test_calibration_uses_only_earlier_labels():
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2015-01-01", "2018-12-31")
    idx = pd.MultiIndex.from_product([dates, range(20)], names=["date", "ticker"])
    n = len(idx)
    raw = rng.uniform(0.3, 0.7, n)
    d = idx.get_level_values(0)
    # Until 2017 a high raw score means a win; from 2017 the relation flips.
    flip = np.where(d.year >= 2017, -1, 1)
    excess = flip * (raw - 0.5) + rng.normal(0, 0.05, n)
    oos = pd.DataFrame({"p_beat_raw": raw, "p_up_raw": raw, "excess": excess, "fwd": excess,
                        "label_end": d + pd.Timedelta(days=7)}, index=idx)
    cal = F.calibrate_rolling(oos, "Y", min_rows=1000)
    y15 = cal.loc[cal.index.get_level_values(0).year == 2015]
    assert y15["p_beat"].isna().all()                       # nothing earlier to learn from
    y17 = cal.loc[cal.index.get_level_values(0).year == 2017]
    # 2017 is calibrated on 2015-16 only, so it still maps high raw scores high.
    assert np.corrcoef(y17["p_beat_raw"], y17["p_beat"])[0, 1] > 0.9


def _run(signal: float, seed: int) -> dict:
    data, bench, _ = synthetic_prices(n_assets=30, n_days=252 * 9, seed=seed, signal=signal)
    hz = F.Horizon("t1m", "test month", 21, "cc", 63, 5, 5, 4, 2, 5)
    feats = F.daily_features(data, bench)
    steps = data.close.index
    fwd, ex = F.daily_labels(data, bench, None, hz)
    panel = F.long_panel(feats, F.RAW_DAILY, steps, fwd, ex)
    oos = F.run_walk_forward(panel, steps, hz, F.DAILY_FEATURES, max_iter=40, min_rows=1000)
    oos = F.calibrate_rolling(oos, "Y", min_rows=500)
    return F.evaluate(oos, hz, cost=0.0)


def test_finds_a_planted_edge():
    s = _run(signal=3.0, seed=1)
    assert s["ic_mean"] > 0.03 and s["ic_t"] > 2.0


def test_does_not_invent_an_edge_in_noise():
    s = _run(signal=0.0, seed=5)
    assert s["verdict"] != "PROVEN"
    assert abs(s["ic_mean"]) < 0.04


def test_walk_forward_resumes_identically(market, tmp_path):
    data, bench, _ = market
    hz = F.Horizon("t1m", "test", 21, "cc", 63, 5, 5, 4, 2, 5)
    feats = F.daily_features(data, bench)
    steps = data.close.index
    fwd, ex = F.daily_labels(data, bench, None, hz)
    panel = F.long_panel(feats, F.RAW_DAILY, steps, fwd, ex)
    kw = dict(max_iter=20, min_rows=1000)
    full = F.run_walk_forward(panel, steps, hz, F.DAILY_FEATURES, **kw)
    ck = tmp_path / "c.pkl"
    F.run_walk_forward(panel, steps[: len(steps) * 3 // 4], hz, F.DAILY_FEATURES, checkpoint=ck, **kw)
    again = F.run_walk_forward(panel, steps, hz, F.DAILY_FEATURES, checkpoint=ck, **kw)
    pd.testing.assert_frame_equal(full.drop(columns="label_end"), again.drop(columns="label_end"))


def test_calls_only_from_proven_horizons():
    assert F.make_call(0.70, "WEAK") == ("NO CALL", "—")
    assert F.make_call(0.70, "PROVEN") == ("BUY", "High")
    assert F.make_call(0.56, "PROVEN") == ("BUY", "Medium")
    assert F.make_call(0.50, "PROVEN")[0] == "HOLD / NEUTRAL"
    assert F.make_call(0.42, "PROVEN") == ("NO CALL", "—")          # AVOID needs its own proof
    assert F.make_call(0.42, "PROVEN", avoid_proven=True) == ("AVOID", "Medium")
    assert F.band(0.30) == "AVOID-High"


def test_bands_are_relative_to_the_normal_odds():
    # Where only 48% of stocks normally beat the index, 53% is a BUY ...
    assert F.band(0.53, base=0.48) == "BUY-Medium"
    assert F.band(0.50, base=0.48) == "BUY-Low"
    # ... and 49% is no better than normal.
    assert F.band(0.49, base=0.48) == "NEUTRAL"
    assert F.make_call(0.40, "PROVEN", base=0.48, avoid_proven=True) == ("AVOID", "Medium")
    # A horizon whose BUYs do not pay can still warn off losers.
    assert F.make_call(0.40, "WEAK", base=0.48, avoid_proven=True) == ("AVOID", "Medium")
    assert F.make_call(0.60, "WEAK", base=0.48, avoid_proven=True) == ("NO CALL", "—")


def _bars(n_sessions=40, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2024-01-01", periods=n_sessions)
    idx = pd.DatetimeIndex([d + pd.Timedelta(hours=9, minutes=15) + pd.Timedelta(hours=k)
                            for d in days for k in range(7)])
    cols = ["A", "B", "C", "IDX"]
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.004, (len(idx), 4)), axis=0)), index=idx, columns=cols)
    o = c.shift(1).fillna(100.0)
    h = np.maximum(o, c) * 1.001
    lo = np.minimum(o, c) * 0.999
    v = pd.DataFrame(rng.lognormal(10, 0.3, c.shape), index=idx, columns=cols)
    return {"open": o, "high": h, "low": lo, "close": c, "volume": v}


def test_hourly_features_do_not_look_ahead():
    bars = _bars()
    full = H.hourly_features(bars, "IDX")
    n = 7 * 30 + 3                       # stop mid-session
    cut = H.hourly_features({k: v.iloc[:n] for k, v in bars.items()}, "IDX")
    t = bars["close"].index[n - 1]
    for k in H.HOURLY_FEATURES:
        assert np.allclose(full[k].loc[t].to_numpy(float), cut[k].loc[t].to_numpy(float), equal_nan=True), k


def test_hourly_labels_run_to_the_session_close():
    bars = _bars()
    fwd, ex = H.hourly_labels(bars, "IDX")
    c = bars["close"]
    t = c.index[7 * 5 + 2]               # third bar of the sixth session
    close_t = c.index[7 * 5 + 6]
    assert fwd.at[t, "A"] == pytest.approx(c.at[close_t, "A"] / c.at[t, "A"] - 1)
    assert np.isnan(fwd.at[close_t, "A"])            # nothing left of the session
    part = {k: v.iloc[:-3] for k, v in bars.items()}  # last session incomplete
    fwd2, _ = H.hourly_labels(part, "IDX")
    assert fwd2.iloc[-4:].isna().all().all()


def test_open_to_close_labels_drop_impossible_bars(market):
    data, bench, _ = market
    bad = data.open.copy()
    t, tk = data.close.index[400], data.close.columns[0]
    bad.at[t, tk] = data.close.at[t, tk] * 3          # an open far outside the day's range
    d2 = PriceData(data.close, data.volume, bad, data.high, data.low, data.repaired)
    prev = data.close.index[399]
    fwd, ex = F.daily_labels(d2, bench, (bench, bench.shift(1)), F.HORIZONS["next_session"])
    assert np.isnan(fwd.at[prev, tk]) and np.isnan(ex.at[prev, tk])
    assert np.isfinite(fwd.at[prev, data.close.columns[1]])


def test_sector_cap_keeps_strongest_and_limits_each_sector():
    from quantmodel.forecast_cli import sector_cap
    sub = pd.DataFrame({"ticker": list("ABCDEFG")})
    sectors = {"A": "Bank", "B": "Bank", "C": "Bank", "D": "Bank", "E": "IT", "F": "IT", "G": "Energy"}
    kept, left = sector_cap(sub, sectors, cap=0.35)    # 7 calls: at most 2 per sector
    assert kept["ticker"].tolist() == ["A", "B", "E", "F", "G"]
    assert left == ["C (Bank)", "D (Bank)"]


def test_audit_gates_override_the_tested_verdict():
    from quantmodel.forecast_cli import _gate
    s = _gate("1y", {"verdict": "PROVEN", "avoid_proven": True, "reason": "x"})
    assert s["verdict"] == "GATED" and s["verdict_tested"] == "PROVEN" and not s["avoid_proven"]
    assert F.make_call(0.9, s["verdict"], 0.5, s["avoid_proven"]) == ("NO CALL", "—")
    assert _gate("1w", {"verdict": "PROVEN"})["verdict"] == "PROVEN"


def test_blend_engine_combines_both_models(market):
    data, bench, _ = market
    hz = F.HORIZONS["1m"]
    feats = F.daily_features(data, bench)
    fwd, ex = F.daily_labels(data, bench, None, hz)
    p = F.long_panel(feats, F.RAW_DAILY, data.close.index, fwd, ex).dropna(subset=["excess", "fwd"])
    m = F.BlendHorizonModel(0.5, max_iter=20).fit(p[F.DAILY_FEATURES], p["fwd"], p["excess"])
    rows = p.xs(p.index.get_level_values(0)[-1], level=0, drop_level=False)
    out = m.predict(rows[F.DAILY_FEATURES])
    a = m.trees.predict(rows[F.DAILY_FEATURES])["p_beat_raw"].rank(pct=True)
    b = m.linear.predict(rows[F.DAILY_FEATURES])["p_beat_raw"].rank(pct=True)
    assert np.allclose(out["p_beat_raw"], 0.5 * a + 0.5 * b)
    assert (out["q10"] <= out["q90"]).all()


def test_conviction_floor_and_sleeve_weights():
    from quantmodel.forecast_cli import conviction_floor, sleeve_weights
    assert conviction_floor("BUY", "Low") == ("HOLD / NEUTRAL", "—")
    assert conviction_floor("BUY", "Medium") == ("BUY", "Medium")
    assert conviction_floor("AVOID", "Low") == ("AVOID", "Low")
    assert sleeve_weights(1) == (0.25, 0.75)
    assert sleeve_weights(3) == (0.25, 0.25)
    assert sleeve_weights(5) == (0.2, 0.0)


def test_sector_residual_target():
    idx = pd.bdate_range("2024-01-01", periods=80)
    rng = np.random.default_rng(0)
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (80, 4)), axis=0)), index=idx,
                         columns=["A", "B", "C", "D"])
    fwd = close.shift(-5) / close - 1
    t = F.sector_resid_target(fwd, close, {"A": "X", "B": "X", "C": "X", "D": "Y"}, 5)
    d = idx[70]
    med = fwd.loc[d, ["A", "B", "C"]].median()
    vol = np.log(close).diff().rolling(63, min_periods=40).std().loc[d, "A"] * np.sqrt(5)
    assert t.loc[d, "A"] == pytest.approx((fwd.loc[d, "A"] - med) / vol)


def test_neutralize_removes_size_and_beta():
    rng = np.random.default_rng(1)
    idx = pd.MultiIndex.from_product([pd.bdate_range("2024-01-01", periods=5), range(40)], names=["date", "ticker"])
    size, beta = rng.uniform(-0.5, 0.5, len(idx)), rng.uniform(-0.5, 0.5, len(idx))
    p = pd.DataFrame({"dollar_vol_63": size, "beta_252": beta, "mom_12_1": 0.8 * size + rng.normal(0, 0.05, len(idx))},
                     index=idx)
    out, feats = F.neutralize(p, ["mom_12_1", "dollar_vol_63", "beta_252"])
    assert feats == ["mom_12_1"]
    for _, g in out.groupby(level=0):
        assert abs(np.corrcoef(g["mom_12_1"], g["dollar_vol_63"])[0, 1]) < 1e-6
