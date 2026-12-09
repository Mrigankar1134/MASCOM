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
IC = 0.05             # assumed information coefficient (63-day), for scaling scores into expected returns
# The covariance is per 20-day rebalance; the IC is for a 63-day forecast. A 63-day expected residual return
# IC x vol63 x z, earned evenly, is IC x vol20 x z x sqrt(20/63) over the 20 days (Dec 2026 fix; before it,
# alpha was 1.78x too large for its risk, the same as gamma 5.6 instead of 10).
H_SCALE = float(np.sqrt(20 / 63))
OPT_MAX_NAME = 0.10
CUT = pd.Timestamp("2024-07-23")
DP_CHARGE = 15.93     # rupees per stock sold per day (CDSL fee + broker's share + GST; check your broker)
TER = 0.004           # yearly expense ratio assumed for index funds and ETFs
IMPACT_ETA = 0.01     # market impact: cost (fraction of the trade) = ETA x trade / 63-day average daily traded value,
                      # i.e. 0.10% extra at 10% of a day's value; total rupee impact is quadratic in the trade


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

    def __init__(self, cost: float = COST, tax: bool = True, capital: float | None = None, dp: float = DP_CHARGE):
        self.capital, self.dp, self.px = capital, dp, None
        self.adv = None                  # rupees traded per day, per stock (set when impact is charged)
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
            if self.capital and self.px is not None:            # whole shares only
                p = float(self.px.get(t, np.nan))
                if np.isfinite(p) and p > 0:
                    tgt = np.floor(tgt * self.capital / p) * p / self.capital
            trade = tgt - cur
            if abs(trade) < 1e-9 * V:
                continue
            self.traded += abs(trade) / V
            fee = abs(trade) * self.cost
            if self.capital and self.adv is not None:          # market impact, quadratic in the trade size
                a = float(self.adv.get(t, np.nan))
                if np.isfinite(a) and a > 0:
                    fee += IMPACT_ETA * (abs(trade) * self.capital) ** 2 / a / self.capital
            if trade < 0:                                   # sell
                if self.capital:
                    fee += self.dp / self.capital               # depository charge per stock sold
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

    def liquidate(self, d: pd.Timestamp) -> None:
        """Sell everything (so unrealised gains are taxed too) and settle the year's tax."""
        cap, self.capital = self.capital, None
        self.rebalance(pd.Series(dtype=float), d)
        self.capital = cap
        self.year_end(_fy_end(d))

    def info(self, d: pd.Timestamp) -> dict:
        """Per holding: (unrealised gain as a share of value, days held)."""
        return {t: ((v - self.basis[t]) / v if v > 0 else 0.0, (d - self.since[t]).days) for t, v in self.h.items()}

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
            "liq": liquidity_rank(data), "rets": c.pct_change(), "sectors": sectors, "close": c}


def crash_flag(bench: pd.Series) -> pd.Series:
    """Momentum-crash risk state, known at the close: the index below its 200-day average
    AND its 20-day realised volatility above the 80th percentile of the last 3 years."""
    b = bench.astype(float)
    vol = np.log(b).diff().rolling(20, min_periods=15).std() * np.sqrt(252)
    hi = vol.rolling(756, min_periods=252).quantile(0.8)
    return (b < b.rolling(200, min_periods=180).mean()) & (vol > hi)


def _eligible(scores: pd.Series, d, ctx) -> pd.Series:
    s = scores.dropna()
    s = s[ctx["liq"].loc[d].reindex(s.index) <= LIQ_TOP]
    if ctx.get("price_cap"):                       # a stock must cost at most 5% of the account per share
        px = ctx["close"].loc[d].reindex(s.index)
        s = s[px <= ctx["price_cap"]]
    if ctx.get("exclude"):
        s = s[~s.index.isin(ctx["exclude"])]
    return s.sort_values(ascending=False)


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


