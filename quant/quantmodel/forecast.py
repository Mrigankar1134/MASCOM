"""Multi-horizon forecasts with calibrated confidence, and BUY / AVOID calls.

Horizons (all predictions use only data available at the prediction time):

    next_session  next trading session, open to close (an intraday trade)
    1d            next day, close to close
    1w            5 trading days
    1m            21 trading days
    3m            63 trading days
    1y            252 trading days
    intraday      rest of today, from the latest hourly bar (`hourly.py`)

For each stock and horizon the model gives:

* P(beat index): probability the stock beats the benchmark (NIFTYBEES for India)
  over the horizon;
* P(up): probability the stock's own return is positive;
* a 10-90% range of the return relative to the benchmark.

Where the confidence comes from
-------------------------------
1. A walk-forward test per horizon (`run_walk_forward`): at each date the
   models are trained only on rows whose labels had closed before that date,
   so every prediction is out of sample.
2. Calibration (`calibrate_rolling`): the raw model probabilities are mapped
   to observed frequencies with isotonic regression, fitted each period only
   on earlier out-of-sample predictions. "60%" should then mean that such
   calls were right about 60% of the time.
3. A skill verdict per horizon (`evaluate`):
   - PROVEN: the ranking skill is statistically clear in both halves of the
     test, and BUY calls beat the index after a round trip of trading costs;
   - WEAK: real ranking skill, but smaller than the trading costs;
   - NONE: no reliable skill.
   Only PROVEN horizons issue BUY or AVOID calls. The others say NO CALL and
   show the model's lean for information only.

The models are gradient-boosted trees with the same heavy regularisation as
the main model (`model._gbm_params`).
"""

from __future__ import annotations

import json
import os
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)
from sklearn.isotonic import IsotonicRegression

from .config import TRADING_DAYS
from .features import FEATURES, compute_features, cross_sectional_rank
from .model import _gbm_params

# --------------------------------------------------------------------------- #
# Horizons and costs
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Horizon:
    key: str
    label: str
    h: int                  # steps from prediction to label end (days, or bars for hourly)
    kind: str               # "cc" close->close, "oc" next open->close, "hourly"
    refit: int              # steps between model refits
    sample: int             # training rows taken every `sample` steps
    eval_every: int         # out-of-sample predictions every `eval_every` steps
    train_years: float      # rolling training window
    min_train_years: float  # history needed before the first prediction
    embargo: int            # extra steps between the last training label and t
    intraday: bool = False  # costs of an intraday round trip

    @property
    def label_end(self) -> int:
        """Steps from the prediction date to the date its label is known."""
        return 1 if self.kind == "oc" else self.h


HORIZONS: dict[str, Horizon] = {
    "next_session": Horizon("next_session", "Next session (open to close)", 1, "oc",
                            21, 2, 1, 8, 4, 1, intraday=True),
    "1d": Horizon("1d", "Next day", 1, "cc", 21, 2, 1, 8, 4, 1),
    "1w": Horizon("1w", "1 week", 5, "cc", 21, 2, 1, 8, 4, 2),
    "1m": Horizon("1m", "1 month", 21, "cc", 63, 5, 5, 8, 4, 5),
    "3m": Horizon("3m", "3 months", 63, "cc", 63, 5, 5, 8, 4, 5),
    "6m": Horizon("6m", "6 months", 126, "cc", 63, 5, 5, 10, 4, 10),
    "1y": Horizon("1y", "1 year", 252, "cc", 126, 10, 5, 10, 5, 10),
}
DAILY_ORDER = ["next_session", "1d", "1w", "1m", "3m", "1y"]

# Round-trip cost of an intraday trade (buy and sell the same session), as a
# fraction. India: STT 0.025% on the sell side, stamp duty, exchange and SEBI
# fees, GST, a discount broker's fee and about 0.02% of spread on a large cap.
INTRADAY_COST = {"india": 0.0010, "us": 0.0005, "asx": 0.0015}


def round_trip_cost(hz: Horizon, market: str, cost_bps: float) -> float:
    """Cost of buying and later selling, as a fraction of the amount traded."""
    if hz.intraday:
        return INTRADAY_COST.get(market, 0.0010)
    return 2 * cost_bps / 1e4


# Confidence bands: how far the calibrated P(beat index) sits above or below
# the horizon's normal odds (the share of stocks that beat the index). Over a
# day, for instance, only about 48% of stocks beat the index, because a few
# big winners pull the index average up; 56% is then a strong call.
BAND_ORDER = ["BUY-High", "BUY-Medium", "BUY-Low", "NEUTRAL", "AVOID-Low", "AVOID-Medium", "AVOID-High"]


def band(p: float, base: float = 0.5) -> str:
    """Band of a calibrated probability `p` against the base rate `base`."""
    if not (np.isfinite(p) and np.isfinite(base)):
        return "NEUTRAL"
    d = p - base
    if d >= 0.10:
        return "BUY-High"
    if d >= 0.05:
        return "BUY-Medium"
    if d >= 0.02:
        return "BUY-Low"
    if d > -0.02:
        return "NEUTRAL"
    if d > -0.05:
        return "AVOID-Low"
    if d > -0.10:
        return "AVOID-Medium"
    return "AVOID-High"


