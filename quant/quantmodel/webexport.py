"""Data for the web frontend (quant/web): JSON files under web/public/data/.

    python -m quantmodel web-export [--src OUTPUT_DIR] [--fast]

Every number shown by the site comes from these files, and every file says when and from what it
was built. The server runs this after the evening plan and syncs the site.

Files: meta, plan, universe, performance, research, tracker, news.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .forecast_cli import OUT as FC_OUT

ROOT = Path(__file__).resolve().parents[1]
# On the server the site is served from /var/www/quantmodel; the nightly job writes straight into it.
DEST = Path(os.environ.get("QUANTMODEL_WEB_DATA", ROOT / "web" / "public" / "data"))
UP = FC_OUT.parent / "upgrades"


def _log(m: str) -> None:
    print(f"[web] {m}", file=sys.stderr, flush=True)


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if (math.isnan(x) or math.isinf(x)) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (pd.Timestamp,)):
        return str(x.date())
    return x


def _write(name: str, obj: dict) -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    obj = {"generated_at": str(pd.Timestamp.now("Asia/Kolkata").floor("s")), **obj}
    (DEST / f"{name}.json").write_text(json.dumps(_clean(obj), ensure_ascii=False, separators=(",", ":")))
    _log(f"{name}.json written")


# --------------------------------------------------------------------------- #

def _gate() -> dict:
    """The point-in-time gate: the engine's plan vs the Momentum 30 replica, after tax (pit_series.pkl)."""
    from . import construct as C
    path = UP / "pit_series.pkl"
    g = {"name": "Beat a Momentum 30 fund after tax on the point-in-time universe", "passed": False,
         "engine_after_tax": 0.101, "gate_after_tax": 0.204, "period": ["2018-03-06", "2026-12-08"]}
    if path.exists():
        x = pd.read_pickle(path)
        e, m = C._cagr(x["post"]["plan"]), C._cagr(x["post"]["momentum30"])
        idx = x["post"]["plan"].index
        g.update(engine_after_tax=round(e, 6), gate_after_tax=round(m, 6), passed=bool(e > m),
                 period=[str(idx[0].date()), str(idx[-1].date())])
    return g


GATE = _gate()


def export_plan(src: Path) -> dict:
    path = src / "upgrades" / "plan_latest.json"
    if not path.exists():
        path = UP / "plan_latest.json"
    plan = json.loads(path.read_text()) if path.exists() else {}
    orders = plan.get("orders", [])
    by_sector: dict[str, float] = {}
    for o in orders:
        w = o.get("target_qty", 0) * o.get("price", 0) / max(plan.get("nav", 1) or 1, 1)
        by_sector[o["sector"]] = by_sector.get(o["sector"], 0.0) + w
    plan["sector_weights"] = dict(sorted(by_sector.items(), key=lambda kv: -kv[1]))
    plan["source"] = "rebalance sheet (python -m quantmodel plan), server run"
    # Mode: the sheet is research (paper) unless holdings are synced AND the engine passed the point-in-time gate
    gate = dict(GATE)
    plan["gate"] = gate
    live = bool(plan.get("holdings_file")) and gate["passed"]
    plan["mode"] = "live" if live else "research"
    plan["default_allocation"] = "NIFTY 200 Momentum 30 index fund or ETF"
    plan["mode_reason"] = ("" if live else
                           "The 3-month engine has not beaten a Momentum 30 fund on the point-in-time universe "
                           f"({gate['engine_after_tax']:.1%} vs {gate['gate_after_tax']:.1%} a year after tax, "
                           f"{gate['period'][0][:4]}-{gate['period'][1][:4]}), so its orders are paper-tracked for "
                           "research." + ("" if plan.get("holdings_file") else " No holdings are synced yet."))
    tp = src / "tracker" / "plan_timing_latest.json"
    timing = json.loads(tp.read_text()) if tp.exists() else {}
    by_t = {x["ticker"]: x for x in timing.get("orders", [])}
    for o in plan.get("orders", []):
        lo, hi = o.get("limit_low"), o.get("limit_high")
        band = f"limit ₹{lo:,.2f}-{hi:,.2f}" if lo and hi else "limit band on the sheet"
        x = by_t.get(o["ticker"])
        if x and str(timing.get("at", ""))[:10] >= str(plan.get("date", "")):
            o["timing"] = {"advice": x["advice"], "at": timing["at"], "source": "intraday tracker"}
        elif o.get("qty"):
            o["timing"] = {"advice": f"Place at the open, {band}; the tracker re-checks from 09:46",
                           "at": None, "source": "default"}
    _write("plan", plan)
    return plan


