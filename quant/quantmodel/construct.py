"""Turnover-aware portfolio construction, with trading costs and Indian capital-gains tax.

    python -m quantmodel construct-backtest --variant v3

Compares ways of turning the same 3-month scores into a portfolio. All of them
choose among the 100 most traded stocks on each date and rebalance every 20
trading days:

    S1L   top 15 by score, inverse-ATR weights, caps 25% per stock and 35% per sector
          (the current `plan` rule)
    H     S1L with a no-trade buffer (hysteresis): a held stock is kept while it
          stays in the top 30, and only the free slots are refilled from the top
    OPT   convex optimisation (cvxpy), following Boyd et al., "Multi-Period Trading
          via Convex Optimization":
              maximise  alpha'w - gamma (w-b)' S (w-b) - lambda |w - w_prev|_1
          alpha = IC x volatility x score z-value (Grinold's rule), S = Ledoit-Wolf
          shrunk covariance of the last 252 days, b = equal weight across the
          eligible stocks, lambda = the one-way trading cost; long only, fully
          invested, at most 10% per stock and 35% per sector.

Accounting: costs are charged on every trade. Tax is simulated by financial year
(April-March) on realised gains, using average cost per stock:
* short-term (held under a year): 15%, and 20% from 23 Jul 2024;
* long-term: none before April 2018, then 10%, and 12.5% from 23 Jul 2024.
Losses offset gains and carry forward. The annual LTCG exemption is ignored
because it depends on the account size. The holding period runs from when a
position was opened, so top-ups are treated as old lots: a small approximation.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .forecast_cli import load_daily
from .metrics import perf_stats
from .plan import LIQ_TOP, MAX_NAME, MAX_SECTOR, N_NAMES, capped_weights, liquidity_rank
from .upgrades import OUT as UP_OUT, _spec

HOLD_RANK = 30
COST = 0.002          # one-way: brokerage, STT, exchange, stamp duty and slippage for liquid stocks
IC = 0.05             # assumed information coefficient, for scaling scores into expected returns
OPT_MAX_NAME = 0.10
CUT = pd.Timestamp("2024-07-23")


def _log(m: str) -> None:
    print(f"[construct] {m}", file=sys.stderr, flush=True)


def tax_rates(fy_end: pd.Timestamp) -> tuple[float, float]:
    """(short-term, long-term) rates for gains realised in the financial year ending fy_end.
    Gains realised before 23 Jul 2024 in FY2024-25 are taxed at the old rates; here the
    year's rate is the rate on most of it (the new rates apply to 8 of its 12 months)."""
    if fy_end >= pd.Timestamp("2025-03-31"):
        return 0.20, 0.125
    lt = 0.10 if fy_end >= pd.Timestamp("2019-03-31") else 0.0
    return 0.15, lt


def _fy_end(d: pd.Timestamp) -> pd.Timestamp:
    y = d.year + (1 if d.month >= 4 else 0)
    return pd.Timestamp(f"{y}-03-31")


class Account:
    """Holdings in rupees (per 1 rupee at the start); the rest sits in the index fund."""

    def __init__(self, cost: float = COST, tax: bool = True):
        self.h: dict[str, float] = {}
        self.basis: dict[str, float] = {}
        self.since: dict[str, pd.Timestamp] = {}
        self.index = 1.0
        self.cost, self.tax = cost, tax
        self.st = self.lt = 0.0            # realised this financial year
        self.carry = 0.0                   # losses carried forward (positive number)
        self.paid = self.traded = 0.0

    def value(self) -> float:
        return sum(self.h.values()) + self.index

    def grow(self, r: pd.Series, rb: float) -> None:
        for t in list(self.h):
            x = r.get(t, 0.0)
            self.h[t] *= 1 + (0.0 if not np.isfinite(x) else x)
        self.index *= 1 + rb

    def rebalance(self, w: pd.Series, d: pd.Timestamp) -> None:
        V = self.value()
        names = set(self.h) | set(w.index)
        for t in names:
            cur = self.h.get(t, 0.0)
            tgt = float(w.get(t, 0.0)) * V
            trade = tgt - cur
            if abs(trade) < 1e-9 * V:
                continue
            self.traded += abs(trade) / V
            fee = abs(trade) * self.cost
            if trade < 0:                                   # sell
                f = -trade / cur
                gain = f * (cur - self.basis[t])
                held_long = (d - self.since[t]).days >= 365
                if held_long:
                    self.lt += gain
                else:
                    self.st += gain
                self.basis[t] *= 1 - f
                self.h[t] = cur + trade
                if self.h[t] <= 1e-12 * V:
                    for dct in (self.h, self.basis, self.since):
                        dct.pop(t, None)
            else:                                           # buy
                if t not in self.h:
                    self.since[t] = d
                    self.basis[t] = 0.0
                    self.h[t] = 0.0
                self.h[t] += trade
                self.basis[t] += trade
            self.index -= trade + fee

    def year_end(self, fy_end: pd.Timestamp) -> None:
        if not self.tax:
            self.st = self.lt = 0.0
            return
        st_rate, lt_rate = tax_rates(fy_end)
        st, lt = self.st, self.lt
        if st < 0:                       # short-term losses can offset long-term gains
            lt += st
            st = 0.0
        if lt < 0:
            self.carry += -lt
            lt = 0.0
        use = min(self.carry, st)
        st -= use
        self.carry -= use
        use = min(self.carry, lt)
        lt -= use
        self.carry -= use
        due = st * st_rate + lt * lt_rate
        self.index -= due                # paid from the index fund (can go briefly negative)
        self.paid += due
        self.st = self.lt = 0.0


