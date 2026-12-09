"""What to build on the point-in-time panel: why v3 failed there, and what beats a Momentum 30 fund.

    python -m quantmodel pit-experiments            # writes output/upgrades/pit_experiments.md (about an hour)

1. Diagnosis: the IC of each feature group against 3-month excess returns, on the point-in-time
   universe and on today's stock list, and the IC of the sector-neutral vs market-relative target.
2. Model variants, each a walk-forward on the point-in-time panel (same purge, refits, window):
   v3 as published; v3 without the short-term reversal group; v3 with a market-relative target
   (no sector median); and a trend + low-volatility Ridge (momentum, 52-week-high, trend, low
   idiosyncratic volatility; market-relative target; no size/beta neutralisation). Plus a
   model-free trend + low-volatility score.
3. Each through the tax-aware optimiser (crash guard half), with the alpha horizon fix, against the
   Momentum 30 replica on the same universe. The gate for any new model: beat that replica after tax.
4. Delisting haircut sensitivity: distress delistings (NSE compulsory/liquidation, or a price
   collapse before the last trade; mergers excluded) exit 30% or 50% below their last traded price.
"""

from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd

REVERSAL = ["ret_1m", "ret_5d", "ret_1d", "rsi_14", "dist_20d_high", "dist_20d_low"]
TREND_LOWVOL = ["mom_12_1", "mom_6_1", "dist_52w_high", "trend_200", "sma_50_200", "idio_vol_252", "vol_252",
                "downside_vol_126"]
# Share-swap mergers that look like collapses (PSU bank amalgamations of 2019-2020): never a distress exit
MERGERS = {"ALBK", "ANDHRABANK", "CORPBANK", "ORIENTBANK", "SYNDIBANK", "UNITEDBNK", "VIJAYABANK", "DENABANK",
           "HDFC", "INGVYSYABK", "MINDTREE", "ABIRLANUVO", "TATASTLBSL", "CADILAHC", "RANBAXY"}


def _log(m: str) -> None:
    print(f"[pitexp] {m}", file=sys.stderr, flush=True)


def distress(data, members, delisted: dict) -> dict[str, str]:
    """Stocks whose trading stopped in distress: NSE compulsory/liquidation delisting, or a fall of 60%
    in the last 6 months, or 30% with a last price under ₹50. Mergers and share swaps are excluded."""
    from .pitpanel import BHAV
    try:
        x = pd.read_excel(BHAV / "delisted.xlsx")
        kind = dict(zip(x["Symbol"].astype(str).str.strip(), x["Type of Delisting"].astype(str).str.strip()))
    except Exception:                                    # noqa: BLE001
        kind = {}
    out = {}
    for t, last in delisted.items():
        sym = t.removesuffix(".NS").split("~")[0]
        if sym in MERGERS or not members[t].any():
            continue
        s = data.close[t].loc[:pd.Timestamp(last)].dropna()
        r = s.iloc[-1] / s.iloc[-127] - 1 if len(s) > 127 else np.nan
        k = kind.get(sym, "")
        if any(w in k for w in ("Compulsory", "Liquidation", "gazette")) or r <= -0.6 or (r <= -0.3 and s.iloc[-1] < 50):
            out[t] = last
    return out


def haircut(data, dist: dict, h: float):
    """A copy of `data` where each distress stock, after its last trade, is worth (1 - h) x its last price."""
    if h <= 0 or not dist:
        return data
    c = data.close.copy()
    for t, last in dist.items():
        after = c.index > pd.Timestamp(last)
        c.loc[after, t] = c.loc[after, t] * (1 - h)
    return SimpleNamespace(**{**vars(data), "close": c})


def prepare(top: int = 200, key: str = "3m"):
    from . import forecast as F
    from .forecast_cli import _with_labels, load_daily
    from .pitpanel import build
    data, members, sectors, delisted = build(top=top)
    _, bc, bo, _ = load_daily("india_wide")
    bc = bc.reindex(data.close.index).ffill()
    feats = F.daily_features(data, bc)
    names = list(F.DAILY_FEATURES)
    steps = data.close.index
    base = F.long_panel(feats, F.RAW_DAILY, steps)
    hz = F.HORIZONS[key]
    fwd, ex = F.daily_labels(data, bc, bo, hz)
    panel = _with_labels(base, fwd, ex)
    st = lambda df: df.stack(future_stack=True).reindex(panel.index).to_numpy()  # noqa: E731
    mem = members.reindex_like(fwd).fillna(False).astype(bool)
    vol = np.log(data.close).diff().rolling(63, min_periods=40).std() * np.sqrt(hz.h)
    mk = fwd.where(mem)
    mktrel = (fwd.sub(mk.median(axis=1), axis=0)) / vol.replace(0, np.nan)
    panel = panel.assign(target=st(F.sector_resid_target(fwd, data.close, sectors, hz.h)), target_mkt=st(mktrel))
    panel = panel[members.stack(future_stack=True).reindex(panel.index).fillna(False).to_numpy()]
    _log(f"panel {len(panel):,} rows")
    return SimpleNamespace(data=data, members=members, sectors=sectors, delisted=delisted, bc=bc, bo=bo,
                           panel=panel, names=names, steps=steps, hz=hz, fwd=fwd)


def walk(P, feats: list[str], target: str, neutral: bool, tag: str) -> pd.DataFrame:
    from . import forecast as F
    from .upgrades import MODELS, OUT
    path = OUT / f"oos_3m_pit_{tag}.pkl"
    if path.exists():
        return pd.read_pickle(path)
    p = P.panel.copy()
    p["target"] = p[target]
    fl = list(feats)
    if neutral:
        p, fl = F.neutralize(p, list(feats) + [b for b in F.NEUTRAL_BY if b not in feats])
        fl = [f for f in fl if f in feats]
    _log(f"{tag}: {len(fl)} features, target {target}, neutral {neutral}")
    oos = F.run_walk_forward(p, P.steps, P.hz, fl, model_factory=MODELS["resid"], checkpoint=OUT / f"ckpt_3m_pit_{tag}.pkl")
    dv = np.log((P.data.close * P.data.volume).rolling(63, min_periods=40).mean())
    oos["log_tv"] = dv.stack(future_stack=True).reindex(oos.index).to_numpy()
    oos.to_pickle(path)
    return oos