def export_universe() -> None:
    from scipy.stats import norm

    from . import forecast as F
    from .plan import LIQ_TOP, liquidity_rank
    from .upgrades import MODELS, _panel, _spec
    sp = _spec("v3", "3m")
    panel, steps, names, data, uni = _panel(sp["universe"], "3m", sp["nse"])
    panel, feats = F.neutralize(panel, list(names))
    model = F.fit_latest(panel, steps, F.HORIZONS["3m"], feats, model_factory=MODELS[sp["model"]])
    day = steps[-1]
    rows = panel.xs(day, level=0, drop_level=False)
    score = model.predict(rows[feats])["p_beat_raw"].droplevel(0)
    c = data.close
    liq = liquidity_rank(data).loc[day]
    vol = np.log(c).diff().rolling(63).std().loc[day] * np.sqrt(252)
    elig = [t for t in score.index if liq.get(t, 1e9) <= LIQ_TOP]
    rk = score.reindex(elig).rank(pct=True)
    out = []
    for t in score.index:
        s = c[t].dropna()
        out.append({"ticker": t.removesuffix(".NS"), "sector": uni.sectors.get(t, "Other"),
                    "price": s.iloc[-1] if len(s) else None,
                    "ret_1m": s.iloc[-1] / s.iloc[-22] - 1 if len(s) > 22 else None,
                    "ret_3m": s.iloc[-1] / s.iloc[-64] - 1 if len(s) > 64 else None,
                    "ret_1y": s.iloc[-1] / s.iloc[-253] - 1 if len(s) > 253 else None,
                    "vol": vol.get(t), "liquidity_rank": liq.get(t), "eligible": t in elig,
                    "score_pct": rk.get(t), "tier": int(np.ceil(rk[t] * 10)) if t in rk and np.isfinite(rk[t]) else None,
                    "z": float(norm.ppf(min(max(rk[t], 0.005), 0.995))) if t in rk and np.isfinite(rk[t]) else None})
    _write("universe", {"as_of": str(day.date()), "model": "v3 (size-neutral Ridge, 3-month target)",
                        "stocks": sorted(out, key=lambda r: -(r["score_pct"] or -1))})


def _weekly_growth(r: pd.Series) -> pd.Series:
    g = (1 + r.fillna(0)).cumprod()
    return g.resample("W-FRI").last().dropna()


def _pit_block() -> dict | None:
    """The same comparison on NSE's point-in-time universe (delisted stocks included): the site's default view."""
    from . import construct as C
    from .metrics import perf_stats
    path = UP / "pit_series.pkl"
    if not path.exists():
        return None
    x = pd.read_pickle(path)
    pre, post, to = x["pre"], x["post"], x["turnover"]
    labels = {"plan": "The plan (3-month engine, tax-aware optimiser)", "ew100": "Equal-weight 100 most traded",
              "momentum30": "Momentum 30 fund (replica)", "niftybees": "NIFTYBEES"}
    weekly = pd.DataFrame({k: _weekly_growth(v) for k, v in pre.items()})
    dd = weekly / weekly.cummax() - 1
    yearly = pd.DataFrame({k: (1 + v).groupby(v.index.year).prod() - 1 for k, v in pre.items()})
    summary = []
    for k in pre:
        st = perf_stats(pre[k])
        summary.append({"key": k, "label": labels[k], "cagr_pre_tax": C._cagr(pre[k]), "cagr_after_tax": C._cagr(post[k]),
                        "sharpe": st.get("Sharpe"), "max_drawdown": st.get("MaxDrawdown"),
                        "volatility": st.get("Volatility"), "turnover": to.get(k)})
    idx = pre["plan"].index
    return {"period": [str(idx[0].date()), str(idx[-1].date())], "labels": labels, "summary": summary,
            "notes": ["NSE's point-in-time universe: on each date the 200 most traded stocks, delisted and merged "
                      "companies included (1,038 in all). Out of sample from March 2018. Total returns: NSE's "
                      "dividends are added on their ex-dates.",
                      "Costs 0.20% a side; Indian capital-gains tax by financial year, everything sold at the end. "
                      "The fund pays its expense ratio and long-term tax at the end."],
            "growth": {"dates": [str(d.date()) for d in weekly.index], **{k: weekly[k].round(4).tolist() for k in weekly}},
            "drawdown": {"dates": [str(d.date()) for d in dd.index], **{k: dd[k].round(4).tolist() for k in dd}},
            "yearly": {"years": [int(y) for y in yearly.index], **{k: yearly[k].round(4).tolist() for k in yearly}}}


