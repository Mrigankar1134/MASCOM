import numpy as np
import pandas as pd
import pytest

from quantmodel import construct as C
from quantmodel import forecast as F
from quantmodel.robustness import _hac, deflated_sharpe, pbo


def test_account_short_term_tax():
    a = C.Account(cost=0.0, tax=True)
    d0 = pd.Timestamp("2025-05-01")
    a.rebalance(pd.Series({"X": 1.0}), d0)
    a.grow(pd.Series({"X": 1.0}), 0.0)            # doubles
    a.rebalance(pd.Series(dtype=float), d0 + pd.Timedelta(days=100))
    assert a.st == pytest.approx(1.0)
    a.year_end(pd.Timestamp("2026-03-31"))
    assert a.paid == pytest.approx(0.20)
    assert a.value() == pytest.approx(1.8)


def test_account_losses_carry_forward():
    a = C.Account(cost=0.0, tax=True)
    a.rebalance(pd.Series({"X": 1.0}), pd.Timestamp("2025-05-01"))
    a.grow(pd.Series({"X": -0.5}), 0.0)
    a.rebalance(pd.Series(dtype=float), pd.Timestamp("2025-06-01"))
    a.year_end(pd.Timestamp("2026-03-31"))
    assert a.paid == 0 and a.carry == pytest.approx(0.5)
    a.rebalance(pd.Series({"Y": 1.0}), pd.Timestamp("2026-05-01"))
    a.grow(pd.Series({"Y": 1.0}), 0.0)             # 0.5 -> 1.0: gain 0.5, fully offset
    a.rebalance(pd.Series(dtype=float), pd.Timestamp("2026-06-01"))
    a.year_end(pd.Timestamp("2027-03-31"))
    assert a.paid == pytest.approx(0.0) and a.carry == pytest.approx(0.0)


def test_costs_charged_both_ways():
    a = C.Account(cost=0.01, tax=False)
    a.rebalance(pd.Series({"X": 1.0}), pd.Timestamp("2025-05-01"))
    a.rebalance(pd.Series(dtype=float), pd.Timestamp("2025-05-02"))
    assert a.value() == pytest.approx(1 - 0.01 - 0.01 * 1.0, abs=1e-3)


def test_hac_recovers_coefficients():
    rng = np.random.default_rng(1)
    X = np.column_stack([np.ones(2000), rng.normal(size=(2000, 2))])
    y = X @ np.array([0.1, 2.0, -1.0]) + rng.normal(size=2000)
    b, t, r2 = _hac(X, y, 5)
    assert np.allclose(b, [0.1, 2.0, -1.0], atol=0.1) and abs(t[1]) > 20 and r2 > 0.7


def test_pbo_noise_vs_real_skill():
    rng = np.random.default_rng(2)
    noise = pd.DataFrame(rng.normal(size=(160, 10)))
    assert 0.25 < pbo(noise)["PBO"] < 0.75
    good = noise.copy()
    good[0] += 0.6
    assert pbo(good)["PBO"] < 0.05


def test_deflated_sharpe_falls_with_trials():
    rng = np.random.default_rng(3)
    r = pd.Series(rng.normal(0.01, 0.04, 200))
    a, b = deflated_sharpe(r, 10, 0.01), deflated_sharpe(r, 1000, 0.01)
    assert a["deflated Sharpe"] > b["deflated Sharpe"]


def test_alphas_do_not_look_ahead():
    from types import SimpleNamespace

    from quantmodel.alphas import formulaic_alphas
    rng = np.random.default_rng(4)
    idx = pd.bdate_range("2024-01-01", periods=120)
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (120, 6)), axis=0)), index=idx)
    mk = lambda c: SimpleNamespace(close=c, open=c.shift().bfill(), high=c * 1.01, low=c * 0.99,  # noqa: E731
                                   volume=c * 0 + rng.integers(1000, 2000, c.shape))
    d1 = mk(c)
    c2 = c.copy()
    c2.iloc[100:] *= 1.5
    d2 = mk(c2)
    d2.volume = d1.volume.copy()
    a1, a2 = formulaic_alphas(d1), formulaic_alphas(d2)
    for k in a1:
        pd.testing.assert_frame_equal(a1[k].iloc[:99], a2[k].iloc[:99], check_exact=False)


def test_optimiser_respects_caps():
    pytest.importorskip("cvxpy")
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2023-01-01", periods=300)
    names = [f"S{i}" for i in range(40)]
    rets = pd.DataFrame(rng.normal(0, 0.015, (300, 40)), index=idx, columns=names)
    d = idx[-1]
    sectors = {n: ("A" if i < 20 else f"B{i % 5}") for i, n in enumerate(names)}
    ctx = {"rets": rets, "liq": pd.DataFrame(1.0, index=idx, columns=names), "sectors": sectors,
           "atr": pd.DataFrame(0.02, index=idx, columns=names)}
    scores = pd.Series(np.linspace(1, 0, 40), index=names)
    w = C.target_opt(scores, d, ctx, {})
    assert w.sum() == pytest.approx(1, abs=1e-6)
    assert w.max() <= C.OPT_MAX_NAME + 1e-6
    assert w[[n for n in w.index if sectors[n] == "A"]].sum() <= C.MAX_SECTOR + 1e-6


def test_lgbm_models_learn_a_planted_signal():
    pytest.importorskip("lightgbm")
    rng = np.random.default_rng(6)
    idx = pd.MultiIndex.from_product([pd.bdate_range("2022-01-03", periods=50), [f"S{i}" for i in range(60)]])
    X = pd.DataFrame(rng.normal(size=(len(idx), 4)), index=idx, columns=list("abcd"))
    tgt = X["a"] + rng.normal(size=len(idx))
    for m in (F.LGBMResidModel("huber"), F.LGBMResidModel("lambdarank")):
        p = m.fit(X, tgt * 0.02, tgt * 0.02, target=tgt).predict(X)
        assert p["p_beat_raw"].corr(X["a"], method="spearman") > 0.5


def _bars(vals, idx, cols):
    c = pd.DataFrame(vals, index=idx, columns=cols, dtype=float)
    return {"open": c, "high": c, "low": c, "close": c, "volume": c * 0 + 100}


def test_merge_sources_fills_and_flags():
    from quantmodel.livefeed import merge_sources
    idx = pd.date_range("2026-12-09 09:15", periods=3, freq="5min")
    up = _bars([[100, 50], [101, np.nan], [102, 51]], idx, ["A", "B"])
    fy = _bars([[100, 50], [101, 50.5], [103, 51]], idx, ["A", "B"])
    out, st = merge_sources(up, fy)
    assert out["close"].loc[idx[1], "B"] == 50.5            # gap filled from Fyers
    assert out["close"].loc[idx[2], "A"] == 102             # Upstox kept where both exist
    assert st["filled_from_fyers"] == 1 and st["close_mismatch"] == 1 and st["mismatch_stocks"] == "A"


def test_merge_sources_falls_back_to_one_feed():
    from quantmodel.livefeed import merge_sources
    idx = pd.date_range("2026-12-09 09:15", periods=2, freq="5min")
    up = _bars([[100], [101]], idx, ["A"])
    out, st = merge_sources(up, None)
    assert st["sources"] == "upstox only" and out is up
    with pytest.raises(SystemExit):
        merge_sources(None, None)
