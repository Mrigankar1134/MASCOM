"""Tests for the technical-analysis layer.

The most important property is causality: every feature value and every
event dated on or before a cut-off must be the same whether or not the data
after the cut-off exist. The truncation tests below run each detector and
the whole feature block twice to check that.
"""

import numpy as np
import pandas as pd
import pytest

from quantmodel import technical as T
from quantmodel.data import PriceData, synthetic_prices
from quantmodel.ta_params import P, TAParams


@pytest.fixture(scope="module")
def market():
    data, bench, _ = synthetic_prices(n_assets=6, n_days=252 * 5, seed=11)
    return data, bench


def _truncate(data: PriceData, end) -> PriceData:
    f = lambda x: None if x is None else x.loc[:end]  # noqa: E731
    return PriceData(f(data.close), f(data.volume), f(data.open), f(data.high), f(data.low),
                     f(data.repaired))


def _detectors(data):
    h, l, c = data.high, data.low, data.close
    a = T.atr(h, l, c)
    piv = T.zigzag_all(data, "swing")
    ps = T.pivot_state(piv, c.index)
    retr = T.fib_retracement(ps, h, c)
    m = T.macd(c)
    gp = T.gaps(data, a)
    return {
        "breakouts": T.breakouts(data),
        "gaps": gp.drop(columns=["filled_on"]),
        "islands": T.islands(gp, data),
        "candles": T.candle_patterns(data),
        "double": T.double_tops_bottoms(piv, data),
        "hs": T.head_shoulders(piv, data),
        "rounded": T.rounded(data),
        "elliott": T.elliott_proxies(piv, data, ps, retr),
        "oscillators": T.oscillator_events(data),
        "climax": T.climax_volume(data),
        "first_dip": T.first_sharp_dip(data, a),
        "div_rsi": T.divergences(piv, data, T.rsi(c), "rsi"),
        "div_macd": T.divergences(piv, data, m["macd_pct"], "macd"),
    }


def _key(ev: pd.DataFrame) -> pd.DataFrame:
    cols = ["ticker", "date", "kind", "direction"]
    return ev[cols].sort_values(cols).reset_index(drop=True)


@pytest.mark.parametrize("cut_frac", [0.55, 0.8])
def test_detectors_are_causal(market, cut_frac):
    data, _ = market
    cut = data.close.index[int(len(data.close) * cut_frac)]
    full = _detectors(data)
    part = _detectors(_truncate(data, cut))
    for name in full:
        a = _key(full[name][full[name]["date"] <= cut])
        b = _key(part[name])
        pd.testing.assert_frame_equal(a, b, check_dtype=False, obj=name)


def test_gap_fill_dates_respect_cutoff(market):
    """`filled_on` looks forward by design; it must never be used before it happens."""
    data, _ = market
    a = T.atr(data.high, data.low, data.close)
    gp = T.gaps(data, a)
    assert (gp["filled_on"].dropna() > gp.loc[gp["filled_on"].notna(), "date"]).all()


def test_feature_block_is_causal(market):
    data, bench = market
    idx = data.close.index
    cut = idx[int(len(idx) * 0.7)]
    dates = idx[::21]
    full = T.ta_feature_block(data, bench, level="full", dates=dates)
    part = T.ta_feature_block(_truncate(data, cut), bench.loc[:cut], level="full",
                              dates=dates[dates <= cut])
    assert set(full) == set(T.TA_CORE) | set(T.TA_FULL_EXTRA)
    for k in full:
        a = full[k].loc[:cut]
        b = part[k]
        np.testing.assert_allclose(a.to_numpy(float), b.to_numpy(float), rtol=1e-9, atol=1e-12,
                                   equal_nan=True, err_msg=k)


def test_zigzag_confirms_after_pivot_and_alternates():
    rng = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 1500)))
    h, l = c * 1.01, c * 0.99
    pv = T.zigzag(h, l, c, np.full(len(c), 0.08))
    assert len(pv) > 5
    assert (pv["confirm_pos"] > pv["pivot_pos"]).all()
    assert (pv["kind"].diff().dropna().abs() == 2).all()          # high, low, high, ...
    # a confirmed high is the max of highs between its neighbouring lows
    for i in range(1, len(pv) - 1):
        r = pv.iloc[i]
        if r.kind == 1:
            seg = h[int(pv.iloc[i - 1].pivot_pos):int(pv.iloc[i + 1].pivot_pos) + 1]
            assert r.price == pytest.approx(seg.max())


def _bars(rows):
    o, h, l, c = (pd.DataFrame({"X": [r[i] for r in rows]},
                               index=pd.bdate_range("2020-01-01", periods=len(rows)))
                  for i in range(4))
    v = pd.DataFrame({"X": np.full(len(rows), 1e6)}, index=o.index)
    return PriceData(c, v, o, h, l, pd.DataFrame(False, index=o.index, columns=["X"]))