# --------------------------------------------------------------------------- #
# Features
# --------------------------------------------------------------------------- #

SHORT_INFO = {
    "ret_1d": "Last day's return",
    "ret_5d": "Last week's return",
    "gap_1d": "Today's opening gap",
    "oc_1d": "Today's open-to-close move",
    "range_1d": "Today's high-low range relative to price",
    "clv_1d": "Where the close sits in today's range (-1 low, +1 high)",
    "relvol_1d": "Today's volume relative to its 50-day median",
    "dist_20d_high": "Distance from the 20-day high",
    "dist_20d_low": "Distance from the 20-day low",
    "vol_21": "1-month volatility",
}
MARKET_INFO = {
    "mkt_ret_1d": "Index return, last day",
    "mkt_ret_5d": "Index return, last week",
    "mkt_ret_21d": "Index return, last month",
    "mkt_ret_252d": "Index return, last year",
    "mkt_vol_21": "Index volatility, last month",
    "mkt_trend_200": "Index relative to its 200-day average",
    "dow": "Day of the week",
}
DAILY_FEATURES = FEATURES + list(SHORT_INFO) + list(MARKET_INFO)
RAW_DAILY = frozenset(MARKET_INFO)      # the same for every stock on a date: not ranked


def daily_features(data, bench: pd.Series) -> dict[str, pd.DataFrame]:
    """All daily features; every window looks backwards from the close at t."""
    c = data.close.astype(float)
    f = compute_features(c, data.volume, bench)
    o = data.open if data.open is not None else c.shift(1)
    hi = data.high if data.high is not None else c
    lo = data.low if data.low is not None else c
    v = data.volume if data.volume is not None else pd.DataFrame(np.nan, index=c.index, columns=c.columns)
    with np.errstate(divide="ignore", invalid="ignore"):
        f["ret_1d"] = c / c.shift(1) - 1
        f["ret_5d"] = c / c.shift(5) - 1
        f["gap_1d"] = o / c.shift(1) - 1
        f["oc_1d"] = c / o - 1
        rng = (hi - lo).where(hi > lo)
        f["range_1d"] = (hi - lo) / c
        f["clv_1d"] = ((c - lo) - (hi - c)) / rng
        f["relvol_1d"] = v / v.shift(1).rolling(50, min_periods=20).median()
        f["dist_20d_high"] = c / hi.rolling(20, min_periods=15).max() - 1
        f["dist_20d_low"] = c / lo.rolling(20, min_periods=15).min() - 1
        f["vol_21"] = np.log(c).diff().rolling(21, min_periods=15).std() * np.sqrt(TRADING_DAYS)
    b = bench.reindex(c.index).ffill().astype(float)
    bl = np.log(b).diff()
    mkt = {
        "mkt_ret_1d": b / b.shift(1) - 1,
        "mkt_ret_5d": b / b.shift(5) - 1,
        "mkt_ret_21d": b / b.shift(21) - 1,
        "mkt_ret_252d": b / b.shift(252) - 1,
        "mkt_vol_21": bl.rolling(21, min_periods=15).std() * np.sqrt(TRADING_DAYS),
        "mkt_trend_200": b / b.rolling(200, min_periods=180).mean() - 1,
        "dow": pd.Series(c.index.dayofweek.astype(float), index=c.index),
    }
    for k, s in mkt.items():
        f[k] = pd.DataFrame(np.repeat(s.to_numpy()[:, None], c.shape[1], axis=1),
                            index=c.index, columns=c.columns)
    return {k: f[k] for k in DAILY_FEATURES}


