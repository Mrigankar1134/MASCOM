"""Prediction models.

Two complementary forecasters, blended:

1. BookScore: a transparent, hand-weighted factor score encoding the guide's
   rules. It cannot overfit because nothing is fitted.
2. GBMForecaster: gradient-boosted trees (the model class Gu, Kelly and Xiu
   2020 found strongest for return prediction) trained on cross-sectionally
   ranked features. It outputs:
     * score      expected cross-sectional rank of next-month return
     * p_up       probability of beating the universe average
     * q10/q50/q90 quantiles of next-month excess return (the error band)

Training is walk-forward with purging and an embargo (Lopez de Prado 2018):
a model used at date t is fitted only on rows whose label window closed
before t, so no future information leaks into any forecast.
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

from .config import Config, TRADING_DAYS
from .features import FEATURES

# Book-rule weights on ranked features (each in [-0.5, 0.5]); + means higher is better.
BOOK_WEIGHTS: dict[str, float] = {
    # Momentum, but measured patiently (skip the last month) and anchored to
    # the 52-week high: trends persist (Jegadeesh-Titman, George-Hwang).
    "mom_12_1": 0.18,
    "dist_52w_high": 0.14,
    "trend_200": 0.08,
    # "Don't get too caught up in the headlines" (p6): fade the last month.
    "ret_1m": -0.10,
    # Risk-adjusted thinking and drawdown honesty (p43): prefer lower risk.
    "vol_252": -0.14,
    "max_dd_252": 0.10,     # max_dd is negative; less negative is better
    "beta_252": -0.06,      # betting against beta (Frazzini-Pedersen)
    # Concept stocks (p15): lottery-like skew and idiosyncratic risk.
    "skew_63": -0.08,
    "idio_vol_252": -0.06,
    # Scale and liquidity (p8: "anchor portfolios around scale, liquidity").
    "dollar_vol_63": 0.06,
}


def book_score(panel: pd.DataFrame) -> pd.Series:
    """Weighted sum of ranked features; missing features count as neutral."""
    s = pd.Series(0.0, index=panel.index)
    for feat, w in BOOK_WEIGHTS.items():
        if feat in panel:
            s = s + w * panel[feat].fillna(0.0)
    return s


def _gbm_params(seed: int, max_iter: int = 150) -> dict:
    # Heavily regularised: monthly stock returns have very low signal-to-noise.
    return dict(max_iter=max_iter, learning_rate=0.04, max_leaf_nodes=15,
                min_samples_leaf=300, l2_regularization=1.0,
                early_stopping=False, random_state=seed)


@dataclass
class GBMForecaster:
    seed: int = 7
    max_iter: int = 150

    def fit(self, X: pd.DataFrame, y_rank: pd.Series, y_excess: pd.Series) -> "GBMForecaster":
        p = _gbm_params(self.seed, self.max_iter)
        self.reg = HistGradientBoostingRegressor(**p).fit(X, y_rank)
        self.clf = HistGradientBoostingClassifier(**p).fit(X, (y_excess > 0).astype(int))
        ye = y_excess.clip(y_excess.quantile(0.005), y_excess.quantile(0.995))
        self.quantiles = {
            q: HistGradientBoostingRegressor(loss="quantile", quantile=q, **p).fit(X, ye)
            for q in (0.1, 0.5, 0.9)
        }
        self.features_ = list(X.columns)
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        X = X[self.features_]
        out = pd.DataFrame(index=X.index)
        out["ml_score"] = self.reg.predict(X)
        out["p_up"] = self.clf.predict_proba(X)[:, 1]
        for q, m in self.quantiles.items():
            out[f"q{int(q * 100)}"] = m.predict(X)
        # Quantile models are fitted independently; enforce ordering.
        qs = np.sort(out[["q10", "q50", "q90"]].to_numpy(), axis=1)
        out[["q10", "q50", "q90"]] = qs
        return out


def blend(pred: pd.DataFrame, ml_weight: float) -> pd.Series:
    """Per-date rank blend of the ML and book scores into a single score."""
    def xs_rank(s: pd.Series) -> pd.Series:
        return s.groupby(level="date").rank(pct=True)
    if "ml_score" not in pred or pred["ml_score"].isna().all():
        return xs_rank(pred["book_score"])
    return ml_weight * xs_rank(pred["ml_score"]) + (1 - ml_weight) * xs_rank(pred["book_score"])


def training_rows(panel: pd.DataFrame, date_pos: pd.Series, t: pd.Timestamp,
                  cfg: Config) -> pd.DataFrame:
    """Labelled rows whose forward window closed before `t` (purge + embargo)."""
    pt = date_pos[t]
    row_pos = date_pos.reindex(panel.index.get_level_values("date")).to_numpy()
    max_pos = pt - cfg.horizon - cfg.embargo
    min_pos = pt - int(cfg.train_years * TRADING_DAYS)
    mask = (row_pos <= max_pos) & (row_pos >= min_pos) & panel["fwd_rank"].notna().to_numpy()
    return panel[mask]


def walk_forward_predict(panel: pd.DataFrame, trading_dates: pd.DatetimeIndex,
                         predict_dates: list[pd.Timestamp], cfg: Config,
                         use_ml: bool = True, features: list[str] | None = None,
                         checkpoint: str | os.PathLike | None = None) -> pd.DataFrame:
    """Out-of-sample predictions for every date in `predict_dates`.

    `features` names the model's columns (default: the 17 price features).
    With `checkpoint`, the predictions so far and the fitted model are saved
    after every date, and a later call with the same path resumes from there
    with identical results."""
    cols = list(features or FEATURES)
    date_pos = pd.Series(np.arange(len(trading_dates)), index=trading_dates)
    preds = []
    model: GBMForecaster | None = None
    months_since_fit = cfg.retrain_every
    min_rows_days = int(cfg.min_train_years * TRADING_DAYS)
    panel_dates = set(panel.index.get_level_values("date"))
    done: set = set()
    ckpt = Path(checkpoint) if checkpoint else None
    if ckpt is not None and ckpt.exists():
        state = pd.read_pickle(ckpt)
        preds, model, months_since_fit, done = (state["preds"], state["model"],
                                                state["months_since_fit"], set(state["done"]))

    for t in predict_dates:
        if t in done:
            continue
        rows_t = panel.xs(t, level="date", drop_level=False) if t in panel_dates else None
        if rows_t is None or rows_t.empty:
            continue
        out = pd.DataFrame(index=rows_t.index)
        out["book_score"] = book_score(rows_t)

        if use_ml:
            if months_since_fit >= cfg.retrain_every or model is None:
                train = training_rows(panel, date_pos, t, cfg)
                span = 0
                if len(train):
                    first = train.index.get_level_values("date").min()
                    span = date_pos[t] - date_pos[first]
                if span >= min_rows_days and len(train) > 2000:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        model = GBMForecaster(cfg.seed, cfg.gbm_max_iter).fit(
                            train[cols], train["fwd_rank"], train["fwd_excess"])
                    months_since_fit = 0
            if model is not None:
                out = out.join(model.predict(rows_t[cols]))
            months_since_fit += 1
        preds.append(out)
        done.add(t)
        if ckpt is not None:
            tmp = ckpt.with_suffix(".tmp")
            pd.to_pickle({"preds": preds, "model": model, "months_since_fit": months_since_fit,
                          "done": sorted(done)}, tmp)
            os.replace(tmp, ckpt)

    if not preds:
        return pd.DataFrame()
    pred = pd.concat(preds)
    if "ml_score" not in pred:
        pred["ml_score"] = np.nan
    pred["score"] = blend(pred, cfg.ml_weight)
    # Before the first ML fit only the book score exists; use it alone there.
    no_ml = pred["ml_score"].isna()
    if no_ml.any():
        pred.loc[no_ml, "score"] = pred.loc[no_ml, "book_score"].groupby(level="date").rank(pct=True)
    return pred


def fit_latest(panel: pd.DataFrame, trading_dates: pd.DatetimeIndex, cfg: Config,
               features: list[str] | None = None) -> GBMForecaster | None:
    """Model trained on all purged history up to the last date, for live use."""
    cols = list(features or FEATURES)
    date_pos = pd.Series(np.arange(len(trading_dates)), index=trading_dates)
    train = training_rows(panel, date_pos, trading_dates[-1], cfg)
    if len(train) < 2000:
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return GBMForecaster(cfg.seed, cfg.gbm_max_iter).fit(train[cols], train["fwd_rank"], train["fwd_excess"])