def trend_score(P, dates) -> pd.DataFrame:
    """Model-free: mean of within-date z-scores of 12-1 and 6-1 momentum over 1-year volatility,
    52-week-high proximity, and minus idiosyncratic volatility."""
    from scipy.stats import norm
    p = P.panel
    p = p[p.index.get_level_values(0).isin(set(dates))]
    def z(col):
        return p[col].groupby(level=0).transform(lambda x: norm.ppf(x.rank(pct=True).clip(0.01, 0.99)))
    s = (z("mom_12_1") + z("mom_6_1") + z("dist_52w_high") - z("idio_vol_252")) / 4
    return pd.DataFrame({"p_beat_raw": s, "fwd": p["fwd"], "excess": p["excess"]})


def plan(oos, data, bc, sectors, **kw) -> dict:
    from . import construct as C
    from .metrics import perf_stats
    o = {"tax_aware": True, "crash": "half", **kw}
    pre = C.run(oos, data, bc, sectors, C.target_opt, tax=False, **o)
    post = C.run(oos, data, bc, sectors, C.target_opt, tax=True, **o)
    s = perf_stats(pre["returns"])
    return {"pre": C._cagr(pre["returns"]), "post": C._cagr(post["returns"]), "sharpe": s["Sharpe"],
            "mdd": s["MaxDrawdown"], "turnover": pre["turnover"], "start": pre["returns"].index[0]}


def feature_ic(panel: pd.DataFrame, feats: list[str], label: str = "excess", start: str = "2014") -> pd.Series:
    p = panel[panel.index.get_level_values(0) >= pd.Timestamp(start)]
    dates = sorted(set(p.index.get_level_values(0)))[::5]
    p = p[p.index.get_level_values(0).isin(set(dates))]
    out = {}
    for f in feats:
        ic = p[[f, label]].dropna().groupby(level=0).apply(lambda g: g[f].rank().corr(g[label].rank()) if len(g) > 20 else np.nan)
        ic = ic.dropna()
        out[f] = (ic.mean(), ic.mean() / ic.std() * np.sqrt(len(ic) / 13))      # 63-day overlap: ~13x fewer independent
    return pd.Series(out)


def run_all(top: int = 200) -> str:
    from . import construct as C
    from . import forecast as F
    from .audit import selection
    from .pitpanel import momentum30_pit
    from .universes import get_universe
    from .upgrades import OUT, _panel
    P = prepare(top)
    today = set(get_universe("india_wide").tickers)
    L = ["# Point-in-time experiments: why v3 failed, and what to build instead", ""]

    # 1. Diagnosis
    groups = {"12-1 momentum": "mom_12_1", "6-1 momentum": "mom_6_1", "52-week-high proximity": "dist_52w_high",
              "1-month return (reversal)": "ret_1m", "5-day return": "ret_5d", "RSI(14)": "rsi_14",
              "distance from 20-day low": "dist_20d_low", "idiosyncratic volatility": "idio_vol_252",
              "max drawdown (1y)": "max_dd_252", "size (traded value)": "dollar_vol_63"}
    pit_ic = feature_ic(P.panel, list(groups.values()))
    bp, *_ = _panel("india_wide", "3m", False, start="2013-01-01")
    surv_ic = feature_ic(bp, list(groups.values()))
    L += ["## 1. Which signals survive without survivorship", "",
          "Rank correlation of each raw feature with the 3-month return in excess of NIFTY, 2014-2026 "
          "(t adjusted for overlapping windows).", "",
          "| Feature | Point-in-time universe | Today's 183-stock list |", "|---|---|---|"]
    for name, f in groups.items():
        a, b = pit_ic[f], surv_ic[f]
        L.append(f"| {name} | {a[0]:+.3f} (t {a[1]:.1f}) | {b[0]:+.3f} (t {b[1]:.1f}) |")
    _log("diagnosis done")

    # 2. Variants
    names = [f for f in P.names if f not in ("dow",)]
    variants = {
        "v3 as published (sector-neutral target, all features, size/beta neutral)": ("v3", None),
        "v3 without the reversal group": ("norev", ([f for f in names if f not in REVERSAL], "target", True)),
        "v3 with a market-relative target (no sector median)": ("mkt", (names, "target_mkt", True)),
        "Trend + low-vol Ridge (market-relative target, not neutralised)": ("trend", (TREND_LOWVOL, "target_mkt", False)),
    }
    oos = {}
    for label, (tag, spec) in variants.items():
        oos[label] = pd.read_pickle(OUT / f"oos_3m_pit{top}.pkl") if spec is None else walk(P, *spec, tag=tag)
    ref = oos[next(iter(oos))]
    dates = sorted(set(ref.index.get_level_values(0)))
    oos["Trend + low-vol score (no model)"] = trend_score(P, dates)
    L += ["", "## 2. Stock selection on the point-in-time universe (3 months, out of sample)", "",
          "| Variant | IC (t), all | IC (t), 2020 on | Top fifth vs average (t) |", "|---|---|---|---|"]
    for label, o in oos.items():
        d = o.index.get_level_values(0)
        m, m2 = selection(o, P.hz, 0.004), selection(o[d >= pd.Timestamp("2020")], P.hz, 0.004)
        L.append(f"| {label} | {m['ic']:+.3f} ({m['ic_t']:.1f}) | {m2['ic']:+.3f} ({m2['ic_t']:.1f}) | "
                 f"{m['top_vs_avg']:+.2%} ({m['top_vs_avg_t']:.1f}) |")
    _log("selection done")

    # 3. Through the optimiser
    rows = []                                          # (label, result, oos key, extra kwargs)
    for label, o in oos.items():
        rows.append((label + " (alpha horizon fixed)", plan(o, P.data, P.bc, P.sectors), label, {}))
        _log(f"plan: {label}")
    v3 = next(iter(oos))
    rows.insert(1, ("v3 as published, old alpha scaling", plan(oos[v3], P.data, P.bc, P.sectors, h_scale=1.0), v3,
                    {"h_scale": 1.0}))
    start = rows[0][1]["start"]
    mom = momentum30_pit(P.data, P.members).loc[start:]
    nb = P.bc.pct_change().loc[start:].fillna(0)
    from .metrics import perf_stats
    L += ["", f"## 3. Through the tax-aware optimiser ({start.date()} to {P.data.close.index[-1].date()})", "",
          "0.20% a side, crash guard half, taxed by financial year and sold at the end.", "",
          "| Strategy | Before tax | After tax | Sharpe | Max drawdown | Turnover |", "|---|---|---|---|---|---|"]
    for label, r, _, _ in rows:
        L.append(f"| {label} | {r['pre']:+.1%} | {r['post']:+.1%} | {r['sharpe']:.2f} | {r['mdd']:.1%} | {r['turnover']:.1f}x |")
    for label, r in (("Momentum 30 replica, same universe (fund: TER, tax at the end)", mom), ("NIFTYBEES", nb)):
        s = perf_stats(r)
        L.append(f"| {label} | {C._cagr(r):+.1%} | {C._cagr(C.after_tax_hold(r)):+.1%} | {s['Sharpe']:.2f} | "
                 f"{s['MaxDrawdown']:.1%} | |")
    gate = C._cagr(C.after_tax_hold(mom))
    best = max(rows, key=lambda x: x[1]["post"])
    L += ["", f"Gate: beat the Momentum 30 replica after tax ({gate:+.1%}). Best variant: {best[0]} "
          f"({best[1]['post']:+.1%}): {'PASSES' if best[1]['post'] > gate else 'does not pass'}."]

    # 4. Delisting haircut
    dist = distress(P.data, P.members, P.delisted)
    L += ["", "## 4. Delisting haircut sensitivity", "",
          f"{len(dist)} members stopped trading in distress (NSE compulsory or liquidation delisting, or a 60% fall in "
          "the last 6 months, or 30% with a last price under ₹50; share-swap mergers excluded): "
          + ", ".join(sorted(t.removesuffix('.NS') for t in dist)) + ".", "",
          "Portfolio returns with each distress stock worth less than its last traded price after it stops "
          "trading (the same predictions; labels unchanged):", "",
          "| Strategy, after tax | Last price | -30% | -50% |", "|---|---|---|---|"]
    keep = [rows[0], best] if best[0] != rows[0][0] else [rows[0]]
    for label, _, key, kw in keep:
        vals = [plan(oos[key], haircut(P.data, dist, h), P.bc, P.sectors, **kw)["post"] for h in (0.0, 0.3, 0.5)]
        L.append(f"| {label} | " + " | ".join(f"{v:+.1%}" for v in vals) + " |")
    vals = [C._cagr(C.after_tax_hold(momentum30_pit(haircut(P.data, dist, h), P.members).loc[start:])) for h in (0.0, 0.3, 0.5)]
    L.append("| Momentum 30 replica | " + " | ".join(f"{v:+.1%}" for v in vals) + " |")
    _log("haircut done")
    text = "\n".join(L)
    (OUT / "pit_experiments.md").write_text(text)
    return text