def export_performance(fast: bool = False) -> None:
    from . import construct as C
    from .data import download_series
    from .forecast_cli import load_daily
    from .metrics import perf_stats
    oos = pd.read_pickle(UP / "oos_3m_v3.pkl")
    data, bc, _, uni = load_daily("india_wide")
    sec = dict(uni.sectors)
    runs = {"plan": (C.target_opt, {"tax_aware": True, "crash": "half"}),
            "optimiser": (C.target_opt, {}), "old_plan": (C.target_s1l, {}), "ew100": (C.target_ew, {})}
    labels = {"plan": "The plan (tax-aware optimiser + crash guard)", "optimiser": "Optimiser",
              "old_plan": "Old plan: top 15", "ew100": "Equal-weight 100 most traded",
              "momentum30": "Momentum 30 fund (replica)", "niftybees": "NIFTYBEES"}
    pre, post, turnover = {}, {}, {}
    for k, (fn, kw) in runs.items():
        if fast and k in ("optimiser", "old_plan"):
            continue
        a = C.run(oos, data, bc, sec, fn, tax=False, **kw)
        b = C.run(oos, data, bc, sec, fn, tax=True, **kw)
        pre[k], post[k], turnover[k] = a["returns"], b["returns"], a["turnover"]
        _log(f"performance {k}")
    idx = pre["plan"].index
    mom = C.momentum30_replica(data).reindex(idx).fillna(0)
    nb = bc.pct_change().reindex(idx).fillna(0)
    pre["momentum30"], post["momentum30"] = mom, C.after_tax_hold(mom)
    pre["niftybees"], post["niftybees"] = nb, C.after_tax_hold(nb)
    weekly = pd.DataFrame({k: _weekly_growth(v) for k, v in pre.items()})
    dd = weekly / weekly.cummax() - 1
    yearly = pd.DataFrame({k: (1 + v).groupby(v.index.year).prod() - 1 for k, v in pre.items()})
    summary = []
    for k in pre:
        st = perf_stats(pre[k])
        summary.append({"key": k, "label": labels[k], "cagr_pre_tax": C._cagr(pre[k]), "cagr_after_tax": C._cagr(post[k]),
                        "sharpe": st.get("Sharpe"), "max_drawdown": st.get("MaxDrawdown"),
                        "volatility": st.get("Volatility"), "turnover": turnover.get(k)})
    etf = download_series("MOMENTUM.NS", start="2022-08-01").pct_change()
    start = pd.Timestamp("2022-09-01")
    since = {}
    for k in ("plan", "ew100"):
        fn, kw = runs[k]
        a = C.run(oos, data, bc, sec, fn, tax=False, start=start, **kw)["returns"]
        since[k] = _weekly_growth(a[a.index >= start])
    for k, r in (("momentum_etf", etf), ("niftybees", nb)):
        since[k] = _weekly_growth(r[r.index >= start].dropna())
    since_df = pd.DataFrame(since).dropna(how="all").ffill()
    since_df = since_df / since_df.iloc[0]
    pit = _pit_block()
    _write("performance", {
        "pit": pit,
        "period": [str(idx[0].date()), str(idx[-1].date())],
        "labels": labels,
        "notes": ["Out-of-sample backtest. Costs 0.20% a side; Indian capital-gains tax by financial year, and "
                  "everything sold at the end. Funds pay long-term tax at the end and an expense ratio.",
                  "The stock list is today's, so every row except NIFTYBEES and the real ETF is flattered by "
                  "survivorship: about 6% a year. On NSE's point-in-time universe (delisted stocks included, dividends "
                  "included, 2018-2026) the plan made 11.5% a year after tax, not 17.9%, level with NIFTYBEES (11.3%), "
                  "while a Momentum 30 replica made 20.9%."],
        "summary": summary,
        "growth": {"dates": [str(d.date()) for d in weekly.index], **{k: weekly[k].round(4).tolist() for k in weekly}},
        "drawdown": {"dates": [str(d.date()) for d in dd.index], **{k: dd[k].round(4).tolist() for k in dd}},
        "yearly": {"years": [int(y) for y in yearly.index], **{k: yearly[k].round(4).tolist() for k in yearly}},
        "since_etf": {"start": str(start.date()), "dates": [str(d.date()) for d in since_df.index],
                      **{k: since_df[k].round(4).tolist() for k in since_df},
                      "labels": {"plan": labels["plan"], "ew100": labels["ew100"],
                                 "momentum_etf": "Momentum 30 ETF (MOMENTUM.NS, actual)", "niftybees": "NIFTYBEES"}},
    })