def target_buffer(scores, d, ctx, held, n: int = 20, keep_rank: int = 35, sector_cap: float = MAX_SECTOR,
                  crash: str | None = None) -> pd.Series:
    """Rank buffer: hold the top `n` eligible stocks by score, equal weight; a holding is kept while it ranks
    within `keep_rank`; at most `sector_cap` of the account in one sector."""
    s = _eligible(scores, d, ctx)
    rank = pd.Series(np.arange(1, len(s) + 1), index=s.index)
    keep = [t for t in held if t in rank.index and rank[t] <= keep_rank and held[t] > 0]
    names = list(dict.fromkeys(keep + [t for t in s.index if t not in keep]))
    per_sector, out = {}, []
    lim = max(1, int(np.floor(sector_cap * n + 1e-9)))
    for t in names:
        sec = ctx["sectors"].get(t, "Other")
        if per_sector.get(sec, 0) >= lim:
            continue
        out.append(t)
        per_sector[sec] = per_sector.get(sec, 0) + 1
        if len(out) >= n:
            break
    w = pd.Series(1.0 / len(out), index=out) if out else pd.Series(dtype=float)
    if crash == "half" and ctx.get("crash") is not None and bool(ctx["crash"].get(d, False)):
        w = w * 0.5
    return w


def target_ew(scores, d, ctx, held) -> pd.Series:
    """Benchmark: equal weight across the eligible stocks (the 100 most traded)."""
    s = _eligible(scores, d, ctx)
    return pd.Series(1.0 / len(s), index=s.index)


def target_opt(scores, d, ctx, held, gamma: float = 10.0, lam_mult: float = 1.0, ic: float = IC,
               tax_aware: bool = False, crash: str | None = None, max_names: int | None = None,
               _names: list | None = None, caps: dict | None = None, alpha_mult: dict | None = None,
               impact: bool = False, h_scale: float | None = None, anchor: bool = True) -> pd.Series:
    import cvxpy as cp
    from scipy.stats import norm
    from sklearn.covariance import LedoitWolf
    s = _eligible(scores, d, ctx)
    names = list(s.index) if _names is None else [t for t in _names if t in s.index]
    in_crash = bool(crash and ctx.get("crash") is not None and ctx["crash"].get(d, False))
    if in_crash and crash == "gamma":
        gamma = 30.0
    hist = ctx["rets"].loc[:d, names].tail(252)
    ok = hist.notna().mean() > 0.8
    names = [t for t in names if ok[t]]
    hist = hist[names].fillna(0.0)
    n = len(names)
    if n < (N_NAMES if _names is None else 5):
        return target_s1l(scores, d, ctx, held)
    S = LedoitWolf().fit(hist.to_numpy()).covariance_ * 20
    S = (S + S.T) / 2
    z = norm.ppf(s[names].rank(pct=True).clip(0.5 / n, 1 - 0.5 / n)).astype(float)
    vol = np.sqrt(np.diag(S))
    alpha = ic * vol * z * (H_SCALE if h_scale is None else h_scale)
    if alpha_mult:                                   # e.g. halved after a severe negative filing
        alpha = alpha * np.array([alpha_mult.get(t, 1.0) for t in names])
    w_prev = np.array([held.get(t, 0.0) for t in names])
    b = np.full(n, 1.0 / n) if anchor else np.zeros(n)   # anchor=False: total risk, not risk vs equal weight
    sec = pd.Series([ctx["sectors"].get(t, "Other") for t in names])
    w = cp.Variable(n)
    buy, sell = cp.Variable(n, nonneg=True), cp.Variable(n, nonneg=True)
    a = w - b
    sell_cost = np.full(n, COST)
    if tax_aware and ctx.get("acct") is not None:
        # Selling a winner brings its tax forward; selling within ~3 months of the 1-year mark
        # also turns a 12.5% long-term gain into a 20% short-term one.
        info = ctx["acct"].info(d)
        st, lt = tax_rates(_fy_end(d))
        for i, t in enumerate(names):
            g, days = info.get(t, (0.0, 0))
            if g > 0:
                pen = 0.25 * (st if days < 365 else lt) * g          # value of deferring the tax
                if 270 <= days < 365:
                    pen += (st - lt) * g                              # the long-term cliff
                sell_cost[i] += pen
    obj = alpha @ w - gamma * cp.quad_form(a, cp.psd_wrap(S)) - lam_mult * (COST * cp.sum(buy) + sell_cost @ sell)
    if impact and ctx.get("adv") is not None and ctx.get("nav_rupees"):
        adv = ctx["adv"].loc[d].reindex(names).to_numpy(float)
        coef = np.where(np.isfinite(adv) & (adv > 0), IMPACT_ETA * ctx["nav_rupees"] / np.where(adv > 0, adv, 1), 0.0)
        obj = obj - cp.sum(cp.multiply(coef, cp.square(w - w_prev)))
    cap = OPT_MAX_NAME if _names is None else max(OPT_MAX_NAME, 1.5 / max(n, 1))
    capv = np.array([min(cap, (caps or {}).get(t, cap)) for t in names])
    cons = [cp.sum(w) == 1, w >= 0, w <= capv, w - w_prev == buy - sell]
    for g in sec.unique():
        idx = np.flatnonzero((sec == g).to_numpy())
        cons.append(cp.sum(w[idx]) <= MAX_SECTOR)
    cp.Problem(cp.Maximize(obj), cons).solve(solver=cp.CLARABEL)
    if w.value is None:
        return target_s1l(scores, d, ctx, held)
    x = pd.Series(np.clip(w.value, 0, None), index=names)
    x[x < 1e-4] = 0.0
    x = x[x > 0] / x.sum()
    if max_names and _names is None and len(x) > max_names:
        keep = list(x.sort_values(ascending=False).index[:max_names])
        x = target_opt(scores, d, ctx, held, gamma=gamma, lam_mult=lam_mult, ic=ic, tax_aware=tax_aware,
                       crash=None, _names=keep, caps=caps, alpha_mult=alpha_mult, impact=impact, h_scale=h_scale,
                       anchor=anchor)
    if in_crash and crash == "half":
        x = x * 0.5                                       # the other half waits in NIFTYBEES
    return x