def momentum_variants(top: int = 200) -> str:
    """The Momentum 30 construction (top 30, end of June and December, score x traded value, 5% cap) with
    the signals that survived the point-in-time check added as tilts. Run as a fund (expense ratio, tax
    only at the end) to compare signals, and self-run (0.20% a side, Indian tax on every rebalance)."""
    from . import construct as C
    from .metrics import perf_stats
    from .pitpanel import build
    from .forecast_cli import load_daily
    from .upgrades import OUT
    data, members, sectors, delisted = build(top=top)
    _, bc, _, _ = load_daily("india_wide")
    bc = bc.reindex(data.close.index).ffill()
    c = data.close
    lr = np.log(c).diff()
    hi52 = c / c.rolling(252, min_periods=200).max() - 1
    bl = np.log(bc).diff()
    beta = lr.rolling(252, min_periods=200).cov(bl).div(bl.rolling(252, min_periods=200).var(), axis=0)
    idio = (lr - beta.mul(bl, axis=0)).rolling(252, min_periods=200).std()
    variants = {"Momentum 30 replica": None,
                "+ 52-week-high proximity (weight 0.5)": [(hi52, 0.5)],
                "+ low idiosyncratic volatility (0.5)": [(-idio, 0.5)],
                "+ both (0.5 each)": [(hi52, 0.5), (-idio, 0.5)],
                "+ both (1.0 each)": [(hi52, 1.0), (-idio, 1.0)]}
    start = pd.Timestamp("2018-03-06")
    L = ["# Momentum 30 construction with the point-in-time survivors as tilts", "",
         f"Point-in-time universe (top {top} by traded value), {start.date()} to {c.index[-1].date()}. "
         "As a fund: 0.4% expense ratio and 0.1% trading on its own turnover, long-term tax at the end. "
         "Self-run: the same rebalances in an account with 0.20% a side and tax by financial year.", "",
         "| Variant | Fund, after tax | Sharpe | Max drawdown | Self-run, after tax |", "|---|---|---|---|---|"]
    for name, tilt in variants.items():
        r = C.momentum30_replica(data, eligible=members, tilts=tilt).loc[start:]
        s = perf_stats(r)
        self_run = _self_run(r, data, members, tilt, start)
        L.append(f"| {name} | {C._cagr(C.after_tax_hold(r)):+.1%} | {s['Sharpe']:.2f} | {s['MaxDrawdown']:.1%} | "
                 f"{self_run:+.1%} |")
        _log(name)
    text = "\n".join(L)
    (OUT / "pit_momentum_variants.md").write_text(text)
    return text