def daily_labels(data, bench_close: pd.Series, bench_open,
                 hz: Horizon) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(stock return, return in excess of the benchmark) over the horizon.

    For open-to-close labels `bench_open` is the benchmark's open, or a
    (close, open) pair of a separate index with cleaner opens."""
    c = data.close.astype(float)
    b = bench_close.reindex(c.index).ffill().astype(float)
    if hz.kind == "cc":
        fwd = c.shift(-hz.h) / c - 1
        bfwd = b.shift(-hz.h) / b - 1
    elif hz.kind == "oc":
        o = data.open if data.open is not None else c.shift(1)
        oc = c / o - 1
        # Free daily opens have errors: an open outside the day's range, or an
        # open-to-close move beyond the 20% circuit limit, is not a real trade.
        if data.high is not None and data.low is not None:
            bad = (o > data.high * 1.0001) | (o < data.low * 0.9999) | (oc.abs() > 0.20) | (o <= 0)
            oc = oc.mask(bad)
        fwd = oc.shift(-1)
        if isinstance(bench_open, tuple):        # (close, open) of a separate index
            bcl, bop = (x.reindex(c.index) for x in bench_open)
            boc = bcl / bop - 1
        else:
            bop = bench_open.reindex(c.index) if bench_open is not None else b.shift(1)
            boc = b / bop - 1
        bfwd = boc.where(boc.abs() <= 0.20).shift(-1)
    else:
        raise ValueError(hz.kind)
    # A holiday-filled bar has no real trade: no label for it.
    if getattr(data, "repaired", None) is not None:
        rep = data.repaired.reindex_like(c).fillna(False).astype(bool)
        nxt = rep.shift(-hz.label_end, fill_value=False) | rep
        fwd = fwd.mask(nxt)
    return fwd, fwd.sub(bfwd, axis=0)


def long_panel(features: dict[str, pd.DataFrame], raw: frozenset[str], dates: pd.DatetimeIndex,
               fwd: pd.DataFrame | None = None, excess: pd.DataFrame | None = None) -> pd.DataFrame:
    """(date, ticker) frame: ranked features (raw ones as they are) and labels."""
    first = next(iter(features.values()))
    tickers = list(first.columns)
    dates = pd.DatetimeIndex(sorted(set(dates)))
    idx = pd.MultiIndex.from_product([dates, tickers], names=["date", "ticker"])
    cols = {}
    for name, fr in features.items():
        x = fr.reindex(dates)
        cols[name] = (x if name in raw else cross_sectional_rank(x)).to_numpy().ravel()
    if fwd is not None:
        cols["fwd"] = fwd.reindex(dates).to_numpy().ravel()
        cols["excess"] = excess.reindex(dates).to_numpy().ravel()
    p = pd.DataFrame(cols, index=idx)
    if "mom_12_1" in features:       # daily: a stock needs a 12-month history
        p = p[features["mom_12_1"].reindex(dates).notna().to_numpy().ravel()]
    return p


# --------------------------------------------------------------------------- #
# The model for one horizon
# --------------------------------------------------------------------------- #

class HorizonModel:
    """Five heavily regularised boosted-tree models for one horizon:
    P(beat index), P(up), and the 10/50/90% quantiles of the excess return."""

    def __init__(self, seed: int = 7, max_iter: int = 100, max_depth: int | None = None):
        self.seed, self.max_iter, self.max_depth = seed, max_iter, max_depth

    def fit(self, X: pd.DataFrame, fwd: pd.Series, excess: pd.Series, target=None) -> HorizonModel:
        p = _gbm_params(self.seed, self.max_iter)
        p["min_samples_leaf"] = max(50, min(300, len(X) // 200))
        if self.max_depth:
            p["max_depth"] = self.max_depth
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.beat = HistGradientBoostingClassifier(**p).fit(X, (excess > 0).astype(int))
            self.up = HistGradientBoostingClassifier(**p).fit(X, (fwd > 0).astype(int))
            ye = excess.clip(excess.quantile(0.005), excess.quantile(0.995))
            self.q = {q: HistGradientBoostingRegressor(loss="quantile", quantile=q, **p).fit(X, ye)
                      for q in (0.1, 0.5, 0.9)}
        self.features_ = list(X.columns)
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        X = X[self.features_]
        out = pd.DataFrame(index=X.index)
        out["p_beat_raw"] = self.beat.predict_proba(X)[:, 1]
        out["p_up_raw"] = self.up.predict_proba(X)[:, 1]
        qs = np.sort(np.column_stack([self.q[q].predict(X) for q in (0.1, 0.5, 0.9)]), axis=1)
        out["q10"], out["q50"], out["q90"] = qs[:, 0], qs[:, 1], qs[:, 2]
        return out


class LinearHorizonModel:
    """Regularised linear baseline with the same outputs as `HorizonModel`:
    logistic regressions for P(beat) and P(up), a ridge regression for the
    excess return, and a normal band around it for the quantiles."""

    def __init__(self, seed: int = 7, C: float = 0.05, alpha: float = 50.0, **_):
        self.C, self.alpha = C, alpha

    def _prep(self, X: pd.DataFrame, fit: bool = False) -> np.ndarray:
        A = X.to_numpy(float)
        if fit:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.mu_ = np.nanmean(A, axis=0)
                self.sd_ = np.nanstd(A, axis=0)
            self.sd_[~np.isfinite(self.sd_) | (self.sd_ == 0)] = 1.0
            self.mu_[~np.isfinite(self.mu_)] = 0.0
        Z = (A - self.mu_) / self.sd_
        return np.nan_to_num(Z, nan=0.0, posinf=0.0, neginf=0.0)

    def fit(self, X: pd.DataFrame, fwd: pd.Series, excess: pd.Series, target=None) -> LinearHorizonModel:
        from sklearn.linear_model import LogisticRegression, Ridge
        Z = self._prep(X, fit=True)
        self.beat = LogisticRegression(C=self.C, max_iter=500).fit(Z, (excess > 0).astype(int))
        self.up = LogisticRegression(C=self.C, max_iter=500).fit(Z, (fwd > 0).astype(int))
        ye = excess.clip(excess.quantile(0.005), excess.quantile(0.995))
        self.reg = Ridge(alpha=self.alpha).fit(Z, ye)
        self.resid_sd_ = float(np.std(ye - self.reg.predict(Z)))
        self.features_ = list(X.columns)
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        Z = self._prep(X[self.features_])
        out = pd.DataFrame(index=X.index)
        out["p_beat_raw"] = self.beat.predict_proba(Z)[:, 1]
        out["p_up_raw"] = self.up.predict_proba(Z)[:, 1]
        m = self.reg.predict(Z)
        out["q10"], out["q50"], out["q90"] = m - 1.2816 * self.resid_sd_, m, m + 1.2816 * self.resid_sd_
        return out


class BlendHorizonModel:
    """Boosted trees and the linear model, blended. Scores are combined as
    within-date percentile ranks (`weight_linear` on the linear side), so the
    two scales do not matter; P(up) and the quantiles are averaged."""

    def __init__(self, weight_linear: float = 0.5, seed: int = 7, max_iter: int = 100):
        self.w = weight_linear
        self.trees = HorizonModel(seed, max_iter)
        self.linear = LinearHorizonModel(seed)

    def fit(self, X: pd.DataFrame, fwd: pd.Series, excess: pd.Series, target=None) -> BlendHorizonModel:
        self.trees.fit(X, fwd, excess)
        self.linear.fit(X, fwd, excess)
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        a, b = self.trees.predict(X), self.linear.predict(X)
        out = pd.DataFrame(index=X.index)
        rk = lambda s: s.rank(pct=True) if len(s) > 1 else s * 0 + 0.5  # noqa: E731
        out["p_beat_raw"] = (1 - self.w) * rk(a["p_beat_raw"]) + self.w * rk(b["p_beat_raw"])
        out["p_up_raw"] = (1 - self.w) * a["p_up_raw"] + self.w * b["p_up_raw"]
        for q in ("q10", "q50", "q90"):
            out[q] = (1 - self.w) * a[q] + self.w * b[q]
        return out


def _target_kw(tr: pd.DataFrame) -> dict:
    return {"target": tr["target"]} if "target" in tr else {}


class ResidualRidgeModel(LinearHorizonModel):
    """Ridge on a risk-adjusted, sector-neutral target (see `sector_resid_target`):
    the stock's return minus its sector's median, divided by its own trailing
    volatility over the horizon. The score (p_beat_raw) is a monotone squashing
    of the prediction, so calibration maps it to P(beat index) as before."""

    def fit(self, X: pd.DataFrame, fwd: pd.Series, excess: pd.Series, target=None) -> ResidualRidgeModel:
        from sklearn.linear_model import LogisticRegression, Ridge
        if target is None:
            raise ValueError("ResidualRidgeModel needs the 'target' column")
        Z = self._prep(X, fit=True)
        ok = np.isfinite(np.asarray(target, float))
        t = np.asarray(target, float)[ok]
        t = np.clip(t, np.quantile(t, 0.005), np.quantile(t, 0.995))
        self.score = Ridge(alpha=self.alpha).fit(Z[ok], t)
        self.score_sd_ = float(np.std(self.score.predict(Z[ok]))) or 1.0
        self.up = LogisticRegression(C=self.C, max_iter=500).fit(Z, (fwd > 0).astype(int))
        ye = excess.clip(excess.quantile(0.005), excess.quantile(0.995))
        self.reg = Ridge(alpha=self.alpha).fit(Z, ye)
        self.resid_sd_ = float(np.std(ye - self.reg.predict(Z)))
        self.features_ = list(X.columns)
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        Z = self._prep(X[self.features_])
        out = pd.DataFrame(index=X.index)
        out["p_beat_raw"] = 1 / (1 + np.exp(-self.score.predict(Z) / self.score_sd_))
        out["p_up_raw"] = self.up.predict_proba(Z)[:, 1]
        m = self.reg.predict(Z)
        out["q10"], out["q50"], out["q90"] = m - 1.2816 * self.resid_sd_, m, m + 1.2816 * self.resid_sd_
        return out


class LGBMResidModel(ResidualRidgeModel):
    """Gradient-boosted trees (LightGBM) on the same sector-neutral, volatility-scaled
    target as `ResidualRidgeModel`.

    objective="huber": regression with a Huber loss (delta 1 on a target measured in
    volatility units), so a few huge single-stock moves cannot dominate the splits.
    objective="lambdarank": learning to rank within each date; the relevance label is
    the target's quintile on that date (0-4), so only the ordering of stocks matters.
    Shallow, heavily regularised trees: 74-183 stocks per date is a small cross-section."""

    def __init__(self, objective: str = "huber", seed: int = 7, **kw):
        super().__init__(seed=seed, **kw)
        self.objective, self.seed = objective, seed

    def _params(self) -> dict:
        return dict(n_estimators=300, learning_rate=0.03, num_leaves=15, max_depth=4, min_child_samples=300,
                    subsample=0.7, subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0,
                    random_state=self.seed, n_jobs=int(os.environ.get("OMP_NUM_THREADS", "2")), verbose=-1)

    def fit(self, X: pd.DataFrame, fwd: pd.Series, excess: pd.Series, target=None) -> LGBMResidModel:
        import lightgbm as lgb
        from sklearn.linear_model import LogisticRegression, Ridge
        if target is None:
            raise ValueError("LGBMResidModel needs the 'target' column")
        Z = self._prep(X, fit=True)
        t = pd.Series(np.asarray(target, float), index=X.index)
        ok = t.notna().to_numpy()
        Xo, to = X[ok], t[ok]
        lo_, hi_ = np.quantile(to, [0.005, 0.995])
        to = to.clip(lo_, hi_)
        if self.objective == "lambdarank":
            order = np.argsort(Xo.index.get_level_values(0), kind="stable")
            Xo, to = Xo.iloc[order], to.iloc[order]
            d = Xo.index.get_level_values(0)
            rel = to.groupby(d).rank(pct=True).mul(5).clip(upper=4.999).astype(int)
            sizes = pd.Series(1, index=d).groupby(level=0, sort=False).size().to_numpy()
            self.score = lgb.LGBMRanker(objective="lambdarank", **self._params()).fit(
                Xo.to_numpy(float), rel.to_numpy(), group=sizes)
        else:
            self.score = lgb.LGBMRegressor(objective="huber", alpha=1.0, **self._params()).fit(
                Xo.to_numpy(float), to.to_numpy())
        self.score_sd_ = float(np.std(self.score.predict(Xo.to_numpy(float)))) or 1.0
        self.up = LogisticRegression(C=self.C, max_iter=500).fit(Z, (fwd > 0).astype(int))
        ye = excess.clip(excess.quantile(0.005), excess.quantile(0.995))
        self.reg = Ridge(alpha=self.alpha).fit(Z, ye)
        self.resid_sd_ = float(np.std(ye - self.reg.predict(Z)))
        self.features_ = list(X.columns)
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        out = super().predict(X)
        s = self.score.predict(X[self.features_].to_numpy(float))
        out["p_beat_raw"] = 1 / (1 + np.exp(-(s - np.mean(s)) / self.score_sd_))
        return out


class RankBlendModel:
    """Within-date rank average of several score models (e.g. Ridge and LightGBM,
    whose errors are only loosely correlated). Other outputs come from the first."""

    def __init__(self, makers, weights=None):
        self.models = [m() for m in makers]
        self.w = np.asarray(weights if weights is not None else [1.0] * len(self.models), float)
        self.w = self.w / self.w.sum()

    def fit(self, X, fwd, excess, target=None) -> RankBlendModel:
        for m in self.models:
            m.fit(X, fwd, excess, target=target)
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        outs = [m.predict(X) for m in self.models]
        out = outs[0].copy()
        rk = lambda s: s.rank(pct=True) if len(s) > 1 else s * 0 + 0.5  # noqa: E731
        out["p_beat_raw"] = sum(w * rk(o["p_beat_raw"]) for w, o in zip(self.w, outs))
        return out


def sector_resid_target(fwd: pd.DataFrame, close: pd.DataFrame, sectors: dict[str, str], h: int) -> pd.DataFrame:
    """(return - sector median return) / (trailing 63-day daily volatility x sqrt(h)).
    Volatility uses only prices up to t; sectors with one stock use the
    cross-sectional median."""
    vol = np.log(close).diff().rolling(63, min_periods=40).std() * np.sqrt(h)
    sec = pd.Series({t: sectors.get(t, "Other") for t in fwd.columns})
    med = pd.DataFrame(index=fwd.index, columns=fwd.columns, dtype=float)
    allmed = fwd.median(axis=1)
    for s_, cols in sec.groupby(sec).groups.items():
        cols = list(cols)
        m = fwd[cols].median(axis=1) if len(cols) >= 3 else allmed
        med[cols] = np.repeat(m.to_numpy()[:, None], len(cols), axis=1)
    return (fwd - med) / vol.replace(0, np.nan)


NEUTRAL_BY = ("dollar_vol_63", "beta_252")


def neutralize(panel: pd.DataFrame, features: list[str], by=NEUTRAL_BY) -> tuple[pd.DataFrame, list[str]]:
    """Remove size and beta from every ranked feature: on each date, regress the
    feature on the ranked size and beta and keep the residual. The size and beta
    features themselves are dropped from the feature list."""
    by = [b for b in by if b in panel]
    feats = [f for f in features if f not in by]
    rank_cols = [f for f in feats if f not in RAW_DAILY]
    B_all = panel[by].to_numpy(float)
    Y_all = panel[rank_cols].to_numpy(float)
    vals = Y_all.copy()
    codes, _ = pd.factorize(panel.index.get_level_values(0))
    order = np.argsort(codes, kind="stable")
    bounds = np.flatnonzero(np.diff(codes[order])) + 1
    for rows in np.split(order, bounds):
        B = B_all[rows]
        ok = np.isfinite(B).all(axis=1)
        if ok.sum() < 10:
            continue
        A = np.column_stack([np.ones(ok.sum()), B[ok]])
        Y = Y_all[rows][ok]
        coef, *_ = np.linalg.lstsq(A, np.where(np.isfinite(Y), Y, 0.0), rcond=None)
        vals[rows[ok]] = Y - A @ coef
    out = panel.copy()
    out[rank_cols] = vals
    return out, feats


def _train_mask(row_pos: np.ndarray, labelled: np.ndarray, pt: int, hz: Horizon,
                steps_per_year: float, purge: bool = True) -> np.ndarray:
    """Rows whose label was known before step `pt` (purge + embargo), inside the
    rolling window, every `sample` steps. `purge=False` (audit only) keeps
    rows whose label window runs past `pt`: that leaks the future."""
    max_pos = pt - hz.label_end - hz.embargo if purge else pt - 1
    min_pos = pt - int(hz.train_years * steps_per_year)
    return (row_pos <= max_pos) & (row_pos >= min_pos) & labelled & (row_pos % hz.sample == 0)


def run_walk_forward(panel: pd.DataFrame, steps: pd.DatetimeIndex, hz: Horizon,
                     features: list[str], start: pd.Timestamp | None = None,
                     checkpoint: str | os.PathLike | None = None,
                     steps_per_year: float = TRADING_DAYS, seed: int = 7,
                     max_iter: int = 100, min_rows: int = 3000,
                     warmup_years: float = 1.0, model_factory=None,
                     purge: bool = True) -> pd.DataFrame:
    """Out-of-sample predictions for every `eval_every`-th step, with labels.

    The first prediction comes `warmup_years` (feature history) plus
    `hz.min_train_years` (training history) after the first step.

    With `checkpoint`, progress is saved at every refit and resumed exactly.
    """
    pos = pd.Series(np.arange(len(steps)), index=steps)
    dates = panel.index.get_level_values(0)
    row_pos = pos.reindex(dates).to_numpy()
    labelled = panel["excess"].notna().to_numpy() & panel["fwd"].notna().to_numpy()
    first_ok = steps[0] + pd.DateOffset(days=int(365.25 * (hz.min_train_years + warmup_years)))
    t0 = max(first_ok, start) if start is not None else first_ok
    eval_steps = [t for i, t in enumerate(steps) if t >= t0 and i % hz.eval_every == 0]
    eval_set = set(dates.unique())

    ck = Path(checkpoint) if checkpoint else None
    state = {"preds": [], "model": None, "fit_pos": -10**9, "done": set()}
    if ck is not None and ck.exists():
        state = pd.read_pickle(ck)

    def save():
        if ck is not None:
            tmp = ck.with_suffix(".tmp")
            pd.to_pickle(state, tmp)
            os.replace(tmp, ck)

    min_span = int(hz.min_train_years * steps_per_year)
    for t in eval_steps:
        if t in state["done"] or t not in eval_set:
            continue
        pt = int(pos[t])
        if pt - state["fit_pos"] >= hz.refit or state["model"] is None:
            m = _train_mask(row_pos, labelled, pt, hz, steps_per_year, purge)
            if m.sum() >= min_rows and (pt - np.nanmin(row_pos[m]) >= min_span):
                tr = panel[m]
                mk = model_factory or (lambda: HorizonModel(seed, max_iter))
                state["model"] = mk().fit(tr[features], tr["fwd"], tr["excess"], **_target_kw(tr))
                state["fit_pos"] = pt
                save()
        if state["model"] is None:
            continue
        rows = panel.xs(t, level=0, drop_level=False)
        out = state["model"].predict(rows[features])
        out["fwd"], out["excess"] = rows["fwd"], rows["excess"]
        for extra in ("target", "secrel"):
            if extra in rows:
                out[extra] = rows[extra]
        out["fit_date"] = steps[state["fit_pos"]]
        le = pt + hz.label_end
        out["label_end"] = steps[le] if le < len(steps) else pd.NaT
        state["preds"].append(out)
        state["done"].add(t)
    save()
    if not state["preds"]:
        return pd.DataFrame()
    return pd.concat(state["preds"]).sort_index()


def fit_latest(panel: pd.DataFrame, steps: pd.DatetimeIndex, hz: Horizon, features: list[str],
               steps_per_year: float = TRADING_DAYS, seed: int = 7, max_iter: int = 100,
               min_rows: int = 3000, model_factory=None) -> HorizonModel | None:
    """Model trained on all purged history before the last step, for live use."""
    pos = pd.Series(np.arange(len(steps)), index=steps)
    row_pos = pos.reindex(panel.index.get_level_values(0)).to_numpy()
    labelled = panel["excess"].notna().to_numpy() & panel["fwd"].notna().to_numpy()
    m = _train_mask(row_pos, labelled, len(steps) - 1, hz, steps_per_year)
    if m.sum() < min_rows:
        return None
    tr = panel[m]
    mk = model_factory or (lambda: HorizonModel(seed, max_iter))
    return mk().fit(tr[features], tr["fwd"], tr["excess"], **_target_kw(tr))


# --------------------------------------------------------------------------- #
# Calibration and evaluation
# --------------------------------------------------------------------------- #

def _iso(p: np.ndarray, y: np.ndarray) -> IsotonicRegression:
    return IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds="clip").fit(p, y)


def calibrate_rolling(oos: pd.DataFrame, period: str = "Y", min_rows: int = 2000) -> pd.DataFrame:
    """Add p_beat / p_up: raw probabilities mapped by isotonic regression fitted,
    for each period, only on earlier rows whose labels had closed before the
    period starts. Also adds the matching base rates (for the Brier skill)."""
    oos = oos.copy()
    d = oos.index.get_level_values(0)
    per = d.to_period(period)
    for col in ("p_beat", "p_up", "base_beat", "base_up"):
        oos[col] = np.nan
    y_beat = (oos["excess"] > 0).astype(float).to_numpy()
    y_up = (oos["fwd"] > 0).astype(float).to_numpy()
    ok = oos["excess"].notna().to_numpy() & oos["fwd"].notna().to_numpy()
    le = pd.DatetimeIndex(oos["label_end"])
    for pr in per.unique().sort_values():
        start = pr.start_time
        train = ok & np.asarray(le < start)
        if train.sum() < min_rows:
            continue
        here = np.asarray(per == pr)
        for raw, y, col, base in (("p_beat_raw", y_beat, "p_beat", "base_beat"),
                                  ("p_up_raw", y_up, "p_up", "base_up")):
            iso = _iso(oos[raw].to_numpy()[train], y[train])
            oos.loc[here, col] = iso.predict(oos[raw].to_numpy()[here])
            oos.loc[here, base] = y[train].mean()
    return oos


def calibrator(oos: pd.DataFrame) -> dict[str, IsotonicRegression]:
    """Isotonic maps fitted on every labelled out-of-sample row, for live use."""
    ok = oos["excess"].notna() & oos["fwd"].notna()
    o = oos[ok]
    return {"p_beat": _iso(o["p_beat_raw"].to_numpy(), (o["excess"] > 0).to_numpy(float)),
            "p_up": _iso(o["p_up_raw"].to_numpy(), (o["fwd"] > 0).to_numpy(float))}


def nw_t(x: pd.Series | np.ndarray, lag: int) -> float:
    """Newey-West t-statistic of the mean of a time series."""
    a = np.asarray(x, float)
    a = a[np.isfinite(a)]
    n = len(a)
    if n < 10:
        return np.nan
    e = a - a.mean()
    lag = int(max(0, min(lag, n // 4)))
    s = e @ e / n
    for k in range(1, lag + 1):
        s += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(a.mean() / np.sqrt(s / n)) if s > 0 else np.nan


def _xs_ic(g: pd.DataFrame) -> float:
    g = g[["p_beat_raw", "excess"]].dropna()
    if len(g) < 8:
        return np.nan
    return float(g["p_beat_raw"].rank().corr(g["excess"].rank()))


def evaluate(oos: pd.DataFrame, hz: Horizon, cost: float, cluster: str | None = None) -> dict:
    """Skill of one horizon on its calibrated out-of-sample predictions.

    `cluster` groups dates into independent units for the t-statistics (for
    hourly predictions, the trading session)."""
    o = oos.dropna(subset=["p_beat", "excess", "fwd"])
    if o.empty:
        return {"verdict": "NONE", "reason": "not enough out-of-sample history", "n": 0}
    d = o.index.get_level_values(0)
    key = d if cluster is None else pd.Index(o[cluster])
    lag = 0 if cluster is not None else max(1, int(np.ceil(hz.label_end / hz.eval_every)))

    ic = o.groupby(level=0).apply(_xs_ic).dropna()
    if cluster is not None:
        ic = ic.groupby(o.groupby(level=0)[cluster].first().reindex(ic.index)).mean()
    half = len(ic) // 2
    y = (o["excess"] > 0).astype(float)
    brier = float(((o["p_beat"] - y) ** 2).mean())
    brier0 = float(((o["base_beat"] - y) ** 2).mean())
    from sklearn.metrics import roc_auc_score
    try:
        auc = float(roc_auc_score(y, o["p_beat_raw"]))
    except ValueError:
        auc = np.nan

    o = o.assign(band=[band(p, b) for p, b in zip(o["p_beat"], o["base_beat"])], _key=np.asarray(key))
    rows = {}
    for b in BAND_ORDER:
        g = o[o["band"] == b]
        if g.empty:
            rows[b] = {"n": 0}
            continue
        per = g.groupby("_key")["excess"].mean()
        buy = b.startswith("BUY")
        right = (g["excess"] > 0) if buy or b == "NEUTRAL" else (g["excess"] < 0)
        rows[b] = {"n": len(g), "periods": len(per), "hit": float(right.mean()),
                   "mean_excess": float(g["excess"].mean()),
                   "net_excess": float(g["excess"].mean() - cost) if buy else np.nan,
                   "mean_return": float(g["fwd"].mean()),
                   "up_rate": float((g["fwd"] > 0).mean()),
                   "t": nw_t(per.sort_index(), lag)}

    buy = o[o["band"].str.startswith("BUY")]
    buy_net = buy.groupby("_key")["excess"].mean().sort_index() - cost
    avoid = o[o["band"].str.startswith("AVOID")]
    avoid_ex = avoid.groupby("_key")["excess"].mean().sort_index()
    # Selection skill: calls against the average stock of the universe on the
    # same date. Survivorship (today's constituents) lifts every stock against
    # the index alike, so this difference is largely free of it.
    allm = o.groupby("_key")["excess"].mean()
    buy_sel = (buy.groupby("_key")["excess"].mean() - allm).dropna().sort_index()
    avoid_sel = (avoid.groupby("_key")["excess"].mean() - allm).dropna().sort_index()
    rel = (o.assign(bin=pd.qcut(o["p_beat"].rank(method="first"), 10, labels=False))
           .groupby("bin").agg(predicted=("p_beat", "mean"), observed=("excess", lambda s: (s > 0).mean()),
                               n=("excess", "size")))

    # Tiers: deciles of the model's score within each date (10 = top), with how
    # each decile did against the index and against the average stock.
    dec = np.ceil(o.groupby(level=0)["p_beat_raw"].rank(pct=True) * 10).clip(1, 10).astype(int)
    vs_avg = o["excess"] - o.groupby("_key")["excess"].transform("mean")
    deciles = {}
    for k in range(1, 11):
        m_ = (dec == k).to_numpy()
        if m_.any():
            deciles[str(k)] = {"n": int(m_.sum()), "hit": float((o["excess"][m_] > 0).mean()),
                               "mean_excess": float(o["excess"][m_].mean()),
                               "vs_avg": float(vs_avg[m_].mean())}

    res = {
        "horizon": hz.key, "label": hz.label, "cost_round_trip": cost, "deciles": deciles,
        "n": len(o), "dates": int(d.nunique()), "base_rate": float(y.mean()),
        "start": str(d.min().date()), "end": str(d.max().date()),
        "ic_mean": float(ic.mean()), "ic_t": nw_t(ic, lag),
        "ic_first_half": float(ic.iloc[:half].mean()), "ic_second_half": float(ic.iloc[half:].mean()),
        "auc": auc, "brier_skill": 1 - brier / brier0 if brier0 > 0 else np.nan,
        "buy_n": len(buy), "buy_net_excess": float(buy_net.mean()) if len(buy_net) else np.nan,
        "buy_net_t": nw_t(buy_net, lag) if len(buy_net) else np.nan,
        "avoid_n": len(avoid), "avoid_excess": float(avoid_ex.mean()) if len(avoid_ex) else np.nan,
        "avoid_t": nw_t(avoid_ex, lag) if len(avoid_ex) else np.nan,
        "bands": rows,
        "reliability": rel.reset_index(drop=True).to_dict(orient="list"),
    }
    res["buy_vs_avg"] = float(buy_sel.mean()) if len(buy_sel) else np.nan
    res["buy_vs_avg_t"] = nw_t(buy_sel, lag) if len(buy_sel) else np.nan
    res["avoid_vs_avg"] = float(avoid_sel.mean()) if len(avoid_sel) else np.nan
    res["avoid_vs_avg_t"] = nw_t(avoid_sel, lag) if len(avoid_sel) else np.nan
    fin = lambda x: x is not None and np.isfinite(x)  # noqa: E731
    real = (res["ic_t"] >= 2.0 and res["ic_first_half"] > 0 and res["ic_second_half"] > 0)
    # BUY calls must beat the index after costs AND beat the average stock
    # (selection skill, not survivorship).
    pays = (fin(res["buy_net_t"]) and res["buy_net_excess"] > 0 and res["buy_net_t"] >= 2.0
            and fin(res["buy_vs_avg_t"]) and res["buy_vs_avg"] > 0 and res["buy_vs_avg_t"] >= 2.0)
    # Avoiding a stock costs nothing, so AVOID calls need skill, not a cost
    # hurdle: they must lag both the index and the average stock.
    res["avoid_proven"] = bool(real and fin(res["avoid_t"]) and res["avoid_excess"] < 0
                               and res["avoid_t"] <= -2.0 and fin(res["avoid_vs_avg_t"])
                               and res["avoid_vs_avg"] < 0 and res["avoid_vs_avg_t"] <= -2.0)
    if real and pays:
        res["verdict"], res["reason"] = ("PROVEN", "clear ranking skill; BUY calls beat the index after "
                                         "costs and beat the average stock")
    elif real:
        res["verdict"], res["reason"] = ("WEAK", "real ranking skill, but BUY calls do not clear trading "
                                         "costs, or do not beat the average stock")
    else:
        why = (f"ranking skill t = {res['ic_t']:.1f}" if np.isfinite(res["ic_t"]) else "no skill")
        if np.isfinite(res["ic_t"]) and res["ic_t"] >= 2.0:
            why += ", not stable across the two halves of the test"
        res["verdict"], res["reason"] = "NONE", f"no reliable edge ({why})"
    return res


# --------------------------------------------------------------------------- #
# Calls
# --------------------------------------------------------------------------- #

def make_call(p_beat: float, verdict: str, base: float = 0.5,
              avoid_proven: bool = False) -> tuple[str, str]:
    """(call, confidence) from a calibrated probability and the horizon's base
    rate. BUY calls need a PROVEN horizon; AVOID calls need the horizon's past
    AVOID calls to have lagged the index and the average stock (`avoid_proven`).
    The two sides are judged separately: a model can be good at finding
    winners and poor at spotting losers, or the reverse."""
    b = band(p_beat, base)
    if b.startswith("BUY"):
        return ("BUY", b.split("-")[1]) if verdict == "PROVEN" else ("NO CALL", "—")
    if b.startswith("AVOID"):
        return ("AVOID", b.split("-")[1]) if avoid_proven else ("NO CALL", "—")
    return ("HOLD / NEUTRAL", "—") if (verdict == "PROVEN" or avoid_proven) else ("NO CALL", "—")


def track_record(skill: dict, p_beat: float) -> str:
    """One line on how past calls in the same band turned out."""
    b = band(p_beat, skill.get("base_rate", 0.5))
    r = skill.get("bands", {}).get(b, {})
    if not r or not r.get("n"):
        return "no past calls in this band"
    what = "beat the index" if b.startswith("BUY") or b == "NEUTRAL" else "lagged the index"
    return (f"past {b} calls: {r['n']:,}, {r['hit']:.0%} {what}, "
            f"average {r['mean_excess']:+.2%} vs index")


def save_skill(skill: dict, path: Path) -> None:
    def conv(x):
        if isinstance(x, (np.floating, float)):
            return None if not np.isfinite(x) else float(x)
        if isinstance(x, (np.integer,)):
            return int(x)
        if isinstance(x, dict):
            return {k: conv(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [conv(v) for v in x]
        return x
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(conv(skill), indent=1))
    os.replace(tmp, path)