def export_research() -> None:
    from .upgrades import OUT as UPO, VARIANTS, _row
    from . import forecast as F
    ladder = []
    desc = {"v0": "74 large caps, Ridge (old engine)", "v1": "183 liquid stocks", "v2": "+ sector-neutral, volatility-scaled target",
            "v3": "+ size and beta removed (current)", "v4": "v3, one feature group pruned", "v5": "v3 + NSE delivery and futures",
            "v6": "v3 + 12 formulaic alphas", "v7": "LightGBM (Huber)", "v8": "LightGBM (LambdaRank)",
            "v9": "Ridge + LightGBM blend", "v10": "v3 + macro tailwinds"}
    for key in ("3m", "1m"):
        for v in VARIANTS:
            p = UPO / f"oos_{key}_{v}.pkl"
            if not p.exists():
                continue
            r = _row(pd.read_pickle(p), F.HORIZONS[key], 0.004)
            ladder.append({"horizon": key, "variant": v, "description": desc.get(v, v), "ic": r["IC vs NIFTY excess"],
                           "ic_t": r["IC t"], "top_vs_avg": r["top fifth vs avg"], "top_t": r["t"],
                           "size_exposure": r["size exposure"], "size_neutral": r["size-neutral vs avg"],
                           "size_neutral_t": r["size-neutral t"]})
            _log(f"research {key} {v}")
    verdicts = [
        {"area": "Model", "change": "Size and beta neutralisation (v3)", "result": "Size-neutral +2.20% a quarter (t 5.4), from +0.44% (t 1.0)", "status": "adopted"},
        {"area": "Model", "change": "LightGBM, LambdaRank, Ridge+LightGBM blend", "result": "Higher raw IC, but the small-cap tilt returns; no better size-neutral", "status": "rejected"},
        {"area": "Model", "change": "NSE delivery % and futures data (v5)", "result": "Slightly worse in every window", "status": "rejected"},
        {"area": "Model", "change": "Macro tailwinds: copper, crude, gold, USD/INR, US 10y (v10)", "result": "Identical to v3; feature IC 0.00-0.01", "status": "rejected"},
        {"area": "Model", "change": "63-day + 126-day target blend", "result": "Plan 19.8% vs 20.0% after tax (before the alpha fix)", "status": "rejected"},
        {"area": "Model", "change": "Quality-value from NSE filings (ROE, cash backing, earnings yield...)", "result": "Alone IC +0.009 (t 0.6); blend lowers the 3-month spread", "status": "rejected"},
        {"area": "Portfolio", "change": "Turnover-aware optimiser", "result": "+2.6 pts a year after tax vs the top-15 rule; turnover 2.4x vs 5.8x", "status": "adopted"},
        {"area": "Portfolio", "change": "Tax-aware selling", "result": "+1.0 pt a year after tax; turnover halved", "status": "adopted"},
        {"area": "Portfolio", "change": "Crash guard: half size in the crash-risk state", "result": "Max drawdown -37.1% vs -39.6%", "status": "adopted"},
        {"area": "Portfolio", "change": "Trim at once when the crash state starts", "result": "19.3% vs 20.0% after tax (before the alpha fix)", "status": "rejected"},
        {"area": "Portfolio", "change": "Buy-the-pullback entry timing", "result": "About -6 pts a year", "status": "rejected"},
        {"area": "Events", "change": "HARD_VETO filings (37 since 2023)", "result": "No drift after the first possible trade; fatter 5-day tail", "status": "flag + no adding"},
        {"area": "Events", "change": "Negative catalysts (22)", "result": "No drift (t -0.5)", "status": "flag only"},
        {"area": "Events", "change": "Institutional block-sale overhang (38)", "result": "+0.5% after 5 days (t 0.5); tail p 0.09", "status": "flag only"},
        {"area": "Intraday", "change": "500-session training, recent sessions weighted", "result": "IC +0.041 (t 6.9) vs +0.037", "status": "adopted"},
        {"area": "Intraday", "change": "Sector-relative moves + VWAP x volume conviction", "result": "IC +0.048 (t 9.0); top-bottom t 5.9", "status": "adopted"},
        {"area": "Intraday", "change": "ORB / VWAP setups, 5 years, 60,477 trades", "result": "-0.11% per trade after costs", "status": "rejected"},
    ]
    robustness = [
        {"check": "Alpha after India market, size, value and momentum factors (IIM Ahmedabad)", "value": "+1.6% a year, t 0.7", "verdict": "Not significant: mostly momentum exposure"},
        {"check": "Active Sharpe vs plain 12-1 momentum on the same stocks", "value": "0.63 vs 0.33", "verdict": "A better momentum strategy"},
        {"check": "Survivorship lift in today's list", "value": "+6.8% a year (t 4.5); -5.8% on the point-in-time list", "verdict": "Every backtest on today's list is flattered"},
        {"check": "v3 on NSE's point-in-time universe (top 200 by traded value, delisted included), 2018-2026", "value": "IC 0.033 (t 1.8); 0.012 (t 0.7) since 2020", "verdict": "The 3-month edge was mostly survivorship"},
        {"check": "Control: v3 on today's list, also trained from 2013", "value": "IC 0.067 (t 3.3)", "verdict": "Not the shorter history"},
        {"check": "The plan on the point-in-time universe, after tax", "value": "11.5% vs NIFTYBEES 11.3%, Momentum 30 replica 20.9% (with dividends)", "verdict": "Does not beat an index fund"},
        {"check": "Probability of backtest overfitting: model variants", "value": "62%", "verdict": "Picking variants by backtest is chance"},
        {"check": "Probability of backtest overfitting: constructions", "value": "26%", "verdict": "Some information"},
        {"check": "Deflated Sharpe (46-200 trials)", "value": "55-74%", "verdict": "Short of the 95% bar"},
    ]
    surv = []
    sp = FC_OUT.parent / "pit_survivorship.md"
    for line in (sp.read_text().splitlines() if sp.exists() else []):
        parts = [x.strip() for x in line.strip("|").split("|")]
        if len(parts) >= 5 and parts[0].isdigit():
            surv.append({"year": int(parts[0]), "top100_ever": int(parts[1]), "missing": int(parts[2]),
                         "share_missing": float(parts[3]), "examples": parts[4]})
    events = [
        {"class": "HARD_VETO", "events": 37, "already_gone": -0.014, "after_5d": 0.005, "t": 0.6, "tail": 0.135, "tail_control": 0.065, "rule": "No adding; review"},
        {"class": "CATALYST_NEG", "events": 22, "already_gone": -0.0041, "after_5d": -0.002, "t": -0.5, "tail": 0.0, "tail_control": 0.055, "rule": "Flag only"},
        {"class": "CATALYST_POS", "events": 382, "already_gone": 0.0059, "after_5d": -0.0004, "t": -0.2, "tail": 0.084, "tail_control": 0.065, "rule": "Flag only"},
        {"class": "EARNINGS", "events": 4767, "already_gone": 0.0008, "after_5d": -0.001, "t": -1.5, "tail": 0.115, "tail_control": 0.074, "rule": "Flag only"},
        {"class": "Block-sale overhang ≥0.5% mcap", "events": 38, "already_gone": 0.0013, "after_5d": 0.005, "t": 0.5, "tail": 0.158, "tail_control": 0.083, "rule": "Flag only"},
    ]
    accounts = [{"account": "Unlimited", "after_tax": 0.191}, {"account": "₹1 lakh", "after_tax": 0.179},
                {"account": "₹3 lakh", "after_tax": 0.187}, {"account": "₹10 lakh", "after_tax": 0.190}]
    active = [
        {"rule": "Default allocation: NIFTY 200 Momentum 30 fund", "detail": "Nothing tested beat it on the "
         "point-in-time universe after tax (20.9% a year with dividends, 2018-2026)", "kind": "allocation"},
        {"rule": "3-month engine (v3) and tax-aware optimiser", "detail": "Research and paper tracking only: 11.5% "
         "after tax on the point-in-time universe", "kind": "research"},
        {"rule": "Filing veto (rules + Gemini)", "detail": "A HARD_VETO filing blocks adding to a stock for 10 "
         "sessions; never forces a sale", "kind": "gate"},
        {"rule": "Intraday tracker (sector-relative)", "detail": "Records and scores predictions; below the cost "
         "of a round trip, so not traded", "kind": "tracking"},
    ]
    _write("research", {"active_rules": active, "ladder": ladder, "verdicts": verdicts, "robustness": robustness, "survivorship": surv,
                        "events": events, "accounts": accounts,
                        "notes": "All results out of sample; sources: docs/UPGRADES.md, docs/ROBUSTNESS.md, docs/NEWS.md."})