def _self_run(fund_r, data, members, tilt, start) -> float:
    """The replica's own holdings, traded in a taxed account: weights from a zero-cost, zero-fee run, rebalanced
    at the same dates, through construct.Account (0.20% a side, short/long-term tax by financial year)."""
    from . import construct as C
    c = data.close
    rets = c.pct_change()
    days = c.index[c.index >= start]
    ends = [d for d, nxt in zip(days[:-1], days[1:]) if d.month in (6, 12) and nxt.month != d.month]
    acct = C.Account(tax=True)
    prev_fy = C._fy_end(days[0])
    vals = []
    weights = C.momentum30_replica(data, eligible=members, tilts=tilt, ter=0.0, cost=0.0, return_weights=True)
    for d in days:
        if vals:
            acct.grow(rets.loc[d], 0.0)
        fy = C._fy_end(d)
        if fy != prev_fy:
            acct.year_end(prev_fy)
            prev_fy = fy
        if d in weights:
            acct.rebalance(weights[d], d)
        elif not vals:                                  # start from the holdings set at the last rebalance
            acct.rebalance(weights[max(k for k in weights if k <= d)], d)
        vals.append(acct.value())
    acct.liquidate(days[-1])
    vals[-1] = acct.value()
    v = pd.Series(vals, index=days)
    return C._cagr(v.pct_change().fillna(0))


