"""The 74-stock NIFTY model audit (docs/AUDIT.md).

    python -m quantmodel audit-run --universe india   # experiments: Ridge, shallow trees, no purge (slow)
    python -m quantmodel audit --universe india       # every check, from saved predictions

Checks follow the "74-Stock NIFTY Model Audit Checklist": survivorship and
corporate actions, leakage (purge, point-in-time ranks, intraday timing),
baselines (Ridge, shallow trees, regimes), attribution (grouped permutation
importance, sector concentration) and costs (cost stress, next-open entry,
earnings dates).
"""

from __future__ import annotations

import hashlib
import json
import sys
import time

import numpy as np
import pandas as pd

from . import forecast as F
from . import hourly as H
from .data import CACHE_DIR, download_prices
from .forecast_cli import OUT, VERSION, _cost, _hash, _with_labels, load_daily
from .universes import get_universe

EXPERIMENTS = {  # name: (horizons, model factory, purge)
    "ridge": (["1w", "1m", "3m", "1y"], lambda: F.LinearHorizonModel(), True),
    "depth3": (["3m", "1y"], lambda: F.HorizonModel(max_depth=3), True),
    "nopurge": (["1m", "1y"], lambda: F.HorizonModel(), False),
    "nosize": (["1m", "3m", "1y"], lambda: F.HorizonModel(), True),
    "ridge_nosize": (["1m", "3m"], lambda: F.LinearHorizonModel(), True),
}
# Feature sets for experiments that drop a group (default: all daily features).
NO_SIZE = [f for f in F.DAILY_FEATURES if f not in ("dollar_vol_63", "amihud_63")]
EXPERIMENT_FEATURES = {"nosize": NO_SIZE, "ridge_nosize": NO_SIZE}

GROUPS = {
    "Momentum and trend": ["mom_12_1", "mom_6_1", "mom_3_1", "dist_52w_high", "trend_200", "sma_50_200"],
    "Recent moves (reversal)": ["ret_1m", "ret_5d", "ret_1d", "rsi_14", "dist_20d_high", "dist_20d_low"],
    "Volatility and risk": ["vol_63", "vol_252", "downside_vol_126", "max_dd_252", "beta_252",
                            "idio_vol_252", "skew_63", "vol_21"],
    "Liquidity and size": ["dollar_vol_63", "amihud_63"],
    "Today's bar": ["gap_1d", "oc_1d", "range_1d", "clv_1d", "relvol_1d"],
    "Market backdrop": list(F.MARKET_INFO),
}


def _log(m: str) -> None:
    print(f"[audit] {m}", file=sys.stderr, flush=True)


def _lag(hz: F.Horizon) -> int:
    return max(1, int(np.ceil(hz.label_end / hz.eval_every)))


# --------------------------------------------------------------------------- #
# Experiments
# --------------------------------------------------------------------------- #

def run_experiment(universe: str, name: str, keys: list[str] | None = None) -> None:
    horizons, factory, purge = EXPERIMENTS[name]
    data, bc, bo, uni = load_daily(universe)
    snap = _hash(data.close, data.open, bc)
    feats = F.daily_features(data, bc)
    steps = data.close.index
    base = F.long_panel(feats, F.RAW_DAILY, steps)
    for key in keys or horizons:
        hz = F.HORIZONS[key]
        fwd, ex = F.daily_labels(data, bc, bo, hz)
        panel = _with_labels(base, fwd, ex)
        _log(f"{name} {key}: walk-forward")
        feats_used = EXPERIMENT_FEATURES.get(name, F.DAILY_FEATURES)
        oos = F.run_walk_forward(panel, steps, hz, feats_used, model_factory=factory, purge=purge,
                                 checkpoint=OUT / f"ckpt_{universe}_{key}_{name}_{VERSION}_{snap}.pkl")
        oos.to_pickle(OUT / f"oos_{universe}_{key}_{name}.pkl")
        _log(f"{name} {key}: done ({len(oos):,} predictions)")


# --------------------------------------------------------------------------- #
# Metrics on raw scores (no calibration needed to compare models)
# --------------------------------------------------------------------------- #