def export_tracker(src: Path) -> None:
    tdir = src / "tracker"
    variants = {"base": "120 sessions (old)", "long": "500 sessions, decayed", "nomarket": "No NIFTY-level inputs",
                "sector_long": "Sector-relative + conviction (current)"}
    comp, series = [], {}
    for k, label in variants.items():
        p = tdir / f"backtest_records_{k}.csv.gz"
        if not p.exists():
            continue
        r = pd.read_csv(p, parse_dates=["date"])
        r = r[r["tradable"]]
        ic = r.groupby(["date", "snapshot"]).apply(lambda g: g["pclose_c"].rank().corr(g["exc"].rank())).groupby(level=0).mean()
        q = r.groupby(["date", "snapshot"])["pclose_c"].rank(pct=True)
        tmb = (r["exc"].where(q > 0.8).groupby([r["date"], r["snapshot"]]).mean()
               - r["exc"].where(q <= 0.2).groupby([r["date"], r["snapshot"]]).mean()).groupby(level=0).mean()
        comp.append({"key": k, "label": label, "ic": ic.mean(), "ic_t": ic.mean() / ic.std() * np.sqrt(len(ic)),
                     "tmb": tmb.mean(), "tmb_t": tmb.mean() / tmb.std() * np.sqrt(len(tmb)), "days": len(ic),
                     "ic_pos_share": (ic > 0).mean()})
        if k == "sector_long":
            by_snap = r.groupby(["snapshot", "date"]).apply(lambda g: g["pclose_c"].rank().corr(g["exc"].rank())).groupby(level=0).mean()
            series = {"dates": [str(d.date()) for d in ic.index], "ic": ic.round(4).tolist(),
                      "ic_roll20": ic.rolling(20, min_periods=5).mean().round(4).tolist(),
                      "tmb_cum": tmb.cumsum().round(5).tolist(),
                      "by_snapshot": [{"snapshot": s, "ic": v} for s, v in by_snap.items()]}
        _log(f"tracker {k}")
    live = []
    for f in sorted(tdir.glob("record_*.csv")):
        d = pd.read_csv(f)
        live.append({"date": f.stem.replace("record_", ""), "rows": len(d)})
    _write("tracker", {"comparison": comp, "current": series, "live_days": live, "cost_floor": 0.0015,
                       "schedule": ["09:05 train", "09:46-14:46 every 30 min: predict", "15:50 compare"]})