def test_hammer_after_downtrend_is_detected_on_confirmation_day():
    rows = [(130 - i, 130.5 - i, 129 - i, 129.2 - i) for i in range(35)]   # falling black bars
    rows.append((95.0, 95.3, 90.0, 95.2))      # hammer: long lower shadow, tiny upper shadow
    rows.append((95.6, 97.0, 95.4, 96.8))      # confirmation: opens higher, closes white
    ev = T.candle_patterns(_bars(rows))
    hits = ev[ev["kind"] == "hammer"]
    assert len(hits) == 1
    assert hits["date"].iat[0] == _bars(rows).close.index[-1]
    assert hits["direction"].iat[0] == 1


def test_bearish_engulfing_after_uptrend():
    rows = [(80 + i, 81.5 + i, 79.5 + i, 81 + i) for i in range(35)]
    rows.append((115.0, 116.2, 114.8, 116.0))  # white
    rows.append((116.5, 116.8, 113.5, 114.0))  # black body engulfs the white one
    ev = T.candle_patterns(_bars(rows))
    assert "bearish_engulfing" in set(ev["kind"])


def test_valid_breakout_needs_three_percent_or_three_days():
    base = [(100, 101, 99, 100)] * 70
    small = base + [(100, 101.4, 100, 101.2), (101, 101.4, 100, 100.5)] + [(100, 101, 99, 100)] * 5
    big = base + [(100, 105, 100, 104.5)]                  # 3.5% above the 101 channel high
    assert T.breakouts(_bars(small)).empty                    # one day, 0.2% above: not valid
    ev = T.breakouts(_bars(big))
    assert len(ev) == 1 and ev["direction"].iat[0] == 1


def test_rsi_bounds_and_williams_identity(market):
    data, _ = market
    r = T.rsi(data.close).stack().dropna()
    assert r.between(0, 100).all()
    w = T.williams_r(data.high, data.low, data.close)
    k = T.stochastic(data.high, data.low, data.close)["k"]
    np.testing.assert_allclose((w + 100).to_numpy(), k.to_numpy(), equal_nan=True)


def test_params_hash_changes_with_any_value():
    assert P.hash() == TAParams().hash()
    assert TAParams(valid_break_pct=0.05).hash() != P.hash()


# --------------------------------------------------------------------------- #
# Study statistics (quantmodel/ta_study.py)
# --------------------------------------------------------------------------- #

from quantmodel import ta_study as S  # noqa: E402


def test_bh_known_vector():
    p = pd.Series([0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205], index=list("abcdefgh"))
    # q = 0.05: thresholds 0.00625, 0.0125, 0.01875, 0.025, ... -> first two rejected
    assert list(S.bh(p, 0.05)[S.bh(p, 0.05)].index) == ["a", "b"]
    # q = 0.10: k = 7 is the largest with p_(k) <= k*q/m (0.074 <= 0.0875)
    assert S.bh(p, 0.10).sum() == 7


def test_clustered_t_is_calibrated_on_a_null():
    rng = np.random.default_rng(1)
    rej = 0
    for _ in range(300):
        months = np.repeat(np.arange(80), 10)
        shock = rng.normal(0, 1, 80)[months]           # events cluster within a month
        a = shock + rng.normal(0, 1, len(months))
        _, t, g = S.clustered_t(a, months)
        rej += S.pvalue_t(t, g - 1) < 0.05
    assert 0.02 <= rej / 300 <= 0.09


def test_excess_return_by_hand():
    idx = pd.bdate_range("2021-01-01", periods=4)
    c = pd.DataFrame({"A": [100, 110, 121, 121], "B": [100, 100, 100, 100], "C": [100, 90, 90, 90]},
                     index=idx, dtype=float)
    o = c.shift(1).fillna(c)
    d = PriceData(c, c * 0 + 1e6, o, c, c, pd.DataFrame(False, index=idx, columns=c.columns))
    feats = {"ret_1m": c * 0}
    r = S.Returns(d, feats)
    # h = 1 from 2021-01-01: entry at next open (= previous close 100), exit at next close
    # A: 110/100-1 = 0.10; B: 0; C: -0.10. Leave-one-out excess for A = 0.10 - (0 - 0.10)/2 = 0.15
    assert r.X[1].iloc[0]["A"] == pytest.approx(0.15)
    assert r.R[1].iloc[0]["C"] == pytest.approx(-0.10)