def _context(data, sectors):
    c = data.close
    hi, lo = data.high, data.low
    tr = pd.concat([hi - lo, (hi - c.shift()).abs(), (lo - c.shift()).abs()]).groupby(level=0).max()
    return {"atr": tr.reindex(c.index).rolling(20, min_periods=15).mean() / c,
            "liq": liquidity_rank(data), "rets": c.pct_change(), "sectors": sectors}


def _eligible(scores: pd.Series, d, ctx) -> pd.Series:
    s = scores.dropna()
    return s[ctx["liq"].loc[d].reindex(s.index) <= LIQ_TOP].sort_values(ascending=False)


def _inv_atr(names, d, ctx) -> pd.Series:
    atr = ctx["atr"].loc[d].reindex(names)
    return capped_weights(1 / atr.replace(0, np.nan).fillna(atr.median()), ctx["sectors"], MAX_NAME, MAX_SECTOR)


def target_s1l(scores, d, ctx, held) -> pd.Series:
    return _inv_atr(_eligible(scores, d, ctx).index[:N_NAMES], d, ctx)


def target_h(scores, d, ctx, held, hold_rank: int = HOLD_RANK) -> pd.Series:
    s = _eligible(scores, d, ctx)
    rank = pd.Series(np.arange(1, len(s) + 1), index=s.index)
    keep = [t for t in held if rank.get(t, 10**9) <= hold_rank]
    keep = sorted(keep, key=lambda t: rank[t])[:N_NAMES]
    fill = [t for t in s.index if t not in keep][:N_NAMES - len(keep)]
    return _inv_atr(keep + fill, d, ctx)


def target_opt(scores, d, ctx, held, gamma: float = 10.0, lam_mult: float = 1.0, ic: float = IC) -> pd.Series:
    import cvxpy as cp
    from scipy.stats import norm
    from sklearn.covariance import LedoitWolf
    s = _eligible(scores, d, ctx)
    names = list(s.index)
    hist = ctx["rets"].loc[:d, names].tail(252)
    ok = hist.notna().mean() > 0.8
    names = [t for t in names if ok[t]]
    hist = hist[names].fillna(0.0)
    n = len(names)
    if n < N_NAMES:
        return target_s1l(scores, d, ctx, held)
    S = LedoitWolf().fit(hist.to_numpy()).covariance_ * 20
    S = (S + S.T) / 2
    z = norm.ppf(s[names].rank(pct=True).clip(0.5 / n, 1 - 0.5 / n)).astype(float)
    vol = np.sqrt(np.diag(S))
    alpha = ic * vol * z
    w_prev = np.array([held.get(t, 0.0) for t in names])
    b = np.full(n, 1.0 / n)
    sec = pd.Series([ctx["sectors"].get(t, "Other") for t in names])
    w = cp.Variable(n)
    a = w - b
    obj = alpha @ w - gamma * cp.quad_form(a, cp.psd_wrap(S)) - lam_mult * COST * cp.norm1(w - w_prev)
    cons = [cp.sum(w) == 1, w >= 0, w <= OPT_MAX_NAME]
    for g in sec.unique():
        idx = np.flatnonzero((sec == g).to_numpy())
        cons.append(cp.sum(w[idx]) <= MAX_SECTOR)
    cp.Problem(cp.Maximize(obj), cons).solve(solver=cp.CLARABEL)
    if w.value is None:
        return target_s1l(scores, d, ctx, held)
    x = pd.Series(np.clip(w.value, 0, None), index=names)
    x[x < 1e-4] = 0.0
    return x[x > 0] / x.sum()