def junk_scores(tickers, dates) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(ROE, CFO/PAT) known on each date, from the March (full year) and September (half year, annualised)
    filings, each used from the session after NSE broadcast it."""
    from .fundamentals_pit import DIR, _available
    roe, cash = {}, {}
    for t in tickers:
        p = DIR / f"results_{t.removesuffix('.NS').split('~')[0]}.csv"
        if not p.exists():
            continue
        df = pd.read_csv(p, parse_dates=["end", "broadcast"])
        df = df[df["end"].dt.month.isin([3, 9]) & df["pat_ytd"].notna()].sort_values("end")
        if df.empty:
            continue
        df["avail"] = _available(df["broadcast"].fillna(df["end"] + pd.Timedelta(days=60)))
        ann = df["pat_ytd"] * np.where(df["end"].dt.month == 9, 2.0, 1.0)
        eq = df["equity"].where(df["equity"] > 0)
        df["roe"] = (ann / eq).clip(-1, 1)
        df["cfo_pat"] = (df["cfo_ytd"] / df["pat_ytd"].where(df["pat_ytd"] > 0)).clip(-2, 3)
        df.loc[df["pat_ytd"] <= 0, "cfo_pat"] = -2.0                   # loss-makers: no cash backing to speak of
        s = df.drop_duplicates("avail", keep="last").set_index("avail")
        for col, out in (("roe", roe), ("cfo_pat", cash)):
            x = s[col].dropna()
            if len(x):
                out[t] = x.reindex(dates.union(x.index)).ffill(limit=400).reindex(dates)
    return pd.DataFrame(roe, index=dates), pd.DataFrame(cash, index=dates)


def quality_gate(top: int = 200, cuts=(0.0, 0.15, 0.20), start: str = "2019-06-01") -> str:
    """The Momentum 30 replica on the point-in-time universe with the lowest-quality members removed before
    selection: on each rebalance date, members ranked on the mean of their ROE and CFO/PAT ranks; the bottom
    `cut` of those with data are not eligible. Members without data stay eligible (reported as coverage)."""
    from . import construct as C
    from .forecast_cli import load_daily
    from .metrics import perf_stats
    from .pitpanel import build
    from .upgrades import OUT
    data, members, sectors, delisted = build(top=top)
    roe, cash = junk_scores(list(members.columns), data.close.index)
    start = pd.Timestamp(start)
    q = pd.concat([roe.rank(axis=1, pct=True, na_option="keep").where(members),
                   cash.rank(axis=1, pct=True).where(members)]).groupby(level=0).mean()
    q = q.reindex(index=data.close.index, columns=members.columns)
    qr = q.rank(axis=1, pct=True)
    cov = (q.notna() & members).sum(axis=1) / members.sum(axis=1)
    ends = [d for d in cov.index if d >= start and d.month in (6, 12)]
    L = ["# Quality as a junk-exclusion gate on the Momentum 30 replica (point-in-time universe)", "",
         f"From {start.date()} (cash-flow data starts in the 2019 filings). Quality = mean rank of ROE (annual, or "
         "half-year annualised) and operating cash flow / profit (loss-makers lowest). Members without filings "
         "stay eligible.", "",
         f"Coverage at rebalance dates: {cov.loc[ends].mean():.0%} of members on average "
         f"(min {cov.loc[ends].min():.0%}).", "",
         "| Gate | Fund, after tax | Sharpe | Max drawdown | Worst year |", "|---|---|---|---|---|"]
    bc = load_daily("india_wide")[1].reindex(data.close.index).ffill()
    missing = members & q.isna()
    rows = [(f"drop bottom {c:.0%} (missing filings stay eligible)" if c else "none", members & ~(qr <= c) if c else members)
            for c in cuts]
    rows.append(("drop bottom 20% AND drop missing filings (biased: shown for contrast)", members & ~(qr <= 0.2) & ~missing))
    for label, elig in rows:
        r = C.momentum30_replica(data, eligible=elig).loc[start:]
        s = perf_stats(r)
        worst = (1 + r).groupby(r.index.year).prod().min() - 1
        L.append(f"| {label} | {C._cagr(C.after_tax_hold(r)):+.1%} | {s['Sharpe']:.2f} | {s['MaxDrawdown']:.1%} | "
                 f"{worst:+.1%} |")
    yr = pd.Series({y: cov.loc[[d for d in ends if d.year == y]].mean() for y in sorted({d.year for d in ends})})
    L.insert(5, "Coverage by year: " + ", ".join(f"{y} {v:.0%}" for y, v in yr.items()) + ". Members without "
             "filings (often older or delisted companies whose NSE archive is incomplete) are kept, not treated as junk; "
             "treating them as junk would quietly exclude the companies that later disappeared, which is survivorship again.")
    nb = bc.pct_change().loc[start:].fillna(0)
    L.append(f"| NIFTYBEES | {C._cagr(C.after_tax_hold(nb)):+.1%} | {perf_stats(nb)['Sharpe']:.2f} | "
             f"{perf_stats(nb)['MaxDrawdown']:.1%} | |")
    text = "\n".join(L)
    (OUT / f"pit_quality_gate_{start.date()}.md").write_text(text)
    return text


def add_commands(sub) -> None:
    p = sub.add_parser("pit-experiments", help="diagnose v3 on the point-in-time panel; test trend/low-vol variants")
    p.add_argument("--top", type=int, default=200)
    p.set_defaults(func=lambda a: print(run_all(a.top)))
    m = sub.add_parser("pit-momentum", help="Momentum 30 construction with tilts, as a fund and self-run (PIT)")
    m.add_argument("--top", type=int, default=200)
    m.set_defaults(func=lambda a: print(momentum_variants(a.top)))
    c = sub.add_parser("pit-construction", help="trend score and v3 through optimiser / no-anchor / rank-buffer (PIT)")
    c.add_argument("--top", type=int, default=200)
    c.set_defaults(func=lambda a: print(construction_tests(a.top)))
    q = sub.add_parser("pit-quality", help="quality junk gate on the Momentum 30 replica (PIT; needs fund-collect)")
    q.add_argument("--top", type=int, default=200)
    q.set_defaults(func=lambda a: print(quality_gate(a.top)))


def export_series(top: int = 200) -> dict:
    """Daily returns on the point-in-time panel for the website: the plan (v3 predictions, tax-aware optimiser,
    crash guard half, alpha horizon fixed), the equal-weight 100 most traded, the Momentum 30 replica and
    NIFTYBEES; before tax and after tax. Saved to output/upgrades/pit_series.pkl."""
    from . import construct as C
    from .forecast_cli import load_daily
    from .pitpanel import build, momentum30_pit
    from .upgrades import OUT
    data, members, sectors, _ = build(top=top)
    bc = load_daily("india_wide")[1].reindex(data.close.index).ffill()
    oos = pd.read_pickle(OUT / f"oos_3m_pit{top}.pkl")
    out = {"pre": {}, "post": {}, "turnover": {}}
    for k, (fn, kw) in {"plan": (C.target_opt, {"tax_aware": True, "crash": "half"}), "ew100": (C.target_ew, {})}.items():
        a = C.run(oos, data, bc, sectors, fn, tax=False, **kw)
        b = C.run(oos, data, bc, sectors, fn, tax=True, **kw)
        out["pre"][k], out["post"][k], out["turnover"][k] = a["returns"], b["returns"], a["turnover"]
        _log(f"series {k}")
    idx = out["pre"]["plan"].index
    mom = momentum30_pit(data, members).reindex(idx).fillna(0)
    nb = bc.pct_change().reindex(idx).fillna(0)
    out["pre"]["momentum30"], out["post"]["momentum30"] = mom, C.after_tax_hold(mom)
    out["pre"]["niftybees"], out["post"]["niftybees"] = nb, C.after_tax_hold(nb)
    pd.to_pickle(out, OUT / "pit_series.pkl")
    return out


def construction_tests(top: int = 200) -> str:
    """The trend + low-volatility score (IC 0.069) and v3 through three constructions on the point-in-time
    panel: the optimiser as run (risk vs an equal-weight anchor), the optimiser on total risk (no anchor),
    and a rank buffer (top 20, kept while in the top 35, 35% sector cap). Rebalanced every 20 sessions,
    0.20% a side, tax by financial year, crash guard half."""
    from . import construct as C
    from .metrics import perf_stats
    from .pitpanel import momentum30_pit
    from .upgrades import OUT
    P = prepare(top)
    v3 = pd.read_pickle(OUT / f"oos_3m_pit{top}.pkl")
    dates = sorted(set(v3.index.get_level_values(0)))
    scores = {"Trend + low-vol score": trend_score(P, dates), "v3": v3}
    cons = {"Optimiser, risk vs equal weight (as run)": (C.target_opt, {"tax_aware": True, "crash": "half"}),
            "Optimiser, total risk (no anchor)": (C.target_opt, {"tax_aware": True, "crash": "half", "anchor": False}),
            "Rank buffer: top 20, keep while top 35": (C.target_buffer, {"crash": "half"}),
            "Rank buffer, every 60 sessions": (C.target_buffer, {"crash": "half", "every": 60})}
    L = ["# Construction tests on the point-in-time panel", "",
         "| Signal | Construction | Before tax | After tax | Sharpe | Max drawdown | Turnover | Names |",
         "|---|---|---|---|---|---|---|---|"]
    start = None
    for sname, o in scores.items():
        for cname, (fn, kw) in cons.items():
            pre = C.run(o, P.data, P.bc, P.sectors, fn, tax=False, **kw)
            post = C.run(o, P.data, P.bc, P.sectors, fn, tax=True, **kw)
            st = perf_stats(pre["returns"])
            start = pre["returns"].index[0]
            L.append(f"| {sname} | {cname} | {C._cagr(pre['returns']):+.1%} | {C._cagr(post['returns']):+.1%} | "
                     f"{st['Sharpe']:.2f} | {st['MaxDrawdown']:.1%} | {pre['turnover']:.1f}x | {pre['names']:.0f} |")
            _log(f"{sname} / {cname}")
    mom = momentum30_pit(P.data, P.members).loc[start:]
    st = perf_stats(mom)
    L.append(f"| Momentum 30 replica (fund) | semi-annual, 30 names | {C._cagr(mom):+.1%} | "
             f"{C._cagr(C.after_tax_hold(mom)):+.1%} | {st['Sharpe']:.2f} | {st['MaxDrawdown']:.1%} | | 30 |")
    text = "\n".join(L)
    (OUT / "pit_construction.md").write_text(text)
    return text


def construction_tests2(top: int = 200) -> str:
    """Round 6: the trend + low-vol score through an entry-20 / exit-40 rank buffer (monthly and half-yearly),
    the no-anchor optimiser concentrated to its 25 largest weights, and a 70/30 core-satellite of the
    Momentum 30 fund and the best sleeve (bought once, not rebalanced, so the fund side pays tax only at the end)."""
    from . import construct as C
    from .metrics import perf_stats
    from .pitpanel import momentum30_pit
    from .upgrades import OUT
    P = prepare(top)
    v3 = pd.read_pickle(OUT / f"oos_3m_pit{top}.pkl")
    sc = trend_score(P, sorted(set(v3.index.get_level_values(0))))
    cons = {"Rank buffer 20 / 40, every 20 sessions": (C.target_buffer, {"keep_rank": 40, "crash": "half"}),
            "Rank buffer 20 / 40, every 125 sessions": (C.target_buffer, {"keep_rank": 40, "crash": "half", "every": 125}),
            "Rank buffer 20 / 40, every 125 sessions, no crash guard": (C.target_buffer, {"keep_rank": 40, "every": 125}),
            "Optimiser, total risk, 25 largest weights": (C.target_opt, {"tax_aware": True, "crash": "half",
                                                                         "anchor": False, "max_names": 25})}
    L = ["# Round 6 constructions on the point-in-time panel (trend + low-vol score)", "",
         "| Construction | Before tax | After tax | Sharpe | Max drawdown | Turnover | Names |", "|---|---|---|---|---|---|---|"]
    best, start = None, None
    for name, (fn, kw) in cons.items():
        pre = C.run(sc, P.data, P.bc, P.sectors, fn, tax=False, **kw)
        post = C.run(sc, P.data, P.bc, P.sectors, fn, tax=True, **kw)
        st = perf_stats(pre["returns"])
        start = pre["returns"].index[0]
        L.append(f"| {name} | {C._cagr(pre['returns']):+.1%} | {C._cagr(post['returns']):+.1%} | {st['Sharpe']:.2f} | "
                 f"{st['MaxDrawdown']:.1%} | {pre['turnover']:.1f}x | {pre['names']:.0f} |")
        if best is None or C._cagr(post["returns"]) > best[1]:
            best = (name, C._cagr(post["returns"]), pre["returns"], post["returns"])
        _log(name)
    mom = momentum30_pit(P.data, P.members).loc[start:]
    mom_post = C.after_tax_hold(mom)
    st = perf_stats(mom)
    L.append(f"| Momentum 30 replica (fund) | {C._cagr(mom):+.1%} | {C._cagr(mom_post):+.1%} | {st['Sharpe']:.2f} | "
             f"{st['MaxDrawdown']:.1%} | | 30 |")
    L += ["", f"## Core-satellite: Momentum 30 fund + the best sleeve ({best[0]})", "",
          "Bought once on the first day and left to drift (no rebalancing, so no extra tax on the fund).", "",
          "| Mix | Before tax | After tax | Sharpe | Max drawdown |", "|---|---|---|---|---|"]
    for wf in (1.0, 0.7, 0.5):
        def mix(a, b):
            idx = a.index.intersection(b.index)
            v = wf * (1 + a.reindex(idx).fillna(0)).cumprod() + (1 - wf) * (1 + b.reindex(idx).fillna(0)).cumprod()
            return v.pct_change().fillna(v.iloc[0] - 1)
        pre, post = mix(mom, best[2]), mix(mom_post, best[3])
        st = perf_stats(pre)
        L.append(f"| {wf:.0%} fund / {1 - wf:.0%} sleeve | {C._cagr(pre):+.1%} | {C._cagr(post):+.1%} | {st['Sharpe']:.2f} | "
                 f"{st['MaxDrawdown']:.1%} |")
    text = "\n".join(L)
    (OUT / "pit_construction2.md").write_text(text)
    return text


def replica_anatomy(top: int = 200) -> str:
    """Which part of the Momentum 30 recipe earns its return on the point-in-time panel: change one ingredient
    at a time (weights, skip-month, volatility scaling, rebalance frequency, number of names)."""
    from . import construct as C
    from .metrics import perf_stats
    from .pitpanel import build
    from .upgrades import OUT
    data, members, _, _ = build(top=top)
    start = pd.Timestamp("2018-03-06")
    variants = {"Replica as built (score x traded value, 6m+12m / vol, June+Dec, 30 names)": {},
                "Equal weight instead of score x traded value": {"weighting": "equal"},
                "Weight by score only (no traded-value tilt)": {"weighting": "score"},
                "Skip the latest month (6-1, 12-1)": {"skip": 21},
                "No volatility scaling": {"vol_scale": False},
                "Rebalanced quarterly": {"months": (3, 6, 9, 12)},
                "20 names": {"n": 20}, "50 names": {"n": 50}}
    L = ["# Anatomy of the Momentum 30 replica (point-in-time universe, fund costs, tax at the end)", "",
         "| Variant | After tax | Sharpe | Max drawdown |", "|---|---|---|---|"]
    for name, kw in variants.items():
        r = C.momentum30_replica(data, eligible=members, **kw).loc[start:]
        s = perf_stats(r)
        L.append(f"| {name} | {C._cagr(C.after_tax_hold(r)):+.1%} | {s['Sharpe']:.2f} | {s['MaxDrawdown']:.1%} |")
        _log(name)
    text = "\n".join(L)
    (OUT / "pit_replica_anatomy.md").write_text(text)
    return text


def lowvol30_pit(data, members, n: int = 30, ter: float = 0.004, cost: float = 0.001) -> pd.Series:
    """A low-volatility 30 replica on the point-in-time universe: the 30 members with the lowest 1-year volatility,
    equal weight, rebalanced at the end of June and December; fund costs."""
    c = data.close
    rets = c.pct_change()
    vol = np.log(c).diff().rolling(252, min_periods=200).std()
    days = c.index
    ends = [d for d, nx in zip(days[:-1], days[1:]) if d.month in (6, 12) and nx.month != d.month]
    out = pd.Series(np.nan, index=days)
    for k, d in enumerate(ends):
        v = vol.loc[d][members.loc[d].reindex(vol.columns).fillna(False).astype(bool)].dropna()
        names = v.sort_values().index[:n]
        end = ends[k + 1] if k + 1 < len(ends) else days[-1]
        period = days[(days > d) & (days <= end)]
        if len(period) == 0 or len(names) == 0:
            continue
        g = (1 + rets.loc[period, names].fillna(0)).cumprod().mean(axis=1)
        daily = g / pd.concat([pd.Series([1.0], index=[d]), g.iloc[:-1]]).to_numpy() - 1
        daily.iloc[0] -= cost
        out.loc[period] = daily.to_numpy() - ter / 252
    return out.dropna()


def _two_asset(a: pd.Series, b: pd.Series, in_b: pd.Series, cost: float = 0.001, tax: bool = True) -> pd.Series:
    """Daily returns of an account that holds fund A, or fund B while `in_b` is True (switching at the close it
    changes); Indian tax by financial year on every switch's realised gains; everything sold at the end."""
    from . import construct as C
    idx = a.index.intersection(b.index)
    r = pd.DataFrame({"A": a.reindex(idx).fillna(0), "B": b.reindex(idx).fillna(0)})
    acct = C.Account(cost=cost, tax=tax, dp=0.0)
    vals, prev_fy, state = [], C._fy_end(idx[0]), None
    for d in idx:
        if vals:
            acct.grow(r.loc[d], 0.0)
        fy = C._fy_end(d)
        if fy != prev_fy:
            acct.year_end(prev_fy)
            prev_fy = fy
        want = "B" if bool(in_b.get(d, False)) else "A"
        if want != state:
            acct.rebalance(pd.Series({want: 1.0}), d)
            state = want
        vals.append(acct.value())
    if tax:
        acct.liquidate(idx[-1])
        vals[-1] = acct.value()
    v = pd.Series(vals, index=idx)
    return v.pct_change().fillna(v.iloc[0] - 1)