def export_news(src: Path) -> None:
    files = sorted((src / "news").glob("ledger_*.csv"))
    if not files:
        _write("news", {"recent": [], "monthly": []})
        return
    led = pd.concat([pd.read_csv(f, parse_dates=["published_at_ist", "session"]) for f in files]).drop_duplicates("id")
    mat = led[~led["event_class"].isin(["ROUTINE", "OTHER"])].copy()
    mat["month"] = mat["published_at_ist"].dt.to_period("M").astype(str)
    monthly = mat.groupby(["month", "event_class"]).size().unstack(fill_value=0).reset_index()
    last = mat["published_at_ist"].max()
    recent = mat[mat["published_at_ist"] >= last - pd.Timedelta(days=21)].sort_values("published_at_ist", ascending=False)
    recent = recent.head(150)
    try:                                         # the same disclosure filed twice (feeds, XBRL copy, categories)
        from .llm import group_filings
        grp = group_filings(recent)
    except Exception:                            # noqa: BLE001
        grp = pd.Series(range(len(recent)), index=recent.index)
    first = {g: i for i, g in reversed(list(zip(recent.index, grp)))}
    size = grp.value_counts()
    rec = [{"time": str(r.published_at_ist), "ticker": r.ticker.removesuffix(".NS"), "class": r.event_class,
            "summary": r.summary, "link": r.link if isinstance(r.link, str) else "",
            "group": int(grp[r.Index]), "primary": bool(first[grp[r.Index]] == r.Index),
            "related": int(size[grp[r.Index]]) - 1} for r in recent.itertuples()]
    llm = {"items": [], "counts": {}}
    lp = src / "news" / "llm_labels.csv"
    if lp.exists():
        lab = pd.read_csv(lp, dtype={"id": str}).drop_duplicates("id", keep="last")
        if "dup_of" in lab:                          # one row per disclosure, not per duplicate filing
            lab = lab[lab["dup_of"].fillna("").astype(str).isin(["", "nan"])]
        try:                                         # labels written before the dedupe existed
            from .llm import group_filings
            j = lab.merge(led.assign(id=led["id"].astype(str))[["id", "summary", "published_at_ist"]], on="id", how="left")
            j["published_at_ist"] = j["published_at_ist"].fillna(pd.to_datetime(j["session"]))
            j["summary"] = j["summary"].fillna(j["reason"])
            lab = lab[~group_filings(j.set_index(lab.index)).duplicated().to_numpy()]
        except Exception as e:                       # noqa: BLE001
            _log(f"label grouping skipped: {e}")
        lab = lab[pd.to_datetime(lab["session"]) >= pd.to_datetime(lab["session"]).max() - pd.Timedelta(days=21)]
        info = led.assign(id=led["id"].astype(str)).set_index("id")
        order = {"HARD_VETO": 0, "CATALYST_NEG": 1, "CATALYST_POS": 2, "MATERIAL": 3, "EARNINGS": 4, "ROUTINE": 5}
        lab = lab.assign(o=lab["llm_class"].map(order).fillna(9)).sort_values(["o", "session"], ascending=[True, False])
        llm = {"model": str(lab["model"].iloc[-1]) if len(lab) else None,
               "counts": lab["llm_class"].value_counts().to_dict(),
               "items": [{"session": r.session, "ticker": r.ticker.removesuffix(".NS"), "rule_class": r.rule_class,
                          "llm_class": r.llm_class, "reason": r.reason,
                          "link": str(info["link"].get(r.id, "")) if "link" in info else ""}
                         for r in lab[lab["llm_class"] != "ROUTINE"].head(40).itertuples()]}
    _write("news", {"recent": rec, "monthly": monthly.to_dict("records"), "llm": llm,
                    "classes": ["HARD_VETO", "CATALYST_NEG", "CATALYST_POS", "EARNINGS", "MATERIAL"],
                    "total_filings": int(len(led)), "material": int(len(mat))})