def test_holdout_split_and_cooldown():
    idx = pd.bdate_range("2022-11-01", "2023-03-31")
    ev = pd.DataFrame({"ticker": "X", "kind": "hammer", "direction": 1,
                       "date": [idx[0], idx[2], idx[10], idx[-30]]})
    disc = S._split(ev, idx, 5, "discovery")
    hold = S._split(ev, idx, 5, "holdout")
    assert (disc["date"] + pd.Timedelta(days=7) <= S.DISCOVERY_END + pd.Timedelta(days=7)).all()
    assert (hold["date"] >= S.HOLDOUT_START).all()
    assert len(S.cooldown(ev, idx, 5)) == 3                # idx[2] is within 5 days of idx[0]


def test_bar_mask_flags_limit_locks_and_zero_range():
    idx = pd.bdate_range("2021-01-01", periods=3)
    c = pd.DataFrame({"X": [100.0, 110.0, 110.0]}, index=idx)
    h = pd.DataFrame({"X": [101.0, 110.0, 110.0]}, index=idx)
    l = pd.DataFrame({"X": [99.0, 104.0, 110.0]}, index=idx)
    o = pd.DataFrame({"X": [100.0, 104.0, 110.0]}, index=idx)
    d = PriceData(c, c * 0 + 1e5, o, h, l, pd.DataFrame(False, index=idx, columns=["X"]))
    m = S.bar_mask(d)["X"].tolist()
    assert m == [False, True, True]                       # 10% upper-circuit lock; zero range


# --------------------------------------------------------------------------- #
# Regressions for the red-team review (docs/ta_notes/plan_review.md)
# --------------------------------------------------------------------------- #

def _island_bars(dip_inside: bool):
    rows = [(100, 101, 99, 100)] * 30
    rows += [(105, 106, 104, 105), (105, 106, 100.0 if dip_inside else 104, 105)]
    rows += [(97, 98.5, 96, 97)] * 5
    return _bars(rows)


def test_island_needs_isolated_bars():
    for dip, expected in ((False, 1), (True, 0)):
        d = _island_bars(dip)
        a = T.atr(d.high, d.low, d.close)
        ev = T.islands(T.gaps(d, a), d)
        assert len(ev) == expected
        if expected:
            assert ev["direction"].iat[0] == -1              # top island predicts a fall


def test_gap_unfilled_follows_each_gap():
    idx = pd.bdate_range("2021-01-01", periods=60)
    gp = pd.DataFrame({"ticker": ["X", "X"], "date": [idx[5], idx[30]], "gap_dir": [1, -1],
                       "vol_confirmed": [True, True], "filled_on": [idx[10], pd.NaT]})
    u = T._gap_unfilled(gp, idx, pd.Index(["X"]), max_age=42)["X"]
    assert (u.iloc[5:10] == 1).all() and u.iloc[10] == 0          # zero from the fill day
    assert (u.iloc[30:60] == -1).all()                            # second gap, never filled


def test_predicted_directions_follow_the_book(market):
    data, _ = market
    a = T.atr(data.high, data.low, data.close)
    gp = T.gaps(data, a)
    for kind, sign in (("gap_common", -1), ("gap_exhaustion", -1), ("gap_runaway", 1), ("gap_breakaway", 1)):
        g = gp[gp["kind"] == kind]
        assert (g["direction"] == sign * g["gap_dir"]).all(), kind
    cv = T.climax_volume(data)
    r = data.close / data.close.shift(1) - 1
    moves = np.array([np.sign(r.at[d, t]) for t, d in zip(cv["ticker"], cv["date"])])
    assert (cv["direction"].to_numpy() == -moves).all()


def test_rounded_grid_does_not_depend_on_data_start(market):
    data, _ = market
    late = _truncate(data, data.close.index[-1])
    late = PriceData(*(None if x is None else x.iloc[3:] for x in
                       (late.close, late.volume, late.open, late.high, late.low, late.repaired)))
    a, b = T.rounded(data), T.rounded(late)
    start = late.close.index[T.P.rounded_window + 5]
    a, b = a[a["date"] > start], b[b["date"] > start]
    pd.testing.assert_frame_equal(_key(a), _key(b), check_dtype=False)


def test_refractory_keeps_one_event_per_window():
    idx = pd.bdate_range("2021-01-01", periods=60)
    ev = pd.DataFrame({"ticker": "X", "kind": "pullback_resume", "direction": 1,
                       "date": [idx[0], idx[5], idx[25], idx[30]]})
    for c in ("level", "target", "stop", "strength", "vol_confirmed"):
        ev[c] = np.nan
    kept = T._refractory(ev, idx, 21)
    assert list(kept["date"]) == [idx[0], idx[25]]


def test_every_detector_has_a_study_verdict():
    from quantmodel import ta_study as S
    assert set(S.DETECTORS) == set(T.STUDY_VERDICTS)
