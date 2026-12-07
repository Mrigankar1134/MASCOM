"""Live analysis: rank a universe today and produce single-stock reports.

The ranking blends three layers:
  1. price model (ML forecast + book score), validated out of sample by the
     backtest;
  2. fundamental composites (quality, value, growth), which are priors from
     the guide and the literature and are NOT backtested (no point-in-time data);
  3. hard exclusions from the book: dividend traps and concept stocks.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd

from .config import Config
from .features import FEATURE_INFO, FEATURES, build_panel, compute_features
from .fundamentals import fundamental_table
from .model import book_score, fit_latest
from .portfolio import select_and_weight

# Weights for the final live score. The price model gets most weight because
# it is the only layer with an out-of-sample track record here.
FINAL_WEIGHTS = {"price": 0.55, "quality": 0.20, "value": 0.15, "growth": 0.10}


def latest_predictions(close: pd.DataFrame, benchmark: pd.Series, cfg: Config,
                       volume: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    """Model forecasts for every ticker at the latest date."""
    benchmark = benchmark.reindex(close.index).ffill()
    feats = compute_features(close, volume, benchmark)
    dates = close.index[::cfg.sample_every].union(pd.DatetimeIndex([close.index[-1]]))
    panel = build_panel(close, feats, dates, cfg.horizon)
    last = close.index[-1]
    rows = panel.xs(last, level="date")
    out = pd.DataFrame(index=rows.index)
    out["book_score"] = book_score(rows)
    model = fit_latest(panel, close.index, cfg)
    if model is not None:
        out = out.join(model.predict(rows[FEATURES]))
        out["price_score"] = (cfg.ml_weight * out["ml_score"].rank(pct=True)
                              + (1 - cfg.ml_weight) * out["book_score"].rank(pct=True))
    else:
        out["price_score"] = out["book_score"].rank(pct=True)
    raw = {f: feats[f].loc[last] for f in FEATURES}
    for f in ("mom_12_1", "ret_1m", "vol_252", "max_dd_252", "dist_52w_high", "trend_200", "beta_252"):
        out[f"raw_{f}"] = raw[f].reindex(out.index)
    return out, {"date": last, "features": feats, "panel": panel}


def rank_universe(close: pd.DataFrame, benchmark: pd.Series, cfg: Config,
                  sectors: dict[str, str], volume: pd.DataFrame | None = None,
                  with_fundamentals: bool = True,
                  final_weights: dict[str, float] | None = None) -> pd.DataFrame:
    fw = final_weights or FINAL_WEIGHTS
    pred, ctx = latest_predictions(close, benchmark, cfg, volume)
    table = pred.copy()
    table["sector"] = [sectors.get(t, "Other") for t in table.index]
    final = fw["price"] * table["price_score"]
    weight_used = fw["price"]
    if with_fundamentals:
        last_prices = close.iloc[-1]
        fund = fundamental_table(list(table.index), last_prices, sectors,
                                 drawdowns=table["raw_max_dd_252"])
        if not fund.empty:
            table = table.join(fund, how="left")
            for k in ("quality", "value", "growth"):
                col = table[f"{k}_score"].astype(float)
                final = final + fw[k] * col.fillna(0.5)
                weight_used += fw[k]
    table["final_score"] = final / weight_used
    flags = []
    for tk in table.index:
        f = []
        if table.get("dividend_trap", pd.Series(dtype=float)).get(tk, 0) == 1:
            f.append("dividend-trap")
        if table.get("concept_stock", pd.Series(dtype=float)).get(tk, 0) == 1:
            f.append("concept-stock")
        flags.append(",".join(f))
    table["flags"] = flags
    excluded = set(table.index[table["flags"] != ""])
    w = select_and_weight(table["final_score"], table["raw_vol_252"], cfg, sectors, excluded)
    table["suggested_weight"] = w.reindex(table.index).fillna(0.0)
    return table.sort_values("final_score", ascending=False)


def _pct(x: float) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.1%}"


def stock_report(ticker: str, table: pd.DataFrame, regime: dict | None = None,
                 horizon: int = 21, ta_lines: list[str] | None = None) -> str:
    """Markdown report for one ticker using a ranked universe table."""
    if ticker not in table.index:
        raise SystemExit(f"{ticker} is not in the ranked universe.")
    r = table.loc[ticker]
    n = len(table)
    rank = int(table["final_score"].rank(ascending=False)[ticker])
    lines = [f"# {ticker}: model report", ""]
    lines.append(f"Rank **{rank} of {n}** in the universe on the blended score "
                 f"({r['final_score']:.2f}; 0 = worst, 1 = best).")
    if regime:
        lines.append(f"Market regime: **{regime.get('label')}** "
                     f"(risk multiplier {regime.get('risk_multiplier')}).")
    lines += ["", "## Next-month forecast (about "
              f"{horizon} trading days)", ""]
    if "p_up" in r and not pd.isna(r.get("p_up")):
        lines.append(f"* Probability of beating the universe average: **{r['p_up']:.0%}**")
        lines.append(f"* Expected excess return, median: {_pct(r['q50'])}; "
                     f"80% band: {_pct(r['q10'])} to {_pct(r['q90'])}")
        lines.append("* Read the band, not the midpoint: monthly stock forecasts are "
                     "noisy, and a 55% probability is a real but small edge.")
    else:
        lines.append("* Not enough history to train the ML model; book score only.")

    lines += ["", "## The guide's checklist", ""]
    checks = []
    def chk(ok, text):
        if ok is None:
            checks.append(f"* ? {text} (no data)")
        elif ok == "mixed":
            checks.append(f"* MIXED: {text}")
        else:
            checks.append(f"* {'PASS' if ok else 'FAIL'}: {text}")
    def get(k):
        v = r.get(k, np.nan)
        return None if pd.isna(v) else float(v)
    vs = get("value_score"); chk(None if vs is None else vs >= 0.4,
        f"Valuation not stretched vs peers (value score {vs:.2f})" if vs is not None else "Valuation not stretched vs peers")
    eg = get("eps_growth"); chk(None if eg is None else eg > 0,
        f"Earnings growing (EPS growth {_pct(eg)})" if eg is not None else "Earnings growing")
    fy = get("fcf_yield")
    if r.get("sector") == "Financials" and fy is None:
        checks.append("* n/a: Generates free cash flow (not meaningful for banks, "
                      "insurers and lenders; judged on ROE and the F-score instead)")
    else:
        chk(None if fy is None else fy > 0,
            f"Generates free cash flow (FCF yield {_pct(fy)})" if fy is not None else "Generates free cash flow")
    # Piotroski (2000): 8-9 of 9 is strong, 0-1 weak; we scale to the signals
    # available (banks have fewer) and call the middle band mixed.
    fs = get("fscore_pct")
    chk(None if fs is None else (True if fs >= 0.7 else False if fs <= 0.3 else "mixed"),
        f"Financial strength (Piotroski {int(get('fscore') or 0)}/{int(get('fscore_n') or 0)})" if fs is not None else "Financial strength (Piotroski)")
    chk("dividend-trap" not in r["flags"],
        f"Not a dividend trap (yield {_pct(get('dividend_yield'))}, cut risk {get('dividend_cut_risk') or 0:.0%})")
    chk("concept-stock" not in r["flags"], "Not a concept stock (has earnings or cash flow)")
    tr = get("raw_trend_200"); chk(None if tr is None else tr > 0,
        f"Trend intact (price {_pct(tr)} vs 200-day average)" if tr is not None else "Trend intact")
    dd = get("raw_max_dd_252"); chk(None if dd is None else dd > -0.35,
        f"Drawdown tolerable (worst 1y drawdown {_pct(dd)})" if dd is not None else "Drawdown tolerable")
    lines += checks

    if ta_lines:
        lines += ["", "## Technical checklist (NSE NCFM Technical Analysis Module)", "",
                  "Descriptive, from the book's rules. Which of these carry any predictive "
                  "weight on Indian stocks is tested in docs/TA_RESULTS.md.", ""]
        lines += ta_lines
    lines += ["", "## Factor profile (percentile within universe)", ""]
    for col, label in [("price_score", "Price model"), ("quality_score", "Quality"),
                       ("value_score", "Value"), ("growth_score", "Growth")]:
        if col in r and not pd.isna(r[col]):
            lines.append(f"* {label}: {float(r[col]):.2f}")
    lines += ["", "## Key numbers", ""]
    for k, label in [("raw_mom_12_1", "12-1 month momentum"), ("raw_ret_1m", "Last month return"),
                     ("raw_vol_252", "1y volatility"), ("raw_beta_252", "Beta"),
                     ("pe", "P/E"), ("roe", "ROE"), ("dividend_yield", "Dividend yield"),
                     ("payout_ratio", "Payout ratio"), ("revenue_growth", "Revenue growth")]:
        v = r.get(k, np.nan)
        if not pd.isna(v):
            lines.append(f"* {label}: {v:.2f}" if k in ("raw_beta_252", "pe") else f"* {label}: {_pct(float(v))}")
    w = r.get("suggested_weight", 0.0)
    lines += ["", f"Suggested weight in a {int((table['suggested_weight'] > 0).sum())}-stock "
              f"model portfolio: **{w:.1%}** (before regime scaling).", "",
              "_Model output, not financial advice. \"Take any outlook with a gigantic "
              "grain of salt\" (CommSec, p6)._"]
    return "\n".join(lines)
