"""Walk-forward backtest.

At each month end t:
  1. features use prices up to t only;
  2. the model was fitted on rows whose labels closed before t (purged);
  3. the top-N names get inverse-volatility weights with stock and sector caps;
  4. exposure is scaled by volatility targeting and the market regime;
  5. trading costs are charged on turnover;
  6. weights drift with prices until the next month end.

Benchmarks: the market index (buy and hold) and an equal-weight portfolio of
the whole universe, rebalanced monthly with the same costs.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import Config, TRADING_DAYS
from .features import FEATURES, build_panel, compute_features
from .metrics import ic_summary, information_coefficients, perf_stats, quantile_spread
from .model import walk_forward_predict
from .portfolio import select_and_weight, vol_target_scale
from .regime import regime_frame


@dataclass
class BacktestResult:
    returns: pd.DataFrame                 # daily: strategy, equal_weight, benchmark
    stats: pd.DataFrame
    ic: pd.DataFrame
    ic_stats: pd.DataFrame
    quintiles: pd.Series
    holdings: dict[pd.Timestamp, pd.Series]
    exposure: pd.Series
    turnover: pd.Series
    predictions: pd.DataFrame
    config: Config
    notes: list[str] = field(default_factory=list)


def month_end_dates(index: pd.DatetimeIndex) -> list[pd.Timestamp]:
    s = index.to_series()
    return list(s.groupby(index.to_period("M")).max())


def _simulate(weights_by_date: dict[pd.Timestamp, pd.Series], rets: pd.DataFrame,
              cost_bps: float) -> tuple[pd.Series, pd.Series]:
    """Daily returns of a portfolio rebalanced to the given weights."""
    dates = sorted(weights_by_date)
    daily = pd.Series(0.0, index=rets.index)
    turnover = pd.Series(dtype=float)
    prev_end = pd.Series(dtype=float)        # drifted weights before rebalance
    for k, t in enumerate(dates):
        w = weights_by_date[t]
        end = dates[k + 1] if k + 1 < len(dates) else rets.index[-1]
        period = rets.loc[(rets.index > t) & (rets.index <= end)]
        all_names = w.index.union(prev_end.index)
        to = float((w.reindex(all_names, fill_value=0) - prev_end.reindex(all_names, fill_value=0)).abs().sum())
        turnover[t] = to
        cost = to * cost_bps / 1e4
        if period.empty:
            continue
        r = period.reindex(columns=w.index).fillna(0.0)
        growth = (1 + r).cumprod()
        cash = 1.0 - w.sum()
        value = cash + growth.mul(w, axis=1).sum(axis=1)
        prev_value = pd.concat([pd.Series([1.0], index=[t]), value.iloc[:-1]])
        prev_value.index = value.index
        port = value / prev_value.to_numpy() - 1
        port.iloc[0] -= cost
        daily.loc[port.index] = port.to_numpy()
        prev_end = growth.iloc[-1] * w / value.iloc[-1]
    return daily, turnover


def run_backtest(close: pd.DataFrame, benchmark: pd.Series, cfg: Config,
                 volume: pd.DataFrame | None = None,
                 sectors: dict[str, str] | None = None,
                 fred: dict[str, pd.Series] | None = None,
                 use_ml: bool = True, start: str | None = None,
                 predictions: pd.DataFrame | None = None,
                 score_mode: str = "blend",
                 regime_extras: dict[str, pd.Series] | None = None,
                 extra_features: dict[str, pd.DataFrame] | None = None,
                 raw_features: frozenset[str] = frozenset(),
                 checkpoint: str | None = None) -> BacktestResult:
    """Run the walk-forward backtest.

    `predictions` lets an ablation reuse an earlier run's out-of-sample
    forecasts. `score_mode` picks the ranking signal: "blend" (default),
    "ml" (ML forecast only) or "book" (book rules only). `extra_features`
    (such as the technical-analysis block) are added to the model's columns;
    names in `raw_features` enter unranked. `checkpoint` makes the
    walk-forward resumable (see `walk_forward_predict`).
    """
    close = close.sort_index()
    benchmark = benchmark.reindex(close.index).ffill()
    feats = compute_features(close, volume, benchmark)
    model_cols = list(FEATURES)
    for k, v in (extra_features or {}).items():
        feats[k] = v.reindex(index=close.index, columns=close.columns)
        model_cols.append(k)
    rets = close / close.shift(1) - 1

    rebal = month_end_dates(close.index)
    warmup = close.index[min(TRADING_DAYS + 30, len(close.index) - 1)]
    rebal = [d for d in rebal if d >= warmup]
    sample = close.index[::cfg.sample_every]
    panel = build_panel(close, feats, sample.union(pd.DatetimeIndex(rebal)), cfg.horizon,
                        raw_features=raw_features)

    # First trading rebalance once enough history exists to train the ML model.
    first_trade = close.index[0] + pd.DateOffset(years=1) + pd.DateOffset(years=cfg.min_train_years)
    if start:
        first_trade = max(first_trade, pd.Timestamp(start))
    trade_dates = [d for d in rebal if d >= first_trade]
    if len(trade_dates) < 6:
        raise ValueError("Not enough history for a walk-forward backtest; use an earlier start date.")

    if predictions is None:
        pred = walk_forward_predict(panel, close.index, trade_dates, cfg, use_ml=use_ml,
                                    features=model_cols, checkpoint=checkpoint)
    else:
        pred = predictions.copy()
    if score_mode == "ml" and pred["ml_score"].notna().any():
        pred["score"] = pred["ml_score"].groupby(level="date").rank(pct=True)
        pred["score"] = pred["score"].fillna(pred["book_score"].groupby(level="date").rank(pct=True))
    elif score_mode == "book":
        pred["score"] = pred["book_score"].groupby(level="date").rank(pct=True)
    elif score_mode == "blend" and predictions is not None:
        from .model import blend
        pred["score"] = blend(pred, cfg.ml_weight)
        no_ml = pred["ml_score"].isna()
        pred.loc[no_ml, "score"] = pred.loc[no_ml, "book_score"].groupby(level="date").rank(pct=True)
    regime = (regime_frame(benchmark, fred, cfg.min_exposure, extras=regime_extras)
              if cfg.use_regime else None)

    weights, ew_weights, exposure = {}, {}, {}
    for t in trade_dates:
        if t not in pred.index.get_level_values("date"):
            continue
        p = pred.xs(t, level="date")
        vols = feats["vol_63"].loc[t]
        w = select_and_weight(p["score"], vols, cfg, sectors)
        scale = vol_target_scale(w, rets.loc[:t], cfg.vol_target)
        if regime is not None:
            scale *= float(regime["risk_multiplier"].get(t, 1.0))
        weights[t] = w * scale
        exposure[t] = float(weights[t].sum())
        avail = p.index
        ew_weights[t] = pd.Series(1.0 / len(avail), index=avail)

    strat, turnover = _simulate(weights, rets, cfg.cost_bps)
    ew, _ = _simulate(ew_weights, rets, cfg.cost_bps)
    first = min(weights)
    bench_ret = benchmark / benchmark.shift(1) - 1
    daily = pd.DataFrame({"strategy": strat, "equal_weight": ew, "benchmark": bench_ret})
    daily = daily.loc[daily.index > first].fillna(0.0)

    stats = pd.DataFrame({c: perf_stats(daily[c]) for c in daily}).T
    stats.loc["strategy", "AvgTurnover"] = turnover.mean()
    stats.loc["strategy", "AvgExposure"] = float(np.mean(list(exposure.values())))
    excess = daily["strategy"] - daily["benchmark"]
    te = excess.std() * np.sqrt(TRADING_DAYS)
    stats.loc["strategy", "InfoRatio_vs_bench"] = excess.mean() * TRADING_DAYS / te if te > 0 else np.nan

    realized = panel["fwd_ret"]
    ic = information_coefficients(pred, realized)
    notes = [
        "Universe = today's constituents, so results carry survivorship bias "
        "(companies that failed or were delisted are missing); treat returns as optimistic.",
        "Cash earns 0% in the simulation, which understates returns when exposure < 100%.",
        f"Trading costs: {cfg.cost_bps:.0f} bps per unit of turnover.",
    ]
    return BacktestResult(daily, stats, ic, ic_summary(ic),
                          quantile_spread(pred, realized), weights,
                          pd.Series(exposure), turnover, pred, cfg, notes)