def export_meta(src: Path) -> None:
    trades = []
    tl = src / "trades_log.jsonl"
    if tl.exists():
        for line in tl.read_text().splitlines()[-10:]:
            try:
                trades.append(json.loads(line))
            except ValueError:
                pass
    ex = {"model_bps": 20.0, "n": 0, "recent": []}
    hp = src / "upgrades" / "holdings.json"
    if hp.exists():
        e = pd.DataFrame(json.loads(hp.read_text()).get("executions", []))
        if len(e):
            m = e.dropna(subset=["slippage_bps"])
            ex.update(n=int(len(e)), matched=int(len(m)),
                      slippage_bps=round(float(m["slippage_bps"].mean()), 1) if len(m) else None,
                      charges_bps=round(float(e["charges_bps"].mean()), 1),
                      total_bps=round(float((m["slippage_bps"] + m["charges_bps"]).mean()), 1) if len(m) else None,
                      recent=e.tail(10).iloc[::-1].where(e.tail(10).notna(), None).to_dict("records"))
    _write("meta", {
        "execution": ex,
        "trades_sync": {"recent": trades[::-1], "upload_path": "upload/trades/",
                        "accepts": ["csv", "pdf"], "max_bytes": 2_000_000,
                        "applied": "within 10 minutes; the site's data refreshes after it"},
        "name": "quantmodel", "market": "NSE India",
        "disclaimer": "Research output, not investment advice. The system never places orders.",
        "schedule": [
            {"time": "08:00-15:00", "job": "fyers-auto", "what": "Picks up the day's Fyers login"},
            {"time": "09:05", "job": "track-train", "what": "Trains the intraday tracker"},
            {"time": "09:00-21:05", "job": "news", "what": "NSE filings into the ledger"},
            {"time": "09:46-14:46", "job": "track-snapshot", "what": "Intraday predictions every 30 minutes"},
            {"time": "15:45", "job": "collect", "what": "Adds the day's 5-minute bars"},
            {"time": "15:50", "job": "track-report", "what": "Predicted vs actual"},
            {"time": "18:30", "job": "picks", "what": "Daily-horizon calls"},
            {"time": "20:15", "job": "plan", "what": "The rebalance sheet"},
            {"time": "20:40", "job": "web", "what": "Rebuilds this site's data"},
            {"time": "every 10 min", "job": "sync-trades", "what": "Applies uploaded tradebooks to holdings"},
            {"time": "23:30", "job": "backup", "what": "Bar store and outputs to S3"},
        ],
        "horizons": [
            {"horizon": "Intraday tracker", "status": "tracking", "note": "Real signal (IC t 9.0), below the cost floor"},
            {"horizon": "Next session", "status": "avoid only", "note": "AVOID side proven"},
            {"horizon": "1 day / 1 week", "status": "no calls", "note": "Not significant"},
            {"horizon": "1 month", "status": "gated", "note": "Edge did not clear costs after survivorship"},
            {"horizon": "3 months (plan)", "status": "research", "note": "Paper only: 11.5% after tax on the "
             "point-in-time universe vs 20.9% for a Momentum 30 fund"},
            {"horizon": "1 year", "status": "gated", "note": "Edge was size, mostly survivorship"},
        ],
    })