def regime_allocation(top: int = 200) -> str:
    """Momentum 30 fund, switched to a defensive sleeve while a regime signal is on (checked at month ends, or
    daily), in a taxed account: does the switch add after-tax return or Sharpe over holding the fund?"""
    from . import construct as C
    from .forecast_cli import load_daily
    from .metrics import perf_stats
    from .pitpanel import build, momentum30_pit
    from .robustness import iima_factors
    from .upgrades import OUT
    data, members, _, _ = build(top=top)
    bc = load_daily("india_wide")[1].reindex(data.close.index).ffill()
    start = pd.Timestamp("2018-03-06")
    mom = momentum30_pit(data, members).loc[start:]
    idx = mom.index
    fac = iima_factors()
    rf = fac["RF"].reindex(idx).ffill().fillna(0.0002) - 0.004 / 252          # arbitrage / liquid fund after costs
    nb = bc.pct_change().reindex(idx).fillna(0)
    lv = lowvol30_pit(data, members).reindex(idx).fillna(0)
    crash = C.crash_flag(bc).reindex(idx).fillna(False)
    trend = (bc < bc.rolling(200, min_periods=180).mean()).reindex(idx).fillna(False)
    month_end = pd.Series(idx.to_period("M"), index=idx)
    me = month_end != month_end.shift(-1)
    at_me = lambda s: s.where(me).ffill().fillna(False).astype(bool)  # noqa: E731
    signals = {"Crash state (NIFTY < 200-day and 20-day vol > 80th pct), month-end": at_me(crash),
               "Crash state, daily": crash,
               "NIFTY below its 200-day average, month-end": at_me(trend)}
    sleeves = {"arbitrage / liquid (risk-free - 0.4%)": rf, "NIFTYBEES": nb, "low-volatility 30 replica": lv}
    L = ["# Regime-based allocation: Momentum 30 fund vs a defensive sleeve (point-in-time, taxed account)", "",
         f"{start.date()} to {idx[-1].date()}. The account pays 0.10% a side on each switch and Indian tax on the "
         "gains it realises, by financial year; everything is sold at the end.", "",
         "| Strategy | Time defensive | Switches | After tax | Sharpe | Max drawdown |", "|---|---|---|---|---|---|"]
    hold = _two_asset(mom, rf, pd.Series(False, index=idx))
    s = perf_stats(_two_asset(mom, rf, pd.Series(False, index=idx), tax=False))
    L.append(f"| Hold the Momentum 30 fund | 0% | 0 | {C._cagr(hold):+.1%} | {s['Sharpe']:.2f} | {s['MaxDrawdown']:.1%} |")
    for sname, sig in signals.items():
        for bname, b in sleeves.items():
            post = _two_asset(mom, b, sig)
            pre = _two_asset(mom, b, sig, tax=False)
            st = perf_stats(pre)
            sw = int((sig.astype(int).diff().abs() > 0).sum())
            L.append(f"| {sname} -> {bname} | {sig.mean():.0%} | {sw} | {C._cagr(post):+.1%} | {st['Sharpe']:.2f} | "
                     f"{st['MaxDrawdown']:.1%} |")
            _log(f"{sname} / {bname}")
    text = "\n".join(L)
    (OUT / "pit_regime.md").write_text(text)
    return text


