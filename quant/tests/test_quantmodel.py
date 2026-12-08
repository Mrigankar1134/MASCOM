"""Offline test suite. Run from quant/:  python -m pytest -q"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from quantmodel.backtest import _simulate, month_end_dates, run_backtest
from quantmodel.config import Config
from quantmodel.data import synthetic_prices
from quantmodel.features import (FEATURES, build_panel, compute_features,
                                 cross_sectional_rank, forward_returns)
from quantmodel.fundamentals import (Statements, add_composite_scores, compute_metrics,
                                     dividend_cut_risk, piotroski_fscore, ttm_dividend_per_share)
from quantmodel.metrics import perf_stats, spearman
from quantmodel.model import book_score, training_rows, walk_forward_predict
from quantmodel.portfolio import select_and_weight, vol_target_scale
from quantmodel.regime import regime_frame


@pytest.fixture(scope="module")
def market():
    data, bench, sectors = synthetic_prices(n_assets=30, n_days=252 * 7, seed=1, signal=3.0)
    return data, bench, sectors


# ----------------------------------------------------------------- features

def test_momentum_definition_matches_formula(market):
    data, bench, _ = market
    f = compute_features(data.close, data.volume, bench)
    t, tk = data.close.index[400], data.close.columns[3]
    c = data.close[tk]
    expected = c.iloc[400 - 21] / c.iloc[400 - 252] - 1
    assert f["mom_12_1"].loc[t, tk] == pytest.approx(expected)


def test_features_do_not_look_ahead(market):
    """Changing future prices must not change any feature at an earlier date."""
    data, bench, _ = market
    cut = 1000
    base = compute_features(data.close, data.volume, bench)
    future = data.close.copy()
    future.iloc[cut + 1:] *= np.random.default_rng(0).uniform(0.5, 2.0, future.iloc[cut + 1:].shape)
    bench2 = bench.copy()
    bench2.iloc[cut + 1:] *= 1.7
    shocked = compute_features(future, data.volume, bench2)
    t = data.close.index[cut]
    for name in FEATURES:
        a, b = base[name].loc[:t], shocked[name].loc[:t]
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9, obj=name)


def test_cross_sectional_rank_range():
    df = pd.DataFrame([[1.0, 2.0, 3.0, np.nan], [5.0, 5.0, 1.0, 0.0]])
    r = cross_sectional_rank(df)
    assert r.iloc[0].dropna().tolist() == [-0.5, 0.0, 0.5]
    assert math.isnan(r.iloc[0, 3])
    assert r.max().max() <= 0.5 and r.min().min() >= -0.5


def test_forward_returns_are_future():
    close = pd.DataFrame({"A": [100.0, 110.0, 121.0]})
    fwd = forward_returns(close, 1)
    assert fwd["A"].iloc[0] == pytest.approx(0.10)
    assert math.isnan(fwd["A"].iloc[2])


# ------------------------------------------------------------ purging / ML

def test_training_rows_are_purged(market):
    data, bench, _ = market
    cfg = Config()
    feats = compute_features(data.close, data.volume, bench)
    panel = build_panel(data.close, feats, data.close.index[::5], cfg.horizon)
    pos = pd.Series(np.arange(len(data.close.index)), index=data.close.index)
    t = data.close.index[1200]
    rows = training_rows(panel, pos, t, cfg)
    last_label_end = pos[rows.index.get_level_values("date").max()] + cfg.horizon
    assert last_label_end < pos[t], "a training label overlaps the prediction date"


def test_model_finds_planted_signal(market):
    """On a market with real momentum the out-of-sample IC must be positive."""
    data, bench, _ = market
    cfg = Config(min_train_years=2.0, retrain_every=12, gbm_max_iter=40)
    feats = compute_features(data.close, data.volume, bench)
    rebal = month_end_dates(data.close.index)
    panel = build_panel(data.close, feats, data.close.index[::5].union(pd.DatetimeIndex(rebal)), cfg.horizon)
    dates = [d for d in rebal if d >= data.close.index[0] + pd.DateOffset(years=3)]
    pred = walk_forward_predict(panel, data.close.index, dates, cfg)
    ics = [spearman(g["score"], panel["fwd_ret"].reindex(g.index)) for _, g in pred.groupby(level="date")]
    assert np.nanmean(ics) > 0.02


def test_walk_forward_resumes_from_checkpoint(market, tmp_path):
    """An interrupted walk-forward resumed from its checkpoint gives identical predictions."""
    data, bench, _ = market
    cfg = Config(min_train_years=2.0, retrain_every=3, gbm_max_iter=20)
    feats = compute_features(data.close, data.volume, bench)
    rebal = month_end_dates(data.close.index)
    panel = build_panel(data.close, feats, data.close.index[::5].union(pd.DatetimeIndex(rebal)), cfg.horizon)
    dates = [d for d in rebal if d >= data.close.index[0] + pd.DateOffset(years=3)]
    full = walk_forward_predict(panel, data.close.index, dates, cfg)
    ck = tmp_path / "wf.pkl"
    cut = len(dates) // 2 + 1                 # stop part-way through a refit cycle
    walk_forward_predict(panel, data.close.index, dates[:cut], cfg, checkpoint=ck)
    resumed = walk_forward_predict(panel, data.close.index, dates, cfg, checkpoint=ck)
    pd.testing.assert_frame_equal(full, resumed)


def test_no_edge_on_pure_noise():
    """With no planted signal the model must not report a large edge (leakage check)."""
    data, bench, _ = synthetic_prices(n_assets=30, n_days=252 * 6, seed=5, signal=0.0)
    cfg = Config(min_train_years=2.0, retrain_every=12, gbm_max_iter=40)
    feats = compute_features(data.close, data.volume, bench)
    rebal = month_end_dates(data.close.index)
    panel = build_panel(data.close, feats, data.close.index[::5].union(pd.DatetimeIndex(rebal)), cfg.horizon)
    dates = [d for d in rebal if d >= data.close.index[0] + pd.DateOffset(years=3)]
    pred = walk_forward_predict(panel, data.close.index, dates, cfg)
    ics = [spearman(g["ml_score"], panel["fwd_ret"].reindex(g.index)) for _, g in pred.groupby(level="date")]
    assert abs(np.nanmean(ics)) < 0.05


def test_book_score_prefers_strong_low_risk_names():
    idx = pd.MultiIndex.from_product([[pd.Timestamp("2020-01-31")], ["good", "bad"]],
                                     names=["date", "ticker"])
    panel = pd.DataFrame(0.0, index=idx, columns=FEATURES)
    panel.loc[(slice(None), "good"), ["mom_12_1", "dist_52w_high", "max_dd_252"]] = 0.5
    panel.loc[(slice(None), "good"), ["vol_252", "skew_63"]] = -0.5
    panel.loc[(slice(None), "bad"), ["mom_12_1", "dist_52w_high", "max_dd_252"]] = -0.5
    panel.loc[(slice(None), "bad"), ["vol_252", "skew_63"]] = 0.5
    s = book_score(panel)
    assert s.xs("good", level="ticker").iloc[0] > s.xs("bad", level="ticker").iloc[0]


# ------------------------------------------------------------- fundamentals

def _statements(ni=(120.0, 100.0, 90.0), cfo=(150.0, 120.0, 100.0), div_paid=-40.0,
                shares=(100.0, 100.0, 100.0)):
    cols = pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31"])
    inc = pd.DataFrame({c: {"Total Revenue": r, "Gross Profit": g, "Net Income": n, "Diluted EPS": n / 100}
                        for c, r, g, n in zip(cols, (1000, 900, 850), (450, 380, 350), ni)})
    bal = pd.DataFrame({c: {"Total Assets": a, "Common Stock Equity": e, "Total Debt": d,
                            "Long Term Debt": d, "Cash And Cash Equivalents": 50.0,
                            "Current Assets": ca, "Current Liabilities": 200.0, "Ordinary Shares Number": s}
                        for c, a, e, d, ca, s in zip(cols, (2000, 1900, 1850), (800, 720, 680),
                                                     (400, 450, 460), (500, 450, 440), shares)})
    cf = pd.DataFrame({c: {"Operating Cash Flow": o, "Free Cash Flow": o - 50, "Cash Dividends Paid": div_paid}
                       for c, o in zip(cols, cfo)})
    return Statements(inc, bal, cf, None)


def test_fscore_strong_company():
    score, n, detail = piotroski_fscore(_statements())
    assert n == 9 and score == 9, detail


def test_fscore_penalises_dilution_and_losses():
    st = _statements(ni=(-50.0, 100.0, 90.0), cfo=(-10.0, 120.0, 100.0), shares=(130.0, 100.0, 100.0))
    score, n, detail = piotroski_fscore(st)
    assert detail["roa_positive"] == 0 and detail["cfo_positive"] == 0 and detail["no_dilution"] == 0
    assert score <= 5


def test_metrics_and_currency_conversion():
    st = _statements()
    m = compute_metrics(st, price=12.0)
    assert m["market_cap"] == pytest.approx(1200.0)
    assert m["earnings_yield"] == pytest.approx(0.10)
    assert m["payout_ratio"] == pytest.approx(40 / 120)
    # Price quoted in a currency worth half as much: same value in reporting terms.
    m2 = compute_metrics(st, price=24.0, fx=2.0)
    assert m2["earnings_yield"] == pytest.approx(m["earnings_yield"])
    assert m["dividend_trap"] == 0 and m["concept_stock"] == 0


def test_growth_skips_a_blank_year():
    # Yahoo sometimes leaves a year blank (e.g. Westpac FY2024 net income).
    st = _statements(ni=(121.0, math.nan, 100.0))
    m = compute_metrics(st, price=12.0)
    assert m["eps_growth"] == pytest.approx(0.10)     # 100 -> 121 over two years


def test_dividend_trap_and_concept_flags():
    st = _statements(ni=(30.0, 100.0, 90.0), div_paid=-110.0)
    m = compute_metrics(st, price=10.0)       # yield 11%, payout > 100%, EPS falling
    assert m["dividend_trap"] == 1
    assert m["dividend_cut_risk"] > 0.5
    loss = compute_metrics(_statements(ni=(-30.0, -20.0, -10.0), cfo=(-5.0, -5.0, -5.0), div_paid=0.0), price=10.0)
    assert loss["concept_stock"] == 1


def test_dividend_cut_risk_low_for_safe_payer():
    assert dividend_cut_risk({"dividend_yield": 0.03, "payout_ratio": 0.4, "fcf_payout": 0.4,
                              "eps_growth": 0.08, "leverage": 0.2}, False) < 0.2


def test_ttm_dividends():
    s = pd.Series([1.0, 1.0, 1.0], index=pd.to_datetime(["2024-01-15", "2024-07-15", "2025-01-15"]))
    assert ttm_dividend_per_share(s) == pytest.approx(2.0)
    # Ex-dates that drift past the anniversary must not add a third payment
    # (Centuria Capital, CNI.AX: June 27 2025, Dec 30 2025, June 26 2026).
    semi = pd.Series([1.0, 1.0, 1.0, 1.0],
                     index=pd.to_datetime(["2024-12-30", "2025-06-27", "2025-12-30", "2026-06-26"]))
    assert ttm_dividend_per_share(semi) == pytest.approx(2.0)
    quarterly = pd.Series(1.0, index=pd.to_datetime(
        ["2025-07-10", "2025-10-10", "2026-01-12", "2026-04-10", "2026-07-10", "2026-10-09"]))
    assert ttm_dividend_per_share(quarterly) == pytest.approx(4.0)
    monthly = pd.Series(1.0, index=pd.date_range("2025-01-15", periods=24, freq="MS") + pd.Timedelta(days=14))
    assert ttm_dividend_per_share(monthly) == pytest.approx(12.0)


def test_composite_scores_rank_between_0_and_1():
    df = pd.DataFrame({"earnings_yield": [0.1, 0.05, 0.02], "roe": [0.2, 0.1, np.nan],
                       "revenue_growth": [0.1, 0.0, -0.1]}, index=list("abc"))
    out = add_composite_scores(df)
    assert out["value_score"].between(0, 1).all()
    assert out.loc["a", "growth_score"] > out.loc["c", "growth_score"]


# ---------------------------------------------------------------- portfolio

def test_weights_respect_caps():
    cfg = Config(top_n=10, max_weight=0.15, sector_cap=0.30)
    tickers = [f"T{i}" for i in range(20)]
    scores = pd.Series(np.linspace(1, 0, 20), index=tickers)
    vols = pd.Series(np.linspace(0.1, 0.6, 20), index=tickers)
    sectors = {t: ("Tech" if i < 8 else f"S{i % 4}") for i, t in enumerate(tickers)}
    w = select_and_weight(scores, vols, cfg, sectors, exclude={"T1"})
    assert w.sum() == pytest.approx(1.0)
    assert (w <= 0.15 + 1e-9).all()
    assert "T1" not in w.index
    sec = pd.Series(sectors).reindex(w.index)
    assert w.groupby(sec).sum().max() <= 0.30 + 1e-6


def test_vol_target_scales_down_risky_portfolio():
    rng = np.random.default_rng(0)
    rets = pd.DataFrame(rng.normal(0, 0.04, (100, 3)), columns=list("abc"))
    w = pd.Series(1 / 3, index=list("abc"))
    assert vol_target_scale(w, rets, 0.15) < 0.5
    assert vol_target_scale(w, rets, None) == 1.0


def test_simulate_matches_buy_and_hold_and_charges_costs():
    idx = pd.bdate_range("2020-01-01", periods=5)
    rets = pd.DataFrame({"A": [0, 0.1, 0.0, -0.05, 0.02], "B": [0, 0.0, 0.0, 0.0, 0.0]}, index=idx)
    w = {idx[0]: pd.Series({"A": 0.5, "B": 0.5})}
    daily, to = _simulate(w, rets, cost_bps=0.0)
    nav = (1 + daily).prod()
    expected = 0.5 * (1.1 * 1.0 * 0.95 * 1.02) + 0.5
    assert nav == pytest.approx(expected)
    daily_c, _ = _simulate(w, rets, cost_bps=100.0)
    assert (1 + daily_c).prod() < nav
    assert to.iloc[0] == pytest.approx(1.0)


# ----------------------------------------------------------- regime / e2e

def test_regime_cuts_exposure_in_downtrend():
    idx = pd.bdate_range("2015-01-01", periods=600)
    up = np.linspace(100, 200, 400)
    down = np.linspace(200, 120, 200)
    bench = pd.Series(np.concatenate([up, down]), index=idx)
    rf = regime_frame(bench)
    assert rf["risk_multiplier"].iloc[350] == 1.0
    assert rf["risk_multiplier"].iloc[-1] < 1.0
    assert rf["risk_multiplier"].min() >= 0.4


def test_end_to_end_backtest(market):
    data, bench, sectors = market
    cfg = Config(min_train_years=2.0, retrain_every=12, gbm_max_iter=40)
    res = run_backtest(data.close, bench, cfg, data.volume, sectors)
    assert {"strategy", "equal_weight", "benchmark"} <= set(res.returns.columns)
    assert res.returns["strategy"].abs().max() < 0.5
    for w in res.holdings.values():
        assert w.sum() <= 1.0 + 1e-9
        assert (w >= 0).all()
    assert "mean_IC" in res.ic_stats.columns


def test_perf_stats_basic():
    r = pd.Series([0.01] * 252, index=pd.bdate_range("2020-01-01", periods=252))
    s = perf_stats(r)
    assert s["CAGR"] == pytest.approx(1.01 ** 252 - 1, rel=1e-6)
    assert s["MaxDrawdown"] == 0


# --- Indian market -----------------------------------------------------------

def test_clean_prices_repairs_bad_tick_and_demerger():
    from quantmodel.data import clean_prices
    idx = pd.bdate_range("2024-01-01", periods=10)
    px = pd.DataFrame({"A.NS": [100, 101, 10, 102, 103, 104, 60, 61, 62, 63.0],
                       "B.NS": np.linspace(100, 110, 10)}, index=idx)
    out, log = clean_prices(px)
    r = out["A.NS"].pct_change().dropna()
    assert r.abs().max() < 0.05                     # no fake crash left
    assert out["A.NS"].iloc[-1] == pytest.approx(63.0)   # latest price untouched
    assert out["B.NS"].equals(px["B.NS"])           # clean series unchanged
    assert len(log) == 2


def test_regime_rupee_and_vix_stress_cut_exposure():
    idx = pd.bdate_range("2015-01-01", periods=600)
    bench = pd.Series(np.linspace(100, 160, 600), index=idx)      # calm uptrend
    calm = regime_frame(bench)["risk_multiplier"].iloc[-1]
    fx = pd.Series(70.0, index=idx)
    fx.iloc[-40:] = 76.0                                           # rupee -8% in weeks
    vix = pd.Series(14.0, index=idx)
    vix.iloc[-10:] = 30.0
    rf = regime_frame(bench, extras={"fx": fx, "vix": vix})
    assert calm == pytest.approx(1.0)
    assert rf["fx_stress"].iloc[-1] == 1 and rf["vol_stress"].iloc[-1] == 1
    assert rf["risk_multiplier"].iloc[-1] == pytest.approx(0.70)


def test_india_after_tax():
    from quantmodel.metrics import india_after_tax
    idx = pd.bdate_range("2020-04-01", "2022-03-31")
    daily = pd.Series((1.10 ** (1 / 250)) - 1, index=idx)          # ~10% a year pre-tax
    pre = (1 + daily).prod() ** (365.25 / (idx[-1] - idx[0]).days) - 1
    stcg = india_after_tax(daily)
    ltcg = india_after_tax(daily, realised=False)
    assert stcg == pytest.approx(pre * 0.8, rel=0.03)              # 20% of each year's gain
    assert stcg < ltcg < pre                                       # deferral + lower rate win
    # A loss year is carried forward: no tax until it is recovered.
    flat = pd.Series([-0.2] + [0.0] * 300 + [0.25] + [0.0] * 200, index=pd.bdate_range("2020-04-01", periods=502))
    assert (1 + india_after_tax(flat)) ** ((flat.index[-1] - flat.index[0]).days / 365.25) == pytest.approx(1.0)


def test_indian_tickers_trade_in_inr():
    from quantmodel.fundamentals import reporting_currency, trading_currency
    from quantmodel.universes import get_universe
    assert trading_currency("RELIANCE.NS") == "INR" and trading_currency("M&M.NS") == "INR"
    assert reporting_currency("INFY.NS") == "USD"
    uni = get_universe("india")
    assert uni.cost_bps == 20.0 and uni.market == "india"
    assert set(uni.final_weights) == {"price", "quality", "value", "growth"}