def selection(o: pd.DataFrame, hz: F.Horizon, cost: float, col: str = "p_beat_raw",
              excess: str = "excess") -> dict:
    """Rank IC, and the top fifth of stocks by `col` against the index (after a
    round-trip cost) and against the average stock, each with a Newey-West t."""
    o = o.dropna(subset=[col, excess])
    if o.empty:
        return {}
    lag = _lag(hz)
    g = o.groupby(level=0)
    ic = g.apply(lambda q: q[col].rank().corr(q[excess].rank()) if len(q) > 8 else np.nan).dropna()
    pct = g[col].rank(pct=True)
    top = o[pct >= 0.8].groupby(level=0)[excess].mean()
    allm = g[excess].mean()
    net = (top - cost).dropna()
    rel = (top - allm).dropna()
    return {"ic": float(ic.mean()), "ic_t": F.nw_t(ic, lag), "top_net": float(net.mean()),
            "top_net_t": F.nw_t(net, lag), "top_vs_avg": float(rel.mean()), "top_vs_avg_t": F.nw_t(rel, lag),
            "dates": int(len(ic))}


def _buy_band(o: pd.DataFrame) -> pd.Series:
    """True where the calibrated probability is in a BUY band, whether or not
    the horizon is allowed to make calls."""
    return pd.Series([F.band(p, b).startswith("BUY") for p, b in zip(o["p_beat"], o["base_beat"])],
                     index=o.index)


def _calls(o: pd.DataFrame, skill: dict) -> pd.Series:
    return pd.Series([F.make_call(p, skill["verdict"], b, bool(skill.get("avoid_proven")))[0]
                      for p, b in zip(o["p_beat"], o["base_beat"])], index=o.index)


def _load(universe: str, key: str, variant: str = "") -> pd.DataFrame | None:
    p = OUT / f"oos_{universe}_{key}{'_' + variant if variant else ''}.pkl"
    return pd.read_pickle(p) if p.exists() else None


def _skill(universe: str, key: str) -> dict | None:
    p = OUT / f"skill_{universe}_{key}.json"
    return json.loads(p.read_text()) if p.exists() else None


# --------------------------------------------------------------------------- #
# Individual checks
# --------------------------------------------------------------------------- #

def regimes(index_close: pd.Series) -> pd.Series:
    """Bull, sideways or drawdown for each date, from the index alone."""
    c = index_close.ffill()
    dd = c / c.rolling(252, min_periods=60).max() - 1
    sma = c.rolling(200, min_periods=150).mean()
    r63 = c / c.shift(63) - 1
    out = pd.Series("Sideways", index=c.index)
    out[(c > sma) & (r63 > 0.03)] = "Bull"
    out[dd <= -0.10] = "Drawdown"
    return out


NAMED = {"2020 crash (Feb-Jun 2020)": ("2020-02-15", "2020-06-30"),
         "2022 chop (2022)": ("2022-01-01", "2022-12-31"),
         "2023-24 rally (Apr 2023-Sep 2024)": ("2023-04-01", "2024-09-30")}


def regime_table(universe: str, nifty: pd.Series, uni) -> list[str]:
    reg = regimes(nifty)
    L = ["| Horizon | Period | Dates | Rank IC | BUY band vs index | BUY band vs average stock |",
         "|---|---|---|---|---|---|"]
    for key in ["1m", "3m", "1y", "1w"]:
        o, s = _load(universe, key), _skill(universe, key)
        if o is None or s is None:
            continue
        hz = F.HORIZONS[key]
        o = o.dropna(subset=["p_beat", "excess"])
        isbuy = _buy_band(o)
        d = o.index.get_level_values(0)
        slices = [(r, np.asarray(reg.reindex(d) == r)) for r in ("Bull", "Sideways", "Drawdown")]
        slices += [(nm, np.asarray((d >= a) & (d <= b))) for nm, (a, b) in NAMED.items()]
        for nm, m in slices:
            q = o[m]
            if q.empty:
                continue
            sel = selection(q, hz, 0.0)
            buy = q[isbuy[m].to_numpy()]
            allm = q.groupby(level=0)["excess"].mean()
            bm = buy.groupby(level=0)["excess"].mean()
            vs_avg = (bm - allm.reindex(bm.index)).mean() if len(bm) else np.nan
            L.append(f"| {hz.label} | {nm} | {sel.get('dates', 0)} | {sel.get('ic', np.nan):+.3f} | "
                     f"{bm.mean() if len(bm) else np.nan:+.2%} | {vs_avg:+.2%} |")
    return L