def concentrated_quality(top: int = 200, starts=("2019-06-01", "2021-06-01")) -> str:
    """Self-run 20-stock Momentum + bottom-15% quality exclusion + rank buffer (held while in the top 30),
    June/December, in a taxed account (0.20% a side), against simply holding the Momentum 30 fund."""
    from . import construct as C
    from .metrics import perf_stats
    from .pitpanel import build
    from .upgrades import OUT
    data, members, _, _ = build(top=top)
    roe, cash = junk_scores(list(members.columns), data.close.index)
    q = pd.concat([roe.rank(axis=1, pct=True).where(members), cash.rank(axis=1, pct=True).where(members)]).groupby(level=0).mean()
    q = q.reindex(index=data.close.index, columns=members.columns)
    gated = members & ~(q.rank(axis=1, pct=True) <= 0.15)
    variants = {"Momentum 30 fund (hold; expense ratio, tax at the end)": None,
                "Self-run: 30 names": dict(eligible=members),
                "Self-run: 20 names": dict(eligible=members, n=20),
                "Self-run: 20 names + quality gate": dict(eligible=gated, n=20),
                "Self-run: 20 names + quality gate + keep while in top 30": dict(eligible=gated, n=20, keep_rank=30)}
    L = ["# Concentrated momentum + quality gate, run yourself, against holding the fund (point-in-time)", ""]
    for st_ in starts:
        start = pd.Timestamp(st_)
        L += [f"## From {start.date()}", "", "| Strategy | After tax | Sharpe | Max drawdown |", "|---|---|---|---|"]
        for name, kw in variants.items():
            if kw is None:
                r = C.momentum30_replica(data, eligible=members).loc[start:]
                post, pre = C.after_tax_hold(r), r
            else:
                pre, post = _self_run_kw(data, start, kw)
            s = perf_stats(pre)
            L.append(f"| {name} | {C._cagr(post):+.1%} | {s['Sharpe']:.2f} | {s['MaxDrawdown']:.1%} |")
            _log(f"{st_} {name}")
        L.append("")
    text = "\n".join(L)
    (OUT / "pit_concentrated_quality.md").write_text(text)
    return text