DAILY = ("meta", "plan", "news", "tracker", "universe")      # change every day; cheap
STATIC = ("research", "performance")                          # change only when research is re-run


def run(src: Path | None = None, fast: bool = False, only: tuple[str, ...] | None = None) -> None:
    src = src or FC_OUT.parent
    want = set(only or DAILY + STATIC)
    jobs = {"meta": lambda: export_meta(src), "plan": lambda: export_plan(src), "news": lambda: export_news(src),
            "tracker": lambda: export_tracker(src), "universe": export_universe, "research": export_research,
            "performance": lambda: export_performance(fast)}
    for name, fn in jobs.items():
        if name in want:
            try:
                fn()
            except Exception as e:                 # noqa: BLE001 - one failed file must not stop the others
                _log(f"{name} failed: {e}")


def add_commands(sub) -> None:
    p = sub.add_parser("web-export", help="write the web frontend's data files (web/public/data)")
    p.add_argument("--src", default=None, help="output directory to read (default: this machine's output/)")
    p.add_argument("--fast", action="store_true", help="skip the slower construction variants")
    p.add_argument("--daily", action="store_true", help="only the files that change every day (" + ", ".join(DAILY) + ")")
    p.set_defaults(func=lambda a: run(Path(a.src) if a.src else None, a.fast, DAILY if a.daily else None))