def cost_stress(universe: str, uni) -> list[str]:
    L = ["| Horizon | Calls tested | Gross vs index | Net at 0.15% | Net at 0.25% | Net at 0.35% | "
         "Net at 0.50% | Gross vs average stock |", "|---|---|---|---|---|---|---|---|"]
    rows_intra = ["", "| Horizon | Calls tested | Gross vs index | Net at 0.08% | Net at 0.10% | "
                  "Net at 0.15% | AVOID calls vs index (no cost to avoid) |", "|---|---|---|---|---|---|---|"]
    for key in ["1d", "1w", "1m", "3m", "1y", "next_session", "intraday"]:
        o, s = _load(universe, key), _skill(universe, key)
        if o is None or s is None:
            continue
        hz = H.INTRADAY if key == "intraday" else F.HORIZONS[key]
        o = o.dropna(subset=["p_beat", "excess"])
        band = pd.Series([F.band(p, b) for p, b in zip(o["p_beat"], o["base_beat"])], index=o.index)
        k = o.index.get_level_values(0) if key != "intraday" else o["session"]
        buy = o[band.str.startswith("BUY")]
        avoid = o[band.str.startswith("AVOID")]
        allm = o.groupby(k)["excess"].mean()
        bk = buy.index.get_level_values(0) if key != "intraday" else buy["session"]
        bm = buy.groupby(bk)["excess"].mean()
        lag = 0 if key == "intraday" else _lag(hz)

        def net(c):
            x = bm - c
            return f"{x.mean():+.2%} (t {F.nw_t(x, lag):.1f})"
        if hz.intraday:
            ak = avoid.index.get_level_values(0) if key != "intraday" else avoid["session"]
            am = avoid.groupby(ak)["excess"].mean()
            rows_intra.append(f"| {hz.label} | {len(buy):,} BUY-band | {bm.mean():+.3%} | {net(0.0008)} | "
                              f"{net(0.0010)} | {net(0.0015)} | {am.mean():+.3%} (t {F.nw_t(am, lag):.1f}) |")
        else:
            L.append(f"| {hz.label} | {len(buy):,} BUY-band | {bm.mean():+.2%} | {net(0.0015)} | "
                     f"{net(0.0025)} | {net(0.0035)} | {net(0.0050)} | "
                     f"{(bm - allm.reindex(bm.index)).mean():+.2%} |")
    return L + rows_intra


def next_open(universe: str, data, nifty_close: pd.Series, nifty_open: pd.Series) -> list[str]:
    """The same predictions, entered at the next open instead of the signal close.
    Both sides are measured against the NIFTY 50 index (cleaner opens than the ETF)."""
    c, o = data.close, data.open
    bad = (o > data.high * 1.0001) | (o < data.low * 0.9999) | ((o / c.shift(1) - 1).abs() > 0.2) | (o <= 0)
    o = o.mask(bad)
    nc, no = nifty_close.reindex(c.index), nifty_open.reindex(c.index)
    L = ["| Horizon | Selection alpha, close entry | Selection alpha, next-open entry | Retained | "
         "BUY band vs NIFTY, close entry | BUY band vs NIFTY, next-open entry |", "|---|---|---|---|---|---|"]
    for key in ["1d", "1w", "1m", "3m", "1y"]:
        oo, s = _load(universe, key), _skill(universe, key)
        if oo is None or s is None:
            continue
        hz = F.HORIZONS[key]
        oo = oo.dropna(subset=["p_beat"])
        h = hz.h
        ex_close = (c.shift(-h) / c - 1).sub(nc.shift(-h) / nc - 1, axis=0)
        ex_open = (c.shift(-h) / o.shift(-1) - 1).sub(nc.shift(-h) / no.shift(-1) - 1, axis=0)
        st = lambda df: df.stack(future_stack=True).reindex(oo.index).to_numpy()  # noqa: E731
        q = oo.assign(ex_close=st(ex_close), ex_open=st(ex_open)).dropna(subset=["ex_close", "ex_open"])
        a_c = selection(q, hz, 0.0, excess="ex_close")
        a_o = selection(q, hz, 0.0, excess="ex_open")
        b = q[_buy_band(q).to_numpy()]
        bc_ = b.groupby(level=0)["ex_close"].mean().mean() if len(b) else np.nan
        bo_ = b.groupby(level=0)["ex_open"].mean().mean() if len(b) else np.nan
        ret = a_o["top_vs_avg"] / a_c["top_vs_avg"] if a_c.get("top_vs_avg") else np.nan
        L.append(f"| {hz.label} | {a_c['top_vs_avg']:+.3%} (t {a_c['top_vs_avg_t']:.1f}) | "
                 f"{a_o['top_vs_avg']:+.3%} (t {a_o['top_vs_avg_t']:.1f}) | {ret:.0%} | "
                 f"{bc_:+.2%} | {bo_:+.2%} |")
    return L