def _self_run_kw(data, start, kw) -> tuple[pd.Series, pd.Series]:
    """(before-tax, after-tax) daily returns of the replica's own holdings in a taxed account (0.20% a side)."""
    from . import construct as C
    rets = data.close.pct_change()
    days = data.close.index[data.close.index >= start]
    weights = C.momentum30_replica(data, ter=0.0, cost=0.0, return_weights=True, **kw)
    out = []
    for tax in (False, True):
        acct, prev_fy, vals = C.Account(tax=tax), C._fy_end(days[0]), []
        for d in days:
            if vals:
                acct.grow(rets.loc[d], 0.0)
            fy = C._fy_end(d)
            if fy != prev_fy:
                acct.year_end(prev_fy)
                prev_fy = fy
            if d in weights:
                acct.rebalance(weights[d], d)
            elif not vals:
                acct.rebalance(weights[max(k for k in weights if k <= d)], d)
            vals.append(acct.value())
        if tax:
            acct.liquidate(days[-1])
            vals[-1] = acct.value()
        v = pd.Series(vals, index=days)
        out.append(v.pct_change().fillna(0))
    return out[0], out[1]


def robustness_grid(top: int = 200) -> str:
    """Neighbourhood checks for the two Round 7 candidates: names x quality cut (self-run, taxed, from 2021-06),
    and the moving-average length of the regime switch (month-end, to low-vol 30 and to arbitrage)."""
    from . import construct as C
    from .forecast_cli import load_daily
    from .metrics import perf_stats
    from .pitpanel import build, momentum30_pit
    from .robustness import iima_factors
    from .upgrades import OUT
    data, members, _, _ = build(top=top)
    roe, cash = junk_scores(list(members.columns), data.close.index)
    q = pd.concat([roe.rank(axis=1, pct=True).where(members), cash.rank(axis=1, pct=True).where(members)]).groupby(level=0).mean()
    qr = q.reindex(index=data.close.index, columns=members.columns).rank(axis=1, pct=True)
    start = pd.Timestamp("2021-06-01")
    fund = C._cagr(C.after_tax_hold(C.momentum30_replica(data, eligible=members).loc[start:]))
    L = ["# Robustness of the Round 7 candidates (point-in-time)", "",
         f"## Self-run momentum, names x quality cut, after tax from {start.date()} (fund held: {fund:+.1%})", "",
         "| Names | No gate | Bottom 10% out | Bottom 15% out | Bottom 20% out |", "|---|---|---|---|---|"]
    for n in (15, 20, 25, 30):
        cells = []
        for cut in (0.0, 0.10, 0.15, 0.20):
            elig = members & ~(qr <= cut) if cut else members
            cells.append(f"{C._cagr(_self_run_kw(data, start, dict(eligible=elig, n=n))[1]):+.1%}")
            _log(f"grid {n} {cut}")
        L.append(f"| {n} | " + " | ".join(cells) + " |")
    bc = load_daily("india_wide")[1].reindex(data.close.index).ffill()
    s0 = pd.Timestamp("2018-03-06")
    mom = momentum30_pit(data, members).loc[s0:]
    idx = mom.index
    rf = iima_factors()["RF"].reindex(idx).ffill().fillna(0.0002) - 0.004 / 252
    lv = lowvol30_pit(data, members).reindex(idx).fillna(0)
    me = pd.Series(idx.to_period("M"), index=idx)
    me = me != me.shift(-1)
    hold = _two_asset(mom, rf, pd.Series(False, index=idx))
    L += ["", f"## Regime switch at month-end, by moving-average length ({s0.date()} on; fund held {C._cagr(hold):+.1%})", "",
          "| NIFTY below its N-day average | To low-vol 30: after tax | Sharpe | Max drawdown | To arbitrage: after tax | Sharpe | Max drawdown |",
          "|---|---|---|---|---|---|---|"]
    for n in (100, 150, 200, 250):
        sig = (bc < bc.rolling(n, min_periods=int(n * 0.9)).mean()).reindex(idx).fillna(False)
        sig = sig.where(me).ffill().fillna(False).astype(bool)
        row = [str(n)]
        for b in (lv, rf):
            post = _two_asset(mom, b, sig)
            st = perf_stats(_two_asset(mom, b, sig, tax=False))
            row += [f"{C._cagr(post):+.1%}", f"{st['Sharpe']:.2f}", f"{st['MaxDrawdown']:.1%}"]
        L.append("| " + " | ".join(row) + " |")
        _log(f"ma {n}")
    text = "\n".join(L)
    (OUT / "pit_robustness_r7.md").write_text(text)
    return text