def run(oos: pd.DataFrame, data, bench: pd.Series, sectors: dict, target_fn, tax: bool = True,
        every: int = 20, capital: float | None = None, start=None, liquidate: bool = True,
        crash_immediate: bool = False, **kw) -> dict:
    ctx = _context(data, sectors)
    ctx["crash"] = crash_flag(bench).reindex(data.close.index).fillna(False)
    ctx["adv"] = (data.close * data.volume).rolling(63, min_periods=40).mean()
    if start is not None:
        oos = oos[oos.index.get_level_values(0) >= pd.Timestamp(start)]
    c = data.close
    rets = ctx["rets"]
    brets = bench.pct_change().reindex(c.index).fillna(0)
    dates = sorted(set(oos.index.get_level_values(0)))
    rebal = set(d for i, d in enumerate(dates) if i % max(1, every // 5) == 0)
    first = min(rebal)
    acct = Account(tax=tax, capital=capital)
    ctx["acct"] = acct
    vals, n_names, prev_fy = [], [], _fy_end(first)
    days = c.index[c.index >= first]
    for d in days:
        if d > first:
            acct.grow(rets.loc[d], float(brets.loc[d]))
        fy = _fy_end(d)
        if fy != prev_fy:
            acct.year_end(prev_fy)
            prev_fy = fy
        if crash_immediate and d not in rebal and bool(ctx["crash"].get(d, False)):
            V = acct.value()
            inv = sum(acct.h.values()) / V if V > 0 else 0.0
            if inv > 0.55:                    # the crash-risk state trims at once, not at the next rebalance
                acct.rebalance(pd.Series({t: v / V * 0.5 / inv for t, v in acct.h.items()}), d)
        if d in rebal:
            V = acct.value()
            held = {t: v / V for t, v in acct.h.items()}
            if capital:
                acct.px = c.loc[d]
                acct.adv = ctx["adv"].loc[d]
                ctx["price_cap"] = 0.05 * V * capital
                ctx["nav_rupees"] = V * capital
            w = target_fn(oos.xs(d, level=0)["p_beat_raw"], d, ctx, held, **kw)
            acct.rebalance(w, d)
            n_names.append(len(w))
        vals.append(acct.value())
    if tax and liquidate:                     # sell everything at the end: unrealised gains are taxed too
        acct.liquidate(days[-1])
        vals[-1] = acct.value()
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


# --------------------------------------------------------------------------- #
# Benchmarks a real investor could hold instead, after costs and tax
# --------------------------------------------------------------------------- #

def momentum30_replica(data, n: int = 30, cap: float = 0.05, ter: float = TER, cost: float = 0.001,
                       eligible: pd.DataFrame | None = None, tilts: list | None = None,
                       return_weights: bool = False, weighting: str = "tv", skip: int = 0, vol_scale: bool = True,
                       months: tuple = (6, 12), keep_rank: int | None = None):
    """Daily returns of an approximation of the NIFTY 200 Momentum 30 index, built on the same
    universe: at the end of June and December, 6- and 12-month returns divided by 1-year
    volatility, z-scored and averaged; the top 30 held with weights tilted by score x traded
    value (a proxy for free-float market cap), at most 5% each. Fund costs: expense ratio and
    trading on its own turnover. Same survivorship as the strategies, so a fair comparison."""
    c = data.close
    rets = c.pct_change()
    lr = np.log(c).diff()
    vol = lr.rolling(252, min_periods=200).std() * np.sqrt(252)
    r6, r12 = c.shift(skip) / c.shift(126) - 1, c.shift(skip) / c.shift(252) - 1    # skip=21: 6-1 and 12-1 months
    if not vol_scale:
        vol = vol * 0 + 1.0
    tv = (c * data.volume).rolling(63, min_periods=40).mean()
    days = c.index
    ends = [d for d, nxt in zip(days[:-1], days[1:]) if d.month in months and nxt.month != d.month]
    out = pd.Series(np.nan, index=days)
    w_prev = pd.Series(dtype=float)
    all_w = {}
    for k, d in enumerate(ends):
        z = lambda x: (x - x.mean()) / x.std()  # noqa: E731
        a, b = (r6.loc[d] / vol.loc[d]).dropna(), (r12.loc[d] / vol.loc[d]).dropna()
        if eligible is not None:                  # a point-in-time universe: only its members on date d
            ok = eligible.loc[d].reindex(a.index.union(b.index)).fillna(False).astype(bool)
            a, b = a[ok.reindex(a.index).to_numpy()], b[ok.reindex(b.index).to_numpy()]
        sc = z(pd.concat([z(a), z(b)], axis=1).mean(axis=1).dropna())
        for f, wgt in (tilts or []):               # research variants: extra z-scored signals, [(frame, weight)]
            sc = z(sc + wgt * z(f.loc[d].reindex(sc.index)).fillna(0))
        ranked = sc.sort_values(ascending=False)
        if keep_rank and len(w_prev):                # rank buffer: a holding stays while it ranks within keep_rank
            pos = pd.Series(range(1, len(ranked) + 1), index=ranked.index)
            keep = [t for t in w_prev.index if t in pos.index and pos[t] <= keep_rank]
            ranked = pd.concat([ranked.reindex(keep), ranked.drop(keep)])
        top = ranked.head(n)
        norm = top.where(top >= 0, 0).add(1).where(top >= 0, 1 / (1 - top))
        raw = (norm * tv.loc[d].reindex(top.index)).dropna() if weighting == "tv" else \
            (norm if weighting == "score" else pd.Series(1.0, index=top.index))
        w = capped_weights(raw, {t: t for t in raw.index}, cap, 1.0)
        all_w[d] = w
        end = ends[k + 1] if k + 1 < len(ends) else days[-1]
        period = days[(days > d) & (days <= end)]
        if len(period) == 0:
            continue
        allk = w.index.union(w_prev.index)
        turn = (w.reindex(allk, fill_value=0) - w_prev.reindex(allk, fill_value=0)).abs().sum()
        g = (1 + rets.loc[period, w.index].fillna(0)).cumprod()
        val = g.mul(w, axis=1).sum(axis=1)
        daily = val / pd.concat([pd.Series([1.0], index=[d]), val.iloc[:-1]]).to_numpy() - 1
        daily.iloc[0] -= turn * cost
        out.loc[period] = daily.to_numpy() - ter / 252
        w_prev = g.iloc[-1] * w / val.iloc[-1]
    return all_w if return_weights else out.dropna()


def after_tax_hold(r: pd.Series, lt_rate: float = 0.125) -> pd.Series:
    """A fund bought once and sold at the end: its internal rebalancing triggers no tax for the
    investor; long-term gains tax is paid on the whole gain at the sale (exemption ignored)."""
    v = (1 + r.fillna(0)).cumprod()
    gain = max(float(v.iloc[-1]) - 1, 0.0)
    out = r.fillna(0).copy()
    out.iloc[-1] = (v.iloc[-1] - lt_rate * gain) / v.iloc[-2] - 1
    return out


def _cagr(r: pd.Series) -> float:
    v = float((1 + r.fillna(0)).prod())
    yrs = (r.index[-1] - r.index[0]).days / 365.25
    return v ** (1 / yrs) - 1 if yrs > 0 else np.nan


VARIANTS2 = {
    "S1L: top 15, capped (old plan)": (target_s1l, {}),
    "H: top 15, hold while in top 30": (target_h, {}),
    "OPT: optimiser": (target_opt, {}),
    "OPT, tax-aware selling": (target_opt, {"tax_aware": True}),
    "OPT, crash guard: risk aversion 30": (target_opt, {"crash": "gamma"}),
    "OPT, crash guard: half in NIFTYBEES": (target_opt, {"crash": "half"}),
    "Equal-weight top 100 (monthly, same costs and tax)": (target_ew, {}),
}


def fine_tune(variant: str = "v3", key: str = "3m") -> str:
    from .data import download_series
    oos = pd.read_pickle(UP_OUT / f"oos_{key}_{variant}.pkl")
    sp = _spec(variant, key)
    data, bc, _, uni = load_daily(sp["universe"])
    sectors = dict(uni.sectors)
    rows, series = [], {}
    for name, (fn, kw) in VARIANTS2.items():
        pre = run(oos, data, bc, sectors, fn, tax=False, **kw)
        post = run(oos, data, bc, sectors, fn, tax=True, **kw)
        series[name] = (pre, post)
        _log(f"{name}: pre {_cagr(pre['returns']):+.1%}, after tax {_cagr(post['returns']):+.1%}")
    idx = series["OPT: optimiser"][0]["returns"].index
    mom = momentum30_replica(data).reindex(idx).fillna(0)
    nb = bc.pct_change().reindex(idx).fillna(0)
    ew_post = _cagr(series["Equal-weight top 100 (monthly, same costs and tax)"][1]["returns"])
    mom_post = _cagr(after_tax_hold(mom))
    crash = crash_flag(bc).reindex(idx).fillna(False)
    L = [f"# Fine-tuning: after-tax, apples-to-apples ({variant}, {key} scores, {idx[0].date()} to {idx[-1].date()})", "",
         f"Every row pays {COST:.2%} per rupee traded each way (a {2 * COST:.2%} round trip) and is taxed on realised gains by "
         "financial year, then **sold at the end so unrealised gains are taxed too**. Funds bought once pay long-term "
         f"gains tax (12.5%) on the whole gain at the end and nothing on their internal rebalancing; the momentum fund "
         f"also pays a {TER:.2%} yearly expense ratio. The crash guard was active on {crash.mean():.0%} of days.", "",
         "| Strategy | CAGR before tax | CAGR after tax | vs equal-weight top 100 (after tax) | "
         "vs Momentum 30 fund (after tax) | Sharpe (before tax) | Max drawdown | Turnover a year | Stocks |",
         "|---|---|---|---|---|---|---|---|---|"]
    from .metrics import perf_stats
    for name, (pre, post) in series.items():
        a = perf_stats(pre["returns"])
        ca, cb = _cagr(pre["returns"]), _cagr(post["returns"])
        L.append(f"| {name} | {ca:+.1%} | {cb:+.1%} | {cb - ew_post:+.1%} | {cb - mom_post:+.1%} | {a['Sharpe']:.2f} | "
                 f"{a['MaxDrawdown']:.1%} | {pre['turnover']:.1f}x | {pre['names']:.0f} |")
    for name, r in (("NIFTY 200 Momentum 30 fund (replica on the same stocks)", mom), ("NIFTYBEES", nb)):
        a = perf_stats(r)
        cb = _cagr(after_tax_hold(r))
        L.append(f"| {name} | {_cagr(r):+.1%} | {cb:+.1%} | {cb - ew_post:+.1%} | {cb - mom_post:+.1%} | "
                 f"{a['Sharpe']:.2f} | {a['MaxDrawdown']:.1%} | | |")

    # The live ETF window
    etf = download_series("MOMENTUM.NS", start="2022-08-01").pct_change()
    start = pd.Timestamp("2022-09-01")
    L += ["", f"## Since a real Momentum 30 ETF has traded ({start.date()} onward)", "",
          "Aditya Birla Sun Life Nifty 200 Momentum 30 ETF (MOMENTUM.NS), priced net of its own expenses. "
          "Strategies start with an empty account on that date.", "",
          "| Strategy or fund | CAGR before tax | CAGR after tax |", "|---|---|---|"]
    for name in ("OPT: optimiser", "Equal-weight top 100 (monthly, same costs and tax)"):
        fn, kw = VARIANTS2[name]
        pre = run(oos, data, bc, sectors, fn, tax=False, start=start, **kw)["returns"]
        post = run(oos, data, bc, sectors, fn, tax=True, start=start, **kw)["returns"]
        L.append(f"| {name} | {_cagr(pre):+.1%} | {_cagr(post):+.1%} |")
    for name, r in (("Momentum 30 ETF (MOMENTUM.NS, actual)", etf), ("Momentum 30 replica", mom), ("NIFTYBEES", nb)):
        r = r[r.index >= start].dropna()
        L.append(f"| {name} | {_cagr(r):+.1%} | {_cagr(after_tax_hold(r)):+.1%} |")

    # Account size
    L += ["", "## Real account sizes: whole shares, per-sale DP charges, stocks priced under 5% of the account", "",
          f"DP charge ₹{DP_CHARGE} per stock sold per day; brokerage assumed zero for delivery (set to your broker's). "
          "Historical prices are split-adjusted, so old share prices look lower than they were: whole-share "
          "rounding is, if anything, understated.", "",
          "| Account | Construction | CAGR before tax | CAGR after tax | Stocks held | Turnover a year |",
          "|---|---|---|---|---|---|"]
    opt_post = _cagr(series["OPT: optimiser"][1]["returns"])
    L.append(f"| Unlimited (fractional) | OPT | {_cagr(series['OPT: optimiser'][0]['returns']):+.1%} | {opt_post:+.1%} | "
             f"{series['OPT: optimiser'][0]['names']:.0f} | {series['OPT: optimiser'][0]['turnover']:.1f}x |")
    for capital in (1e5, 3e5, 1e6):
        for name, kw in (("OPT", {}), ("OPT, 15 stocks", {"max_names": 15})):
            pre = run(oos, data, bc, sectors, target_opt, tax=False, capital=capital, **kw)
            post = run(oos, data, bc, sectors, target_opt, tax=True, capital=capital, **kw)
            L.append(f"| ₹{capital / 1e5:.0f} lakh | {name} | {_cagr(pre['returns']):+.1%} | {_cagr(post['returns']):+.1%} | "
                     f"{pre['names']:.0f} | {pre['turnover']:.1f}x |")
            _log(f"capital {capital:.0f} {name} done")
    text = "\n".join(L)
    (UP_OUT / f"fine_tune_{variant}_{key}.md").write_text(text)
    return text


def cmd_fine_tune(args) -> None:
    print(fine_tune(args.variant, args.horizon))


def cmd_backtest(args) -> None:
    print(backtest(args.variant, args.horizon, not args.no_sensitivity)[0])


def add_commands(sub) -> None:
    b = sub.add_parser("construct-backtest", help="turnover-aware construction (buffer, optimiser) with costs and tax")
    b.add_argument("--variant", default="v3")
    b.add_argument("--horizon", default="3m")
    b.add_argument("--no-sensitivity", action="store_true")
    b.set_defaults(func=cmd_backtest)
    f = sub.add_parser("construct-finetune", help="after-tax comparison with index funds, tax-aware and crash-guard "
                                                  "variants, real account sizes")
    f.add_argument("--variant", default="v3")
    f.add_argument("--horizon", default="3m")
    f.set_defaults(func=cmd_fine_tune)
    hb = sub.add_parser("horizon-blend", help="63-day vs 126-day targets vs their blend, incl. the after-tax plan")
    hb.add_argument("--variant", default="v3")
    hb.set_defaults(func=lambda a: print(horizon_blend_test(a.variant)))


def horizon_blend_test(variant: str = "v3") -> str:
    """63-day vs 126-day targets vs a 50/50 blend of their within-date z-scores, measured as stock
    selection and as the after-tax portfolio the plan actually runs (tax-aware, crash guard)."""
    from scipy.stats import norm

    from . import forecast as F
    from .audit import selection
    from .metrics import perf_stats
    from .upgrades import _size_neutral
    o3 = pd.read_pickle(UP_OUT / f"oos_3m_{variant}.pkl")
    o6 = pd.read_pickle(UP_OUT / f"oos_6m_{variant}.pkl")
    common = o3.index.intersection(o6.index)
    o3, o6 = o3.loc[common], o6.loc[common]
    z = lambda o: o.groupby(level=0)["p_beat_raw"].transform(  # noqa: E731
        lambda s: norm.ppf(s.rank(pct=True).clip(0.005, 0.995)))
    scores = {"63-day target (current)": z(o3), "126-day target": z(o6), "50/50 blend": 0.5 * z(o3) + 0.5 * z(o6)}
    L = [f"# 63-day vs 126-day targets ({variant}, {common.get_level_values(0).nunique()} dates from "
         f"{common.get_level_values(0).min().date()})", "",
         "| Score | 3-month: IC (t) | 3-month size-neutral top fifth (t) | 6-month: IC (t) | "
         "6-month size-neutral top fifth (t) |", "|---|---|---|---|---|"]
    for name, sc in scores.items():
        r = []
        for o, key in ((o3, "3m"), (o6, "6m")):
            x = o.assign(p_beat_raw=sc)
            m = selection(x, F.HORIZONS[key], 0.004)
            sn = selection(_size_neutral(x), F.HORIZONS[key], 0.004)
            r.append(f"{m['ic']:+.3f} ({m['ic_t']:.1f}) | {sn['top_vs_avg']:+.2%} ({sn['top_vs_avg_t']:.1f})")
        L.append(f"| {name} | " + " | ".join(r) + " |")
    from .forecast_cli import load_daily
    sp = _spec(variant, "3m")
    data, bc, _, uni = load_daily(sp["universe"])
    L += ["", "Portfolio the plan runs (tax-aware optimiser, crash guard; 0.20% a side; taxed, sold at the end):", "",
          "| Score | Before tax | After tax | Sharpe | Max drawdown | Turnover |", "|---|---|---|---|---|---|"]
    for name, sc in scores.items():
        oo = o3.assign(p_beat_raw=sc)
        kw = dict(tax_aware=True, crash="half")
        pre = run(oo, data, bc, dict(uni.sectors), target_opt, tax=False, **kw)
        post = run(oo, data, bc, dict(uni.sectors), target_opt, tax=True, **kw)
        a = perf_stats(pre["returns"])
        L.append(f"| {name} | {_cagr(pre['returns']):+.1%} | {_cagr(post['returns']):+.1%} | {a['Sharpe']:.2f} | "
                 f"{a['MaxDrawdown']:.1%} | {pre['turnover']:.1f}x |")
        _log(f"{name} done")
    text = "\n".join(L)
    (UP_OUT / f"horizon_blend_{variant}.md").write_text(text)
    return text