def sector_concentration(universe: str, uni, picks_csv=None) -> list[str]:
    sectors = dict(uni.sectors)
    L = ["| Horizon | Dates with 3+ BUY calls | Dates where one sector > 35% of calls | Average largest "
         "sector share | Most frequent sectors among BUY calls |", "|---|---|---|---|---|"]
    for key in ["1m", "3m", "1y"]:
        o, s = _load(universe, key), _skill(universe, key)
        if o is None or s is None:
            continue
        o = o.dropna(subset=["p_beat"])
        calls = _calls(o, s)
        b = o[calls == "BUY"]
        if b.empty:
            continue
        sec = pd.Series([sectors.get(t, "Other") for t in b.index.get_level_values(1)], index=b.index)
        per = sec.groupby(level=0).agg(lambda x: x.value_counts(normalize=True).iloc[0])
        n = sec.groupby(level=0).size()
        per3 = per[n >= 3]
        top = sec.value_counts(normalize=True).head(3)
        L.append(f"| {F.HORIZONS[key].label} | {len(per3):,} | {(per3 > 0.35).mean():.0%} | {per3.mean():.0%} | "
                 + ", ".join(f"{k} {v:.0%}" for k, v in top.items()) + " |")
    if picks_csv is not None and picks_csv.exists():
        p = pd.read_csv(picks_csv)
        p = p[p["call"] == "BUY"]
        if len(p):
            L += ["", "Today's BUY calls by sector:", ""]
            for hzk, g in p.groupby("horizon"):
                sh = pd.Series([sectors.get(t, "Other") for t in g["ticker"]]).value_counts(normalize=True)
                L.append(f"* {F.HORIZONS[hzk].label if hzk in F.HORIZONS else hzk} ({len(g)} calls): "
                         + ", ".join(f"{k} {v:.0%}" for k, v in sh.items()))
    return L