def run(oos: pd.DataFrame, data, bench: pd.Series, sectors: dict, target_fn, tax: bool = True,
        every: int = 20, **kw) -> dict:
    ctx = _context(data, sectors)
    c = data.close
    rets = ctx["rets"]
    brets = bench.pct_change().reindex(c.index).fillna(0)
    dates = sorted(set(oos.index.get_level_values(0)))
    rebal = set(d for i, d in enumerate(dates) if i % max(1, every // 5) == 0)
    first = min(rebal)
    acct = Account(tax=tax)
    vals, n_names, prev_fy = [], [], _fy_end(first)
    days = c.index[c.index >= first]
    for d in days:
        if d > first:
            acct.grow(rets.loc[d], float(brets.loc[d]))
        fy = _fy_end(d)
        if fy != prev_fy:
            acct.year_end(prev_fy)
            prev_fy = fy
        if d in rebal:
            V = acct.value()
            held = {t: v / V for t, v in acct.h.items()}
            w = target_fn(oos.xs(d, level=0)["p_beat_raw"], d, ctx, held, **kw)
            acct.rebalance(w, d)
            n_names.append(len(w))
        vals.append(acct.value())
    v = pd.Series(vals, index=days)
    years = (days[-1] - days[0]).days / 365.25
    return {"returns": v.pct_change().fillna(0), "turnover": acct.traded / 2 / years, "tax_paid": acct.paid,
            "names": float(np.mean(n_names)), "final": float(v.iloc[-1])}


LAYERS = {
    "S1L": (target_s1l, {}),
    "H": (target_h, {}),
    "OPT": (target_opt, {}),
}
SENSITIVITY = {        # each setting tried is logged as a trial for the overfitting audit
    "H, hold while in top 20": (target_h, {"hold_rank": 20}),
    "H, hold while in top 45": (target_h, {"hold_rank": 45}),
    "OPT, gamma 3": (target_opt, {"gamma": 3.0}),
    "OPT, gamma 30": (target_opt, {"gamma": 30.0}),
    "OPT, no turnover penalty": (target_opt, {"lam_mult": 0.0}),
    "OPT, 3x turnover penalty": (target_opt, {"lam_mult": 3.0}),
}


def backtest(variant: str = "v3", key: str = "3m", sensitivity: bool = True) -> tuple[str, dict]:
    oos = pd.read_pickle(UP_OUT / f"oos_{key}_{variant}.pkl")
    sp = _spec(variant, key)
    data, bc, _, uni = load_daily(sp["universe"])
    sectors = dict(uni.sectors)
    layers = dict(LAYERS, **(SENSITIVITY if sensitivity else {}))
    res = {}
    for name, (fn, kw) in layers.items():
        post = run(oos, data, bc, sectors, fn, tax=True, **kw)
        pre = run(oos, data, bc, sectors, fn, tax=False, **kw)
        res[name] = {"pre": pre, "post": post}
        _log(f"{name}: final {pre['final']:.2f} pre-tax, {post['final']:.2f} after tax, "
             f"turnover {pre['turnover']:.1f}x a year")
    idx = res["S1L"]["pre"]["returns"].index
    liq_then = liquidity_rank(data).shift(1).reindex(idx) <= LIQ_TOP
    ew = data.close.pct_change().reindex(idx).where(liq_then).mean(axis=1).fillna(0)
    nifty = bc.pct_change().reindex(idx).fillna(0)
    ew_st, nb_st = perf_stats(ew), perf_stats(nifty)
    L = [f"# Portfolio construction with costs and tax ({variant}, {key} scores, {idx[0].date()} to {idx[-1].date()})",
         "", f"Cost {COST:.2%} per rupee traded (one way). Tax simulated by financial year on realised gains "
         "(see `construct.py`). Universe: the 100 most traded stocks on each date. Turnover is one-way, "
         "as a multiple of the portfolio per year.", "",
         "| Construction | CAGR before tax | CAGR after tax | Tax drag | vs equal-weight top 100 (before tax) | "
         "Volatility | Sharpe (before tax) | Max drawdown | Turnover a year | Stocks held |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for name, r in res.items():
        a, b = perf_stats(r["pre"]["returns"]), perf_stats(r["post"]["returns"])
        L.append(f"| {name} | {a['CAGR']:+.1%} | {b['CAGR']:+.1%} | {a['CAGR'] - b['CAGR']:.1%} | "
                 f"{a['CAGR'] - ew_st['CAGR']:+.1%} | {a['Volatility']:.1%} | {a['Sharpe']:.2f} | "
                 f"{a['MaxDrawdown']:.1%} | {r['pre']['turnover']:.1f}x | {r['pre']['names']:.0f} |")
    L.append(f"| Equal-weight top 100 then (no costs, no tax) | {ew_st['CAGR']:+.1%} | | | | {ew_st['Volatility']:.1%} | "
             f"{ew_st['Sharpe']:.2f} | {ew_st['MaxDrawdown']:.1%} | | 100 |")
    L.append(f"| NIFTYBEES (held, no tax until sold) | {nb_st['CAGR']:+.1%} | | | | {nb_st['Volatility']:.1%} | "
             f"{nb_st['Sharpe']:.2f} | {nb_st['MaxDrawdown']:.1%} | | |")
    text = "\n".join(L)
    (UP_OUT / f"construct_{variant}_{key}.md").write_text(text)
    pd.to_pickle({k: {"pre": v["pre"]["returns"], "post": v["post"]["returns"]} for k, v in res.items()},
                 UP_OUT / f"construct_{variant}_{key}_returns.pkl")
    return text, res


def cmd_backtest(args) -> None:
    print(backtest(args.variant, args.horizon, not args.no_sensitivity)[0])


def add_commands(sub) -> None:
    b = sub.add_parser("construct-backtest", help="turnover-aware construction (buffer, optimiser) with costs and tax")
    b.add_argument("--variant", default="v3")
    b.add_argument("--horizon", default="3m")
    b.add_argument("--no-sensitivity", action="store_true")
    b.set_defaults(func=cmd_backtest)
