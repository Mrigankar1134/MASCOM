"""Decision layer: what to buy, when, and how much (docs/UPGRADES.md).

    python -m quantmodel plan-backtest --variant v3      # each layer of the decision rules, backtested
    python -m quantmodel plan                            # today's 3-month basket (default: the optimiser, construct.py)

Built on the 3-month scores of an upgrade variant (`upgrades.py`). Layers, each
added to the one before:

    S0  top 15 by score, equal weight
    S1  inverse-volatility weights (1 / ATR20), at most 25% per stock and 35% per sector
    S2  entry timing: from the top 30 by score, the 15 with the weakest last week (buy pullbacks)
    S3  breadth: when NIFTY is within 5% of its 1-year high but fewer than 40% of the universe
        is above its 50-day average (a narrow rally), only half the money goes into the
        basket and the rest stays in NIFTYBEES
    S4  S1 + the S3 breadth rule (no entry timing)
    S1L S1, choosing only among the 100 most traded stocks on that date: this removes most
        of the survivorship in today's 183-stock list (small stocks that later grew into it)

Rebalanced about monthly (every 20 trading days), costs charged on turnover.
Survivorship: the universe is today's stocks, which flatters every strategy
against NIFTY. Compare the layers with each other and with the equal-weight
universe, not only with NIFTY.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import forecast as F
from .forecast_cli import load_daily
from .metrics import perf_stats
from .upgrades import OUT as UP_OUT, _panel, _spec

N_NAMES, MAX_NAME, MAX_SECTOR, LIQ_TOP = 15, 0.25, 0.35, 100


def _log(m: str) -> None:
    print(f"[plan] {m}", file=sys.stderr, flush=True)


def capped_weights(raw: pd.Series, sectors: dict, max_name: float = MAX_NAME, max_sector: float = MAX_SECTOR,
                   iters: int = 50) -> pd.Series:
    """Normalise to 1, then cap single names and sectors, re-spreading the excess."""
    w = raw.clip(lower=0) / raw.clip(lower=0).sum()
    sec = pd.Series({t: sectors.get(t, "Other") for t in w.index})
    for _ in range(iters):
        w = w.clip(upper=max_name)
        st = w.groupby(sec).transform("sum")
        over = st > max_sector + 1e-12
        if over.any():
            w[over] = w[over] * max_sector / st[over]
        total = w.sum()
        if abs(total - 1) < 1e-9:
            break
        free = (w < max_name - 1e-12) & ~(w.groupby(sec).transform("sum") >= max_sector - 1e-12)
        if not free.any():
            break                     # caps bind everywhere: the rest stays in cash/index
        w[free] += (1 - total) * w[free] / w[free].sum()
    return w


def breadth(close: pd.DataFrame) -> pd.Series:
    """Share of stocks above their 50-day average."""
    sma = close.rolling(50, min_periods=40).mean()
    return (close > sma).sum(axis=1) / close.notna().sum(axis=1)


def liquidity_rank(data) -> pd.DataFrame:
    """Rank by 63-day average traded value on each date (1 = most traded), known at the close."""
    return (data.close * data.volume).rolling(63, min_periods=40).mean().rank(axis=1, ascending=False)


def basket(scores: pd.Series, d: pd.Timestamp, layer: str, ctx: dict) -> tuple[pd.Series, float]:
    """(weights within the active sleeve, share of money in the sleeve) on date d."""
    s = scores.dropna().sort_values(ascending=False)
    if layer.endswith("L"):
        s = s[ctx["liq"].loc[d].reindex(s.index) <= LIQ_TOP]
        layer = layer[:-1]
    if layer in ("S2", "S3"):
        pool = s.head(2 * N_NAMES)
        r5 = ctx["ret_5d"].loc[d].reindex(pool.index)
        names = r5.sort_values().index[:N_NAMES]
    else:
        names = s.index[:N_NAMES]
    if layer == "S0":
        w = pd.Series(1.0 / len(names), index=names)
    else:
        atr = ctx["atr"].loc[d].reindex(names)
        w = capped_weights(1 / atr.replace(0, np.nan).fillna(atr.median()), ctx["sectors"])
    sleeve = 1.0
    if layer in ("S3", "S4"):
        near_high = ctx["bench"].loc[d] >= 0.95 * ctx["bench_high"].loc[d]
        if near_high and ctx["breadth"].loc[d] < 0.40:
            sleeve = 0.5
    return w, sleeve


def simulate(oos: pd.DataFrame, data, bench: pd.Series, sectors: dict, layer: str, cost: float = 0.002,
             every: int = 20) -> pd.Series:
    """Daily returns of a layer: rebalanced every `every` trading days on the
    out-of-sample scores of that date; the part outside the sleeve is in the index."""
    c = data.close
    rets = c.pct_change()
    brets = bench.pct_change().reindex(c.index).fillna(0)
    hi, lo = data.high, data.low
    tr = pd.concat([hi - lo, (hi - c.shift()).abs(), (lo - c.shift()).abs()]).groupby(level=0).max()
    ctx = {"atr": (tr.reindex(c.index).rolling(20, min_periods=15).mean() / c), "ret_5d": c / c.shift(5) - 1,
           "sectors": sectors, "bench": bench, "bench_high": bench.rolling(252, min_periods=200).max(),
           "breadth": breadth(c), "liq": liquidity_rank(data)}
    dates = sorted(set(oos.index.get_level_values(0)))
    rebal = [d for i, d in enumerate(dates) if i % max(1, every // 5) == 0]
    out = pd.Series(0.0, index=c.index)
    w_prev = pd.Series(dtype=float)
    for k, d in enumerate(rebal):
        end = rebal[k + 1] if k + 1 < len(rebal) else c.index[-1]
        scores = oos.xs(d, level=0)["p_beat_raw"]
        w, sleeve = basket(scores, d, layer, ctx)
        w = w * sleeve
        allk = w.index.union(w_prev.index)
        turn = (w.reindex(allk, fill_value=0) - w_prev.reindex(allk, fill_value=0)).abs().sum()
        period = c.index[(c.index > d) & (c.index <= end)]
        if len(period) == 0:
            continue
        r = rets.loc[period, w.index].fillna(0)
        growth = (1 + r).cumprod()
        idx_growth = (1 + brets.loc[period]).cumprod()
        value = growth.mul(w, axis=1).sum(axis=1) + (1 - w.sum()) * idx_growth
        prev = pd.concat([pd.Series([1.0]), value.iloc[:-1]]).to_numpy()
        daily = value.to_numpy() / prev - 1
        daily[0] -= turn * cost
        out.loc[period] = daily
        w_prev = growth.iloc[-1] * w / value.iloc[-1]
    first = rebal[0]
    return out[out.index > first]


def backtest(variant: str = "v3", key: str = "3m") -> str:
    oos = pd.read_pickle(UP_OUT / f"oos_{key}_{variant}.pkl")
    sp = _spec(variant, key)
    data, bc, _, uni = load_daily(sp["universe"])
    sectors = dict(uni.sectors)
    res = {}
    for layer in ("S0", "S1", "S2", "S3", "S4", "S1L"):
        res[layer] = simulate(oos, data, bc, sectors, layer)
        _log(f"{layer} done")
    idx = res["S0"].index
    res["NIFTYBEES"] = bc.pct_change().reindex(idx).fillna(0)
    ew = data.close.pct_change().reindex(idx).mean(axis=1).fillna(0)
    res["Equal-weight universe"] = ew
    liq_then = liquidity_rank(data).shift(1).reindex(idx) <= LIQ_TOP
    res["Equal-weight top 100 then"] = data.close.pct_change().reindex(idx).where(liq_then).mean(axis=1).fillna(0)
    rows = []
    for k, r in res.items():
        st = perf_stats(r)
        ex = (r - res["NIFTYBEES"])
        m = ex.groupby(ex.index.to_period("M")).sum()
        rows.append({"strategy": k, "CAGR": st.get("CAGR"), "Volatility": st.get("Volatility"),
                     "Sharpe": st.get("Sharpe"), "MaxDrawdown": st.get("MaxDrawdown"),
                     "months beating NIFTY": float((m > 0).mean())})
    t = pd.DataFrame(rows).set_index("strategy")
    yearly = lambda r: (1 + r).groupby(r.index.year).prod() - 1  # noqa: E731
    yr = pd.DataFrame({k: yearly(res[k]) for k in ("S0", "S1", "S4")})
    yr = yr.sub(yearly(res["Equal-weight universe"]), axis=0)
    yr["S1L"] = yearly(res["S1L"]) - yearly(res["Equal-weight top 100 then"])
    L = [f"# Decision layer backtest ({variant}, {key} scores, {idx.min().date()} to {idx.max().date()})", "",
         "Rebalanced every 20 trading days on that date's out-of-sample scores; 0.20% cost per unit of one-way "
         "turnover. The universe is today's stocks (survivorship), which flatters all rows against NIFTYBEES: "
         "compare the layers with each other and with the equal-weight universe.", "",
         "| Strategy | CAGR | Volatility | Sharpe | Max drawdown | Months beating NIFTY |", "|---|---|---|---|---|---|"]
    for k, r in t.iterrows():
        L.append(f"| {k} | {r['CAGR']:+.1%} | {r['Volatility']:.1%} | {r['Sharpe']:.2f} | {r['MaxDrawdown']:.1%} | "
                 f"{r['months beating NIFTY']:.0%} |")
    L += ["", "Return over the equal-weight universe, by year (the fairer yardstick under survivorship):", "",
          "| Year | S0 | S1 | S4 | S1L (vs equal-weight top 100 then) |", "|---|---|---|---|---|"]
    for y, r in yr.iterrows():
        L.append(f"| {y} | {r['S0']:+.1%} | {r['S1']:+.1%} | {r['S4']:+.1%} | {r['S1L']:+.1%} |")
    L += ["", "S0 top 15 equal weight; S1 + inverse-ATR weights with 25% name / 35% sector caps; S2 + buy the "
              "weakest-last-week half of the top 30; S3 + half exposure in narrow rallies (NIFTY within 5% of its "
              "high, under 40% of stocks above their 50-day average); S4 = S1 + the S3 breadth rule (no pullback timing); "
              "S1L = S1 among the 100 most traded stocks on each date (less survivorship)."]
    text = "\n".join(L)
    (UP_OUT / f"plan_backtest_{variant}_{key}.md").write_text(text)
    return text


def live_plan(variant: str = "v3", key: str = "3m", layer: str = "OPT") -> str:
    """Today's basket from a model fitted on all history with the variant's settings."""
    sp = _spec(variant, key)
    panel, steps, names, data, uni = _panel(sp["universe"], key, sp["nse"], alphas=sp.get("alphas", False))
    feats = list(names)
    if sp["neutral"]:
        panel, feats = F.neutralize(panel, feats)
    if sp["prune"]:
        from .audit import GROUPS
        feats = [f for f in feats if f not in GROUPS[sp["prune"]]]
    from .upgrades import MODELS
    factory = MODELS[sp["model"]]
    hz = F.HORIZONS[key]
    model = F.fit_latest(panel, steps, hz, feats, model_factory=factory)
    last = steps[-1]
    rows = panel.xs(last, level=0, drop_level=False)
    scores = model.predict(rows[feats])["p_beat_raw"].droplevel(0)
    bench = load_daily(sp["universe"])[1]
    c = data.close
    hi, lo = data.high, data.low
    tr = pd.concat([hi - lo, (hi - c.shift()).abs(), (lo - c.shift()).abs()]).groupby(level=0).max()
    ctx = {"atr": tr.reindex(c.index).rolling(20, min_periods=15).mean() / c, "ret_5d": c / c.shift(5) - 1,
           "sectors": dict(uni.sectors), "bench": bench, "bench_high": bench.rolling(252, min_periods=200).max(),
           "breadth": breadth(c), "liq": liquidity_rank(data)}
    if layer in ("OPT", "H"):
        import json
        from . import construct as C
        prev_path = UP_OUT / f"plan_weights_{layer}.json"
        held = json.loads(prev_path.read_text()) if prev_path.exists() else {}
        cctx = C._context(data, dict(uni.sectors))
        fn = C.target_opt if layer == "OPT" else C.target_h
        w, sleeve = fn(scores, last, cctx, held), 1.0
        w = w[w >= 0.005]                     # positions under 0.5% are not worth a trade
        w = w / w.sum()
        UP_OUT.mkdir(parents=True, exist_ok=True)
        prev_path.write_text(json.dumps({k: round(float(v), 6) for k, v in w.items()}))
    else:
        w, sleeve = basket(scores, last, layer, ctx)
    L = [f"# 3-month basket for {last.date()} ({variant}, layer {layer})", "",
         f"Breadth: {ctx['breadth'].loc[last]:.0%} of stocks above their 50-day average; NIFTY at "
         f"{bench.loc[last] / ctx['bench_high'].loc[last]:.1%} of its 1-year high. Money in the basket: "
         f"**{sleeve:.0%}** (the rest in NIFTYBEES).", "",
         "| Stock | Sector | Weight of total | Score rank (of all) | Last week |", "|---|---|---|---|---|"]
    rk = scores.rank(ascending=False)
    for t_, wt in (w * sleeve).sort_values(ascending=False).items():
        L.append(f"| {t_} | {uni.sectors.get(t_, 'Other')} | {wt:.1%} | {int(rk[t_])} | "
                 f"{ctx['ret_5d'].loc[last, t_]:+.1%} |")
    if layer in ("OPT", "H"):
        L += ["", f"The previous {layer} weights are read from and saved to `{prev_path.name}`, so the turnover "
              "penalty (OPT) or the hold buffer (H) applies against what the last plan held. Rebalance about "
              "monthly; in between, keep the positions."]
    L += ["", "Research output, not advice. See docs/UPGRADES.md and docs/ROBUSTNESS.md for the evidence."]
    return "\n".join(L)


def cmd_backtest(args) -> None:
    print(backtest(args.variant, args.horizon))


def cmd_plan(args) -> None:
    text = live_plan(args.variant, args.horizon, args.layer)
    UP_OUT.mkdir(parents=True, exist_ok=True)
    (UP_OUT / "plan_latest.md").write_text(text)
    print(text)


def add_commands(sub) -> None:
    b = sub.add_parser("plan-backtest", help="backtest the decision layers on an upgrade variant's scores")
    b.add_argument("--variant", default="v3")
    b.add_argument("--horizon", default="3m")
    b.set_defaults(func=cmd_backtest)
    p = sub.add_parser("plan-basic", help="today's 3-month basket as weights only (the full sheet is `plan`)")
    p.add_argument("--variant", default="v3")
    p.add_argument("--horizon", default="3m")
    p.add_argument("--layer", default="OPT", choices=["S0", "S1", "S2", "S3", "S4", "S1L", "H", "OPT"])
    p.set_defaults(func=cmd_plan)