def grouped_importance(universe: str, data, bc, bo, keys=("1d", "1w", "1m", "3m", "1y"),
                       train_end="2019-12-31", test_start="2020-07-01", repeats=3) -> list[str]:
    """Drop in out-of-sample rank IC when a whole group of correlated features is
    shuffled together (across stocks within a date; the market group across dates)."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    feats = F.daily_features(data, bc)
    steps = data.close.index
    base = F.long_panel(feats, F.RAW_DAILY, steps)
    rng = np.random.default_rng(0)
    out = {}
    for key in keys:
        hz = F.HORIZONS[key]
        fwd, ex = F.daily_labels(data, bc, bo, hz)
        p = _with_labels(base, fwd, ex).dropna(subset=["excess", "fwd"])
        d = p.index.get_level_values(0)
        pos = pd.Series(np.arange(len(steps)), index=steps)
        end_pos = pos[steps[steps <= pd.Timestamp(train_end)][-1]]
        tr = p[(pos.reindex(d).to_numpy() <= end_pos - hz.label_end - hz.embargo)
               & (pos.reindex(d).to_numpy() % hz.sample == 0)]
        tr = tr[tr.index.get_level_values(0) >= tr.index.get_level_values(0).max() - pd.DateOffset(years=8)]
        te = p[d >= pd.Timestamp(test_start)]
        te = te[te.index.get_level_values(0).isin(steps[::hz.eval_every])]
        prm = F._gbm_params(7, 100)
        prm["min_samples_leaf"] = max(50, min(300, len(tr) // 200))
        m = HistGradientBoostingClassifier(**prm).fit(tr[F.DAILY_FEATURES], (tr["excess"] > 0).astype(int))

        def ic(X):
            s = pd.Series(m.predict_proba(X[F.DAILY_FEATURES])[:, 1], index=X.index)
            q = pd.DataFrame({"s": s, "y": X["excess"]})
            return q.groupby(level=0).apply(lambda g: g["s"].rank().corr(g["y"].rank())).mean()
        base_ic = ic(te)
        res = {}
        dates = te.index.get_level_values(0)
        for gname, cols in GROUPS.items():
            drops = []
            for _ in range(repeats):
                X = te.copy()
                if gname == "Market backdrop":
                    ud = dates.unique()
                    mp = dict(zip(ud, rng.permutation(ud)))
                    first = X.groupby(level=0)[cols].first()
                    X[cols] = first.loc[[mp[x] for x in dates]].to_numpy()
                else:
                    vals = X[cols].to_numpy(copy=True)
                    for idx in X.groupby(level=0).indices.values():
                        vals[idx] = vals[rng.permutation(idx)]
                    X[cols] = vals
                drops.append(base_ic - ic(X))
            res[gname] = float(np.mean(drops))
        out[key] = (base_ic, res)
        _log(f"importance {key}: base IC {base_ic:+.3f}")
    L = ["| Feature group | " + " | ".join(F.HORIZONS[k].label for k in out) + " |",
         "|---|" + "---|" * len(out),
         "| Out-of-sample rank IC, all features | " + " | ".join(f"{out[k][0]:+.3f}" for k in out) + " |"]
    for gname in GROUPS:
        L.append(f"| {gname} | " + " | ".join(f"{out[k][1][gname]:+.3f}" for k in out) + " |")
    return L


def earnings_dates(tickers: list[str]) -> dict[str, pd.DatetimeIndex]:
    key = hashlib.sha1(",".join(sorted(tickers)).encode()).hexdigest()[:12]
    path = CACHE_DIR / f"earnings_{key}_{pd.Timestamp.today():%Y%m%d}.json"
    if path.exists():
        raw = json.loads(path.read_text())
    else:
        import yfinance as yf
        raw = {}
        for t in tickers:
            for attempt in range(3):
                try:
                    e = yf.Ticker(t).get_earnings_dates(limit=100)
                    ix = pd.DatetimeIndex([]) if e is None else e.index
                    if ix.tz is not None:
                        ix = ix.tz_convert("Asia/Kolkata").tz_localize(None)
                    raw[t] = [str(x.date()) for x in ix]
                    break
                except Exception:
                    time.sleep(2 * (attempt + 1))
        path.write_text(json.dumps(raw))
    return {t: pd.DatetimeIndex(sorted(set(v))) for t, v in raw.items()}


def earnings_check(universe: str, data, uni) -> list[str]:
    ed = earnings_dates(list(uni.tickers))
    steps = data.close.index
    pos = pd.Series(np.arange(len(steps)), index=steps)
    near = pd.DataFrame(False, index=steps, columns=data.close.columns)
    for t, dates in ed.items():
        if t not in near.columns:
            continue
        for e in dates:
            i = steps.searchsorted(e)                  # first session on or after the results date
            if i >= len(steps):
                continue
            near.iloc[max(0, i - 3):i + 1, near.columns.get_loc(t)] = True   # issued within 3 sessions before
    cover = f"{sum(len(v) for v in ed.values()):,} results dates for {len(ed)} stocks"
    L = [f"Results dates from Yahoo: {cover}.", "",
         "| Horizon | Calls | Issued within 3 sessions before results | Beat index (near / other) | "
         "Average vs index (near / other) | High-confidence near results: calls, beat index |",
         "|---|---|---|---|---|---|"]
    for key in ["1m", "3m", "1y"]:
        o, s = _load(universe, key), _skill(universe, key)
        if o is None or s is None:
            continue
        o = o.dropna(subset=["p_beat", "excess"])
        calls = _calls(o, s)
        b = o[calls == "BUY"]
        flag = near.stack().reindex(b.index).fillna(False).astype(bool)
        band = pd.Series([F.band(p, x) for p, x in zip(b["p_beat"], b["base_beat"])], index=b.index)
        hi = b[flag & (band == "BUY-High")]
        nb, ob = b[flag], b[~flag]
        L.append(f"| {F.HORIZONS[key].label} | {len(b):,} | {flag.mean():.0%} | "
                 f"{(nb['excess'] > 0).mean():.0%} / {(ob['excess'] > 0).mean():.0%} | "
                 f"{nb['excess'].mean():+.2%} / {ob['excess'].mean():+.2%} | "
                 f"{len(hi)}, {(hi['excess'] > 0).mean() if len(hi) else np.nan:.0%} |")
    del pos
    return L


def calibration_check(universe: str) -> list[str]:
    L = ["| Horizon | Normal odds | Calls at P(beat) 57-63% | They beat the index | Brier skill vs normal odds | "
         "Largest calibration gap (deciles) |", "|---|---|---|---|---|---|"]
    for key in ["intraday", "next_session", "1d", "1w", "1m", "3m", "1y"]:
        o, s = _load(universe, key), _skill(universe, key)
        if o is None or s is None:
            continue
        o = o.dropna(subset=["p_beat", "excess"])
        m = (o["p_beat"] >= 0.57) & (o["p_beat"] <= 0.63)
        rel = s.get("reliability", {})
        gap = max(abs(p - q) for p, q in zip(rel.get("predicted", [0]), rel.get("observed", [0])))
        lab = H.INTRADAY.label if key == "intraday" else F.HORIZONS[key].label
        L.append(f"| {lab} | {s['base_rate']:.0%} | {int(m.sum()):,} | "
                 f"{(o.loc[m, 'excess'] > 0).mean() if m.any() else np.nan:.0%} | {s['brier_skill']:+.4f} | "
                 f"{gap:.1%} |")
    return L


def baselines(universe: str, uni) -> list[str]:
    L = ["| Horizon | Model | Rank IC (t) | Top fifth vs index, after cost (t) | Top fifth vs average stock (t) |",
         "|---|---|---|---|---|"]
    verdicts = []
    for key in ["1w", "1m", "3m", "1y"]:
        hz = F.HORIZONS[key]
        cost = _cost(hz, uni)
        g, r, d3 = _load(universe, key), _load(universe, key, "ridge"), _load(universe, key, "depth3")
        if g is None:
            continue
        variants = [("GBDT (current)", g)]
        if r is not None:
            common = g.index.intersection(r.index)
            gg, rr = g.loc[common], r.loc[common]
            bl = gg.copy()
            pr = lambda x: x["p_beat_raw"].groupby(level=0).rank(pct=True)  # noqa: E731
            bl["p_beat_raw"] = 0.5 * pr(gg) + 0.5 * pr(rr)
            variants = [("GBDT (current)", gg), ("Ridge / logistic", rr), ("50/50 blend", bl)]
        if d3 is not None:
            common = variants[0][1].index.intersection(d3.index)
            variants.append(("GBDT, max depth 3", d3.loc[common]))
        res = {}
        for nm, o in variants:
            m = selection(o, hz, cost)
            res[nm] = m
            L.append(f"| {hz.label} | {nm} | {m['ic']:+.3f} ({m['ic_t']:.1f}) | {m['top_net']:+.2%} "
                     f"({m['top_net_t']:.1f}) | {m['top_vs_avg']:+.2%} ({m['top_vs_avg_t']:.1f}) |")
        if "Ridge / logistic" in res:
            gb, rd, bl = res["GBDT (current)"], res["Ridge / logistic"], res["50/50 blend"]
            best = max(res, key=lambda k: res[k]["ic"])
            verdicts.append((hz.label, gb["ic"], rd["ic"], bl["ic"], best))
    return L, verdicts


def purge_check(universe: str, uni) -> list[str]:
    L = ["| Horizon | Rank IC, purged (current) | Rank IC, no purge | Change | Top fifth vs average, purged | "
         "No purge |", "|---|---|---|---|---|---|"]
    out = []
    for key in ["1m", "1y"]:
        hz = F.HORIZONS[key]
        g, n = _load(universe, key), _load(universe, key, "nopurge")
        if g is None or n is None:
            continue
        common = g.index.intersection(n.index)
        a, b = selection(g.loc[common], hz, 0), selection(n.loc[common], hz, 0)
        ch = b["ic"] / a["ic"] - 1 if a["ic"] else np.nan
        L.append(f"| {hz.label} | {a['ic']:+.3f} | {b['ic']:+.3f} | {ch:+.0%} | {a['top_vs_avg']:+.2%} | "
                 f"{b['top_vs_avg']:+.2%} |")
        out.append((hz.label, a["ic"], b["ic"], ch))
    return L, out


def size_check(universe: str, uni) -> list[str]:
    """Skill with and without the liquidity/size features. In a universe of
    today's large caps, 'smaller then' often means 'grew into the index later',
    which is survivorship the model can learn."""
    L = ["| Horizon | Rank IC, all features (t) | Rank IC, without size and liquidity (t) | "
         "Top fifth vs average stock, all | Without size and liquidity |", "|---|---|---|---|---|"]
    for key in ["1m", "3m", "1y"]:
        hz = F.HORIZONS[key]
        g, n = _load(universe, key), _load(universe, key, "nosize")
        if g is None or n is None:
            continue
        common = g.index.intersection(n.index)
        a, b = selection(g.loc[common], hz, 0), selection(n.loc[common], hz, 0)
        L.append(f"| {hz.label} | {a['ic']:+.3f} ({a['ic_t']:.1f}) | {b['ic']:+.3f} ({b['ic_t']:.1f}) | "
                 f"{a['top_vs_avg']:+.2%} | {b['top_vs_avg']:+.2%} |")
    return L


def selection_net(universe: str, uni) -> list[str]:
    """Stock-picking edge against the equal-weight universe, net of a round trip.
    Unlike 'vs index', this strips out the lift every survivor gets, so the
    survivorship tailwind cannot hide cost drag."""
    L = ["| Horizon | Engine | Top fifth vs average stock | Net of round trip | Without size features, net |",
         "|---|---|---|---|---|"]
    from .forecast_cli import ENGINES
    for key in ["1w", "1m", "3m", "1y"]:
        hz = F.HORIZONS[key]
        cost = _cost(hz, uni)
        eng = ENGINES.get(key, "")
        o = _load(universe, key)
        ns = _load(universe, key, "ridge_nosize" if eng == "ridge" else "nosize")
        if o is None:
            continue
        a = selection(o, hz, cost)
        b = selection(ns, hz, cost) if ns is not None else {}
        nb = f"{b['top_vs_avg'] - cost:+.2%} (t {b['top_vs_avg_t']:.1f} before costs)" if b else "—"
        L.append(f"| {hz.label} | {eng or 'gbdt'} | {a['top_vs_avg']:+.2%} (t {a['top_vs_avg_t']:.1f}) | "
                 f"**{a['top_vs_avg'] - cost:+.2%}** | {nb} |")
    return L


def size_neutral_check(universe: str, data) -> list[str]:
    """The live engine's scores with their traded-value component removed each
    date (cross-sectional regression on the traded-value rank)."""
    from .forecast_cli import ENGINES
    dvr = np.log((data.close * data.volume).rolling(63, min_periods=40).mean())

    def neutral(o):
        def f(g):
            dd = g.index.get_level_values(0)[0]
            r = g["p_beat_raw"].rank(pct=True).to_numpy()
            z = dvr.loc[dd].reindex(g.index.get_level_values(1)).rank(pct=True).to_numpy()
            ok = np.isfinite(z) & np.isfinite(r)
            if ok.sum() > 10:
                b = np.polyfit(z[ok], r[ok], 1)
                r = r - (b[0] * np.nan_to_num(z, nan=0.5) + b[1])
            return pd.Series(r, index=g.index)
        return o.assign(p_beat_raw=o.groupby(level=0, group_keys=False).apply(f))

    def exposure(o):
        return o.groupby(level=0).apply(lambda g: g["p_beat_raw"].rank().corr(
            pd.Series(dvr.loc[g.index.get_level_values(0)[0]].reindex(g.index.get_level_values(1)).to_numpy(),
                      index=g.index).rank())).mean()
    L = ["| Horizon | Engine | Score vs traded value | Top fifth vs avg (t) | Size-neutral: vs avg (t) | "
         "Size-neutral, since 2024 |", "|---|---|---|---|---|---|"]
    for key in ["1m", "3m", "1y"]:
        o = _load(universe, key)
        if o is None:
            continue
        hz = F.HORIZONS[key]
        n = neutral(o)
        a, b = selection(o, hz, 0), selection(n, hz, 0)
        rc = selection(n[n.index.get_level_values(0) >= "2024-01-01"], hz, 0)
        L.append(f"| {hz.label} | {ENGINES.get(key, 'gbdt')} | {exposure(o):+.2f} | {a['top_vs_avg']:+.2%} "
                 f"({a['top_vs_avg_t']:.1f}) | {b['top_vs_avg']:+.2%} ({b['top_vs_avg_t']:.1f}) | "
                 f"{rc['top_vs_avg']:+.2%} |")
    return L


def corporate_actions(universe: str, data, uni) -> list[str]:
    """Large one-day jumps that reverse, or unexplained gaps, left after the repairs."""
    c = data.close
    r = c.pct_change()
    st = r.stack()
    big = st[st.abs() > 0.25]
    rep = int(data.repaired.sum().sum()) if data.repaired is not None else 0
    o, hi, lo = data.open, data.high, data.low
    bad_open = int(((o > hi * 1.0001) | (o < lo * 0.9999) | (o <= 0)).sum().sum())
    L = [f"* One-day moves beyond ±25% left in the cleaned closes: {len(big)}"
         + (": " + ", ".join(f"{t} {d.date()} {v:+.0%}" for (d, t), v in big.head(8).items()) if len(big) else "")
         + ".",
         f"* Bars filled for holidays or repaired: {rep:,}.",
         f"* Opens outside the day's high-low range (or zero), masked in open-based labels: {bad_open:,}."]
    b = download_prices([uni.benchmark], start="2006-01-01", ohlc=True, min_obs=100)
    bo_ = b.open[uni.benchmark]
    bc_ = b.close[uni.benchmark]
    L.append(f"* Benchmark ETF {uni.benchmark}: {int((bo_ <= 0).sum())} zero opens and "
             f"{int(((bc_ / bo_ - 1).abs() > 0.05).sum())} sessions with an open-to-close move beyond 5% "
             "(the index itself had a handful): its opens are not used.")
    return L


# --------------------------------------------------------------------------- #
# The report
# --------------------------------------------------------------------------- #

def report(universe: str) -> str:
    uni = get_universe(universe)
    data, bc, bo, _ = load_daily(universe)
    nifty_close, nifty_open = bo
    picks = sorted(OUT.glob(f"picks_{universe}_*.csv"))
    _log("baselines, purge, regimes, costs")
    base_rows, base_verdicts = baselines(universe, uni)
    purge_rows, purge_res = purge_check(universe, uni)
    size_rows = size_check(universe, uni)
    neutral_rows = size_neutral_check(universe, data)
    reg_rows = regime_table(universe, nifty_close, uni)
    cost_rows = cost_stress(universe, uni)
    net_rows = selection_net(universe, uni)
    _log("next-open entry")
    open_rows = next_open(universe, data, nifty_close, nifty_open)
    _log("sectors, calibration, corporate actions")
    sec_rows = sector_concentration(universe, uni, picks[-1] if picks else None)
    cal_rows = calibration_check(universe)
    ca_rows = corporate_actions(universe, data, uni)
    _log("earnings dates")
    try:
        earn_rows = earnings_check(universe, data, uni)
    except Exception as e:  # network
        earn_rows = [f"Could not fetch results dates: {e}"]
    _log("grouped permutation importance")
    imp_rows = grouped_importance(universe, data, bc, bo)
    L = [f"# Model audit ({universe}): results", ""]
    L += ["## Baselines", "", *base_rows, ""]
    for lab, g, r, b, best in base_verdicts:
        L.append(f"* {lab}: GBDT IC {g:+.3f}, Ridge {r:+.3f}, blend {b:+.3f}; best: {best}.")
    L += ["", "## Purged vs unpurged", "", *purge_rows, "",
          "## Survivorship: skill without size and liquidity", "", *size_rows, "",
          "## Survivorship: size-neutral scores", "", *neutral_rows, "",
          "## Regimes", "", *reg_rows, "",
          "## Cost stress", "", *cost_rows, "",
          "## Selection alpha vs the equal-weight universe, net of costs", "", *net_rows, "",
          "## Next-open entry", "", *open_rows, "",
          "## Sector concentration", "", *sec_rows, "",
          "## Calibration", "", *cal_rows, "",
          "## Corporate actions and data", "", *ca_rows, "",
          "## Earnings dates", "", *earn_rows, "",
          "## Grouped permutation importance (drop in rank IC, 2020-07 onward)", "", *imp_rows, ""]
    return "\n".join(L)


def cmd_audit_run(args) -> None:
    run_experiment(args.universe, args.experiment, args.horizons.split(",") if args.horizons else None)


def cmd_audit(args) -> None:
    text = report(args.universe)
    (OUT / f"audit_{args.universe}.md").write_text(text)
    print(text)


def add_commands(sub) -> None:
    r = sub.add_parser("audit-run", help="audit experiments: ridge, depth3 or nopurge (slow)")
    r.add_argument("experiment", choices=list(EXPERIMENTS))
    r.add_argument("--universe", default="india")
    r.add_argument("--horizons", default=None)
    r.set_defaults(func=cmd_audit_run)
    a = sub.add_parser("audit", help="every audit check, from saved predictions")
    a.add_argument("--universe", default="india")
    a.set_defaults(func=cmd_audit)
