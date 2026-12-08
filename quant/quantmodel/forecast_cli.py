"""Commands for the multi-horizon forecasts.

    python -m quantmodel forecast-test --universe india   # build the track record (once; slow)
    python -m quantmodel predict RELIANCE.NS --universe india
    python -m quantmodel picks --universe india

`forecast-test` runs the walk-forward test for each horizon, calibrates the
probabilities and decides which horizons have earned the right to make calls.
`predict` and `picks` use today's data, models refitted on all history, and
the calibration and verdicts from the test.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import forecast as F
from . import hourly as H
from .data import clean_ohlcv, clean_prices, download_prices, sanitize_ohlc
from .universes import get_universe

OUT = Path(__file__).resolve().parent.parent / "output" / "forecast"
VERSION = "f1"
MARKET_TZ = {"india": "Asia/Kolkata", "us": "America/New_York", "asx": "Australia/Sydney"}
ALL_KEYS = F.DAILY_ORDER + ["intraday"]
OC_BENCH = {"india": "^NSEI"}
SECTOR_CAP = 0.35
# Decisions from the model audit (docs/AUDIT.md).
ENGINES = {"3m": "ridge", "1m": "blend"}      # horizon: model (default: boosted trees)
FACTORIES = {"ridge": lambda: F.LinearHorizonModel(), "blend": lambda: F.BlendHorizonModel(0.5)}
GATES = {
    "1y": "gated by the audit: its edge comes mostly from size, which in a list of today's large caps "
          "is largely survivorship; without size features it is not significant",
    "1m": "on probation after the audit: its stock-picking edge does not clear a 0.40% round trip "
          "once the survivorship tailwind is removed",
    "3m": "on probation after the size check: its edge is a persistent small-over-big tilt (score vs "
          "traded value -0.5); with size-neutral scores it falls to +0.44% a quarter vs the average stock "
          "(t 1.0), and since 2024 it is about zero",
    "intraday": "gated: within the same session its AVOID stocks did only 0.016% worse than neutral "
                "ones (t -1.8); the earlier result came mostly from which sessions the calls fell on",
}
# Rules for BUY lists whenever a horizon is allowed to make them (second review).
MIN_BUY_CONFIDENCE = "Medium"       # Low-confidence BUYs are shown as HOLD / NEUTRAL
MIN_BREADTH, MAX_NAME_WEIGHT = 4, 0.25   # with fewer than 4 BUYs, each takes at most 25% of
                                         # the BUY sleeve; the rest stays in the index fund


def _gate(key: str, skill: dict) -> dict:
    """Apply an audit gate: the horizon's tested verdict is kept for the record."""
    if key in GATES and skill.get("verdict") != "GATED":
        skill = {**skill, "verdict_tested": skill.get("verdict"), "verdict": "GATED",
                 "avoid_proven": False, "reason": GATES[key]}
    return skill
LABEL_VERSION = {"next_session": "oc2"}     # bump when a horizon's labels change


def _log(msg: str) -> None:
    print(f"[forecast] {msg}", file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #

def load_daily(universe: str, start: str = "2006-01-01", fresh: bool = False,
               extra: list[str] | tuple = ()):
    """Daily OHLCV for the universe (plus `extra` tickers) and the benchmark's
    close and open. `fresh` downloads up to today instead of using the cache."""
    uni = get_universe(universe)
    tickers = list(dict.fromkeys(list(uni.tickers) + list(extra)))
    end = (pd.Timestamp.today().normalize() + pd.Timedelta(days=1)).strftime("%Y-%m-%d") if fresh else None
    data = download_prices(tickers, start=start, end=end, ohlc=True)
    if uni.clean_prices:
        data, _ = clean_ohlcv(data)
    data, _ = sanitize_ohlc(data)
    bd = download_prices([uni.benchmark], start=start, end=end, ohlc=True, min_obs=100)
    bc = bd.close[uni.benchmark]
    if uni.clean_prices:
        bc, _ = clean_prices(bc)
    bc = bc.reindex(data.close.index).ffill()
    # Open-to-close benchmark: the index itself where the ETF's free daily
    # opens are unreliable (NIFTYBEES has zero and unadjusted opens).
    ot = OC_BENCH.get(uni.market, uni.benchmark)
    od = download_prices([ot], start=start, end=end, ohlc=True, min_obs=100)
    bo = (od.close[ot].reindex(data.close.index), od.open[ot].reindex(data.close.index))
    return data, bc, bo, uni


def _hash(*frames) -> str:
    h = hashlib.sha256()
    for f in frames:
        h.update(np.nan_to_num(np.asarray(f, float), nan=-1.0).round(6).tobytes())
    return h.hexdigest()[:12]


def _cost(hz: F.Horizon, uni) -> float:
    return F.round_trip_cost(hz, uni.market, uni.cost_bps or 10.0)


def _with_labels(base: pd.DataFrame, fwd: pd.DataFrame, ex: pd.DataFrame) -> pd.DataFrame:
    idx = base.index
    st = lambda df: df.stack(future_stack=True).reindex(idx).to_numpy()
    return base.assign(fwd=st(fwd), excess=st(ex))


def _session_size(index: pd.DatetimeIndex) -> int:
    sizes = pd.Series(1, index=index).groupby(index.normalize()).size()
    return int(sizes.mode().iloc[0])


# --------------------------------------------------------------------------- #
# The test
# --------------------------------------------------------------------------- #

def run_test(universe: str, keys: list[str], start: str = "2006-01-01") -> dict[str, dict]:
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    daily_keys = [k for k in keys if k in F.HORIZONS]
    if daily_keys:
        data, bc, bo, uni = load_daily(universe, start)
        snap = _hash(data.close, data.open, bc)   # the oc benchmark is in LABEL_VERSION
        _log(f"daily data {data.close.index[0].date()} to {data.close.index[-1].date()}, "
             f"{data.close.shape[1]} stocks, snapshot {snap}")
        feats = F.daily_features(data, bc)
        steps = data.close.index
        base = F.long_panel(feats, F.RAW_DAILY, steps)
        for key in daily_keys:
            hz = F.HORIZONS[key]
            fwd, ex = F.daily_labels(data, bc, bo, hz)
            panel = _with_labels(base, fwd, ex)
            _log(f"{key}: walk-forward ({len(panel):,} rows)")
            eng = ENGINES.get(key, "")
            oos = F.run_walk_forward(panel, steps, hz, F.DAILY_FEATURES, model_factory=FACTORIES.get(eng),
                                     checkpoint=OUT / f"ckpt_{universe}_{key}_{VERSION}"
                                                       f"{LABEL_VERSION.get(key, '')}{eng}_{snap}.pkl")
            results[key] = _finish(oos, hz, uni, universe, "Y", None)
    if "intraday" in keys:
        uni = get_universe(universe)
        bars = H.download_hourly(list(uni.tickers) + [uni.benchmark],
                                 stamp=pd.Timestamp.now("UTC").strftime("%Y%m%d"))
        snap = _hash(bars["close"])
        panel, steps = H.hourly_panel(bars, uni.benchmark, _session_size(bars["close"].index))
        _log(f"intraday: walk-forward on {len(steps):,} hourly bars ({len(panel):,} rows), snapshot {snap}")
        oos = F.run_walk_forward(panel, steps, H.INTRADAY, H.HOURLY_FEATURES,
                                 checkpoint=OUT / f"ckpt_{universe}_intraday_{VERSION}_{snap}.pkl",
                                 steps_per_year=H.BARS_PER_YEAR, warmup_years=H.HOURLY_WARMUP_YEARS)
        results["intraday"] = _finish(oos, H.INTRADAY, uni, universe, "Q", "session")
    return results


def _finish(oos: pd.DataFrame, hz: F.Horizon, uni, universe: str, period: str,
            cluster: str | None) -> dict:
    if oos.empty:
        skill = {"verdict": "NONE", "reason": "not enough history to test", "horizon": hz.key,
                 "label": hz.label}
    else:
        if cluster == "session":
            oos["session"] = oos.index.get_level_values(0).normalize()
        oos = F.calibrate_rolling(oos, period)
        skill = F.evaluate(oos, hz, _cost(hz, uni), cluster=cluster)
        oos.to_pickle(OUT / f"oos_{universe}_{hz.key}.pkl")
    skill = _gate(hz.key, skill)
    F.save_skill(skill, OUT / f"skill_{universe}_{hz.key}.json")
    _log(f"{hz.key}: {skill['verdict']} ({skill.get('reason', '')})")
    return skill


def _load_test(universe: str, key: str):
    sp, op = OUT / f"skill_{universe}_{key}.json", OUT / f"oos_{universe}_{key}.pkl"
    if not sp.exists():
        return None, None
    skill = _gate(key, json.loads(sp.read_text()))
    cal = F.calibrator(pd.read_pickle(op)) if op.exists() else None
    return skill, cal


def test_report(universe: str, keys: list[str]) -> str:
    L = [f"# Forecast track record ({universe})", "",
         "Every number is out of sample: at each date the models saw only data available then, "
         "and the probabilities were calibrated only on earlier predictions.", "",
         "| Horizon | Verdict | Test period | Ranking skill (IC, t) | IC 1st / 2nd half | AUC | "
         "Brier skill | BUY calls vs index, after costs (t) | BUY vs average stock (t) | "
         "AVOID calls vs index (t) | AVOID vs average stock (t) |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    detail = []
    for key in keys:
        sp = OUT / f"skill_{universe}_{key}.json"
        if not sp.exists():
            continue
        s = json.loads(sp.read_text())
        if not s.get("n"):
            L.append(f"| {s.get('label', key)} | {s['verdict']} |" + " — |" * 9)
            continue
        f = lambda x, p="+.3f": "—" if x is None else format(x, p)
        L.append(f"| {s['label']} | **{s['verdict']}** | {s['start']} to {s['end']} | "
                 f"{f(s['ic_mean'])} ({f(s['ic_t'], '.1f')}) | {f(s['ic_first_half'])} / "
                 f"{f(s['ic_second_half'])} | {f(s['auc'], '.3f')} | {f(s['brier_skill'], '+.4f')} | "
                 f"{f(s['buy_net_excess'], '+.2%')} ({f(s['buy_net_t'], '.1f')}) | "
                 f"{f(s.get('buy_vs_avg'), '+.2%')} ({f(s.get('buy_vs_avg_t'), '.1f')}) | "
                 f"{f(s['avoid_excess'], '+.2%')} ({f(s['avoid_t'], '.1f')}) | "
                 f"{f(s.get('avoid_vs_avg'), '+.2%')} ({f(s.get('avoid_vs_avg_t'), '.1f')}) |")
        detail += [f"## {s['label']}: {s['verdict']}", "", s["reason"] + ".",
                   f"Round-trip cost assumed: {s['cost_round_trip']:.2%}.", "",
                   "| Band (calibrated P(beat index)) | Calls | Right | Average vs index | "
                   "After costs | Average return | Went up | t |", "|---|---|---|---|---|---|---|---|"]
        for b in F.BAND_ORDER:
            r = s["bands"].get(b, {})
            if not r.get("n"):
                detail.append(f"| {b} | 0 | | | | | | |")
                continue
            detail.append(f"| {b} | {r['n']:,} | {r['hit']:.1%} | {r['mean_excess']:+.2%} | "
                          f"{'' if r.get('net_excess') is None else format(r['net_excess'], '+.2%')} | "
                          f"{r['mean_return']:+.2%} | {r['up_rate']:.0%} | "
                          f"{'' if r.get('t') is None else format(r['t'], '.1f')} |")
        rel = s.get("reliability", {})
        if rel:
            detail += ["", "Calibration (deciles of the predicted probability):", "",
                       "| Predicted | Observed |", "|---|---|"]
            detail += [f"| {p:.1%} | {o:.1%} |" for p, o in zip(rel["predicted"], rel["observed"])]
        detail.append("")
    return "\n".join(L + [""] + detail)


# --------------------------------------------------------------------------- #
# Live forecasts
# --------------------------------------------------------------------------- #

def _cached_model(path: Path, fit):
    if path.exists():
        return pd.read_pickle(path)
    m = fit()
    if m is not None:
        tmp = path.with_suffix(".tmp")
        pd.to_pickle(m, tmp)
        os.replace(tmp, path)
    return m


def live_forecasts(universe: str, extra: list[str] | tuple = (), keys: list[str] | None = None,
                   start: str = "2006-01-01") -> tuple[pd.DataFrame, dict]:
    """One row per (ticker, horizon): probabilities, range, call and confidence."""
    OUT.mkdir(parents=True, exist_ok=True)
    keys = keys or ALL_KEYS
    rows, meta = [], {"skills": {}, "notes": []}
    daily = [k for k in keys if k in F.HORIZONS]
    if daily:
        data, bc, bo, uni = load_daily(universe, start, fresh=True, extra=extra)
        steps = data.close.index
        last = steps[-1]
        meta["daily_asof"] = str(last.date())
        feats = F.daily_features(data, bc)
        base = F.long_panel(feats, F.RAW_DAILY, steps)
        now_rows = base.xs(last, level=0, drop_level=False)
        for key in daily:
            hz = F.HORIZONS[key]
            skill, cal = _load_test(universe, key)
            if skill is None or cal is None:
                meta["notes"].append(f"{hz.label}: no track record yet; run forecast-test first")
                continue
            meta["skills"][key] = skill
            fwd, ex = F.daily_labels(data, bc, bo, hz)
            panel = _with_labels(base, fwd, ex)
            eng = ENGINES.get(key, "")
            model = _cached_model(
                OUT / f"live_{universe}_{key}{eng}_{last.date()}_{_hash(data.close.tail(5))}.pkl",
                lambda hz=hz, panel=panel, eng=eng: F.fit_latest(panel, steps, hz, F.DAILY_FEATURES,
                                                                 model_factory=FACTORIES.get(eng)))
            if model is None:
                continue
            rows += _rows(model, now_rows, F.DAILY_FEATURES, cal, skill, hz)
        meta["universe"] = uni
    if "intraday" in keys:
        uni = get_universe(universe)
        skill, cal = _load_test(universe, "intraday")
        if skill is None or cal is None:
            meta["notes"].append("Intraday: no track record yet; run forecast-test first")
        else:
            meta["skills"]["intraday"] = skill
            tickers = list(dict.fromkeys(list(uni.tickers) + list(extra))) + [uni.benchmark]
            bars = H.download_hourly(tickers)
            n_bar = _session_size(bars["close"].index)
            panel, steps = H.hourly_panel(bars, uni.benchmark, n_bar)
            last = steps[-1]
            today = pd.Timestamp.now(MARKET_TZ.get(uni.market, "UTC")).tz_localize(None).normalize()
            bar_no = int((steps.normalize() == last.normalize()).sum()) - 1
            meta["intraday_asof"] = str(last)
            if last.normalize() != today or bar_no >= n_bar - 1:
                meta["notes"].append(f"Intraday: the market is not in session (last bar {last}); "
                                     "see 'Next session' instead")
            else:
                model = _cached_model(OUT / f"live_{universe}_intraday_{today.date()}.pkl",
                                      lambda: F.fit_latest(panel, steps, H.INTRADAY, H.HOURLY_FEATURES,
                                                           steps_per_year=H.BARS_PER_YEAR))
                if model is not None:
                    rows += _rows(model, panel.xs(last, level=0, drop_level=False), H.HOURLY_FEATURES,
                                  cal, skill, H.INTRADAY)
        meta.setdefault("universe", uni)
    return pd.DataFrame(rows), meta


def _rows(model, now_rows, features, cal, skill, hz) -> list[dict]:
    if now_rows.empty:
        return []
    pr = model.predict(now_rows[features])
    pb = cal["p_beat"].predict(pr["p_beat_raw"].to_numpy())
    pu = cal["p_up"].predict(pr["p_up_raw"].to_numpy())
    # Tier: decile of today's score across the universe (10 = top).
    dec = np.ceil(pr["p_beat_raw"].rank(pct=True) * 10).clip(1, 10).astype(int)
    out = []
    for (_, tk), b, u, q10, q50, q90, k in zip(pr.index, pb, pu, pr["q10"], pr["q50"], pr["q90"], dec):
        base = skill.get("base_rate", 0.5)
        call, conf = F.make_call(b, skill["verdict"], base, bool(skill.get("avoid_proven")))
        call, conf = conviction_floor(call, conf)
        out.append({"ticker": tk, "horizon": hz.key, "label": hz.label, "p_beat": b, "p_up": u,
                    "base": base, "q10": q10, "q50": q50, "q90": q90, "band": F.band(b, base),
                    "call": call, "confidence": conf, "verdict": skill["verdict"], "tier": int(k),
                    "tier_record": tier_record(skill, int(k)), "track": F.track_record(skill, b)})
    return out


def conviction_floor(call: str, conf: str) -> tuple[str, str]:
    """BUY calls below MIN_BUY_CONFIDENCE become HOLD / NEUTRAL."""
    order = {"Low": 0, "Medium": 1, "High": 2}
    if call == "BUY" and order.get(conf, 0) < order[MIN_BUY_CONFIDENCE]:
        return "HOLD / NEUTRAL", "—"
    return call, conf


def sleeve_weights(n: int) -> tuple[float, float]:
    """(weight per BUY name, weight left in the index fund) for a BUY sleeve of n names."""
    if n <= 0:
        return 0.0, 1.0
    w = min(1.0 / n, MAX_NAME_WEIGHT) if n < MIN_BREADTH else 1.0 / n
    return w, max(0.0, 1.0 - w * n)


def tier_record(skill: dict, k: int) -> str:
    r = skill.get("deciles", {}).get(str(k))
    if not r:
        return ""
    return (f"decile {k}: {r['hit']:.0%} beat the index, {r['vs_avg']:+.2%} vs the average stock "
            f"({r['n']:,} past cases)")


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #

def _bench_name(uni) -> str:
    return {"NIFTYBEES.NS": "NIFTY"}.get(uni.benchmark, uni.benchmark)


def _verdict_text(s: dict) -> str:
    if s["verdict"] == "GATED":
        return "no calls (gated by the model audit)"
    buy, avoid = s["verdict"] == "PROVEN", bool(s.get("avoid_proven"))
    if buy and avoid:
        return "proven edge (BUY and AVOID calls)"
    if buy:
        return "proven edge for BUY calls (its past AVOID calls did not lag, so it makes none)"
    if avoid:
        return "AVOID calls only (losers are identifiable; winners do not pay for costs)"
    return {"WEAK": "edge smaller than costs", "NONE": "no proven edge"}.get(s["verdict"], s["verdict"])


def sector_cap(sub: pd.DataFrame, sectors: dict, cap: float = SECTOR_CAP) -> tuple[pd.DataFrame, list[str]]:
    """Keep calls in order of strength, so that no sector exceeds `cap` of the
    list (at least one per sector). Returns (kept, names left out)."""
    limit = max(1, int(np.floor(cap * len(sub))))
    count, keep, left = {}, [], []
    for i, r in sub.iterrows():
        sec = sectors.get(r["ticker"], "Other")
        if count.get(sec, 0) < limit:
            count[sec] = count.get(sec, 0) + 1
            keep.append(i)
        else:
            left.append(f"{r['ticker']} ({sec})")
    return sub.loc[keep], left


def predict_report(ticker: str, df: pd.DataFrame, meta: dict) -> str:
    uni = meta["universe"]
    bn = _bench_name(uni)
    d = df[df["ticker"] == ticker].set_index("horizon")
    L = [f"# {ticker}: forecasts by horizon", "",
         f"Daily data to {meta.get('daily_asof', '—')}"
         + (f"; hourly data to {meta['intraday_asof']}" if "intraday_asof" in meta else "") + ".",
         "", "Tier = where the stock ranks today among the universe on this horizon's model (10 = top "
         "tenth). The record shows how that tier did out of sample.", "",
         f"| Horizon | Call | Confidence | Tier | Record of this tier | Range vs {bn} (10-90%) | "
         "Horizon's status |", "|---|---|---|---|---|---|---|"]
    for key in ALL_KEYS:
        if key not in d.index:
            continue
        r = d.loc[key]
        L.append(f"| {r['label']} | **{r['call']}** | {r['confidence']} | {r['tier']}/10 | "
                 f"{r['tier_record']} | {r['q10']:+.1%} to {r['q90']:+.1%} | "
                 f"{_verdict_text(meta['skills'][key])} |")
    L += ["", "Horizon notes:", ""]
    for key in ALL_KEYS:
        if key in d.index:
            L.append(f"* **{d.loc[key, 'label']}**: {meta['skills'][key]['reason']}.")
    for n in meta["notes"]:
        L.append(f"* {n}")
    calls = d[d["call"].isin(["BUY", "AVOID"])]
    L += ["", "## Bottom line", ""]
    if calls.empty:
        L.append(f"No horizon gives a call for {ticker} today.")
    else:
        for key, r in calls.iterrows():
            L.append(f"* {r['label']}: **{r['call']}** ({r['confidence']} confidence, tier {r['tier']}/10); "
                     f"{r['tier_record']}.")
    L += ["", "Not financial advice. See docs/AUDIT.md for what the model can and cannot do."]
    return "\n".join(L)


def picks_report(df: pd.DataFrame, meta: dict, top: int = 10) -> str:
    uni = meta["universe"]
    bn = _bench_name(uni)
    sectors = dict(uni.sectors)
    L = [f"# Picks by horizon ({len(df['ticker'].unique()) if not df.empty else 0} stocks)", "",
         f"Daily data to {meta.get('daily_asof', '—')}"
         + (f"; hourly data to {meta['intraday_asof']}" if "intraday_asof" in meta else "") + ".", "",
         "Tier = rank today on the horizon's model (10 = top tenth of the universe); the record is how "
         "that tier did out of sample. BUY lists are capped at 35% per sector.", ""]
    for key in ALL_KEYS:
        s = meta["skills"].get(key)
        if s is None:
            continue
        g = df[df["horizon"] == key].sort_values("p_beat", ascending=False)
        if g.empty:
            continue
        L += [f"## {s['label']}: {_verdict_text(s)}", ""]
        if s["verdict"] != "PROVEN" and not s.get("avoid_proven"):
            top10 = g[g["tier"] == 10]["ticker"].tolist()
            low = g[g["tier"] == 1]["ticker"].tolist()
            L += [f"No calls: {s['reason']}.", "", "Leanings, for information only:", "",
                  f"* Tier 10: {', '.join(top10) or 'none'}. {tier_record(s, 10)}.",
                  f"* Tier 1: {', '.join(low) or 'none'}. {tier_record(s, 1)}.", ""]
            continue
        lists = []
        if s["verdict"] == "PROVEN":
            lists.append(("BUY", g[g["call"] == "BUY"]))
        else:
            L += [f"No BUY calls ({s['reason']}).", ""]
        if s.get("avoid_proven"):
            lists.append(("AVOID", g[g["call"] == "AVOID"].sort_values("p_beat")))
        else:
            L += ["No AVOID calls: past AVOID calls on this horizon did not lag the index and the "
                  "average stock.", ""]
        for action, sub in lists:
            n_all = len(sub)
            left = []
            if action == "BUY":
                sub, left = sector_cap(sub, sectors)
            sub = sub.head(top)
            L += [f"**{action}** ({n_all} stocks qualify)", ""]
            if sub.empty:
                L += ["None today.", ""]
                continue
            L += [f"| Stock | Sector | Confidence | Tier | Record of this tier | Range vs {bn} (10-90%) |",
                  "|---|---|---|---|---|---|"]
            for _, r in sub.iterrows():
                L.append(f"| {r['ticker']} | {sectors.get(r['ticker'], 'Other')} | {r['confidence']} | "
                         f"{r['tier']}/10 | {r['tier_record']} | {r['q10']:+.1%} to {r['q90']:+.1%} |")
            if left:
                L.append(f"\nLeft out by the 35% sector cap: {', '.join(left)}.")
            if action == "BUY":
                w, cash = sleeve_weights(len(sub))
                L.append(f"\nSuggested BUY sleeve: {w:.0%} in each name"
                         + (f", {cash:.0%} left in {uni.benchmark} (fewer than {MIN_BREADTH} calls)"
                            if cash > 0 else "") + ".")
            L.append("")
    for n in meta["notes"]:
        L.append(f"* {n}")
    L += ["", "Calls come only from horizons whose out-of-sample test showed an edge after trading "
          "costs and passed the model audit (docs/AUDIT.md). Not financial advice."]
    return "\n".join(L)


# --------------------------------------------------------------------------- #
# Command handlers
# --------------------------------------------------------------------------- #

def _keys(arg: str | None) -> list[str]:
    if not arg or arg == "all":
        return ALL_KEYS
    ks = [k.strip() for k in arg.split(",")]
    bad = [k for k in ks if k not in ALL_KEYS]
    if bad:
        raise SystemExit(f"unknown horizon(s) {bad}; choose from {ALL_KEYS}")
    return ks


def rescore(universe: str, keys: list[str]) -> None:
    """Re-evaluate saved out-of-sample predictions (after a change to the
    evaluation rules) without re-running the models."""
    uni = get_universe(universe)
    for key in keys:
        op = OUT / f"oos_{universe}_{key}.pkl"
        if not op.exists():
            continue
        hz = H.INTRADAY if key == "intraday" else F.HORIZONS[key]
        oos = pd.read_pickle(op)
        skill = _gate(key, F.evaluate(oos, hz, _cost(hz, uni), cluster="session" if key == "intraday" else None))
        F.save_skill(skill, OUT / f"skill_{universe}_{key}.json")
        _log(f"{key}: {skill['verdict']} ({skill.get('reason', '')})")


def cmd_forecast_test(args) -> None:
    keys = _keys(args.horizons)
    if args.rescore:
        rescore(args.universe, keys)
    else:
        run_test(args.universe, keys, args.start)
    text = test_report(args.universe, ALL_KEYS)
    (OUT / f"report_{args.universe}.md").write_text(text)
    print(text)


def cmd_predict(args) -> None:
    uni = get_universe(args.universe)
    extra = [] if args.ticker in uni.tickers else [args.ticker]
    df, meta = live_forecasts(args.universe, extra, _keys(args.horizons), args.start)
    if df.empty or args.ticker not in set(df["ticker"]):
        print("\n".join(["No forecasts available."] + meta["notes"]))
        return
    text = predict_report(args.ticker, df, meta)
    print(text)


def cmd_picks(args) -> None:
    df, meta = live_forecasts(args.universe, (), _keys(args.horizons), args.start)
    if df.empty:
        print("\n".join(["No forecasts available."] + meta["notes"]))
        return
    text = picks_report(df, meta, args.top)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"picks_{args.universe}_{meta.get('daily_asof', 'today')}.md").write_text(text)
    df.to_csv(OUT / f"picks_{args.universe}_{meta.get('daily_asof', 'today')}.csv", index=False)
    print(text)


def add_commands(sub) -> None:
    t = sub.add_parser("forecast-test", help="out-of-sample track record for every horizon (slow)")
    t.add_argument("--universe", default="india")
    t.add_argument("--horizons", default="all", help=f"comma list from {ALL_KEYS}")
    t.add_argument("--start", default="2006-01-01")
    t.add_argument("--rescore", action="store_true",
                   help="re-evaluate saved predictions without re-running the models")
    t.set_defaults(func=cmd_forecast_test)

    p = sub.add_parser("predict", help="one stock: calls and confidence for every horizon")
    p.add_argument("ticker")
    p.add_argument("--universe", default="india")
    p.add_argument("--horizons", default="all")
    p.add_argument("--start", default="2006-01-01")
    p.set_defaults(func=cmd_predict)

    k = sub.add_parser("picks", help="BUY and AVOID lists for every horizon")
    k.add_argument("--universe", default="india")
    k.add_argument("--horizons", default="all")
    k.add_argument("--top", type=int, default=10)
    k.add_argument("--start", default="2006-01-01")
    k.set_defaults(func=cmd_picks)

    r = sub.add_parser("review", help="what the model said N trading days ago vs what happened")
    r.add_argument("--universe", default="india")
    r.add_argument("--days", type=int, default=21)
    r.set_defaults(func=lambda a: cmd_review(a))


# --------------------------------------------------------------------------- #
# Look back: what the model said a month ago, and what happened
# --------------------------------------------------------------------------- #

def _skill_asof(oos: pd.DataFrame, hz: F.Horizon, uni, asof: pd.Timestamp, cluster) -> dict:
    """The horizon's verdict as it stood on `asof`: only predictions whose
    outcome was known before that date, under today's audit rules."""
    past = oos[pd.DatetimeIndex(oos["label_end"]) < asof]
    return _gate(hz.key, F.evaluate(past, hz, _cost(hz, uni), cluster=cluster))


def _calls(o: pd.DataFrame, s: dict) -> pd.DataFrame:
    o = o.copy()
    o["band"] = [F.band(p, b) for p, b in zip(o["p_beat"], o["base_beat"])]
    cc = [F.make_call(p, s["verdict"], b, bool(s.get("avoid_proven")))
          for p, b in zip(o["p_beat"], o["base_beat"])]
    o["call"] = [c for c, _ in cc]
    o["confidence"] = [k for _, k in cc]
    o["tier"] = np.ceil(o.groupby(level=0)["p_beat_raw"].rank(pct=True) * 10).clip(1, 10).astype(int)
    return o


def _score_lines(o: pd.DataFrame, bn: str, by_tier: bool = False) -> list[str]:
    L = ["| Group | Stocks | Beat the index | Average vs index | Average vs the average stock | Average return |",
         "|---|---|---|---|---|---|"]
    o = o.assign(vs_avg=o["excess"] - o.groupby(level=0)["excess"].transform("mean"))
    if by_tier:
        groups = [("Top tiers (9-10)", o["tier"] >= 9), ("Middle (3-8)", o["tier"].between(3, 8)),
                  ("Bottom tiers (1-2)", o["tier"] <= 2)]
    else:
        groups = [("BUY calls", o["call"] == "BUY"), ("AVOID calls", o["call"] == "AVOID"),
                  ("No call / neutral", ~o["call"].isin(["BUY", "AVOID"]))]
    groups.append(("All stocks", o["call"].notna()))
    for name, m in groups:
        g = o[m]
        if g.empty:
            L.append(f"| {name} | 0 | | | | |")
            continue
        L.append(f"| {name} | {len(g):,} | {(g['excess'] > 0).mean():.0%} | {g['excess'].mean():+.2%} | "
                 f"{g['vs_avg'].mean():+.2%} | {g['fwd'].mean():+.2%} |")
    return L


def _drivers(data, bc, bo, hz: F.Horizon, d0: pd.Timestamp, fit_date: pd.Timestamp,
             tickers: list[str]) -> dict[str, str]:
    """For a linear engine: each feature group's push on the stock's score,
    from the exact model that made the prediction (refitted on the same
    training rows, which is deterministic)."""
    from .audit import GROUPS
    feats = F.daily_features(data, bc)
    steps = data.close.index
    base = F.long_panel(feats, F.RAW_DAILY, steps)
    fwd, ex = F.daily_labels(data, bc, bo, hz)
    panel = _with_labels(base, fwd, ex)
    pos = pd.Series(np.arange(len(steps)), index=steps)
    row_pos = pos.reindex(panel.index.get_level_values(0)).to_numpy()
    lab = panel["excess"].notna().to_numpy() & panel["fwd"].notna().to_numpy()
    m = F._train_mask(row_pos, lab, int(pos[fit_date]), hz, 252)
    model = F.LinearHorizonModel().fit(panel[m][F.DAILY_FEATURES], panel[m]["fwd"], panel[m]["excess"])
    rows = panel.xs(d0, level=0)[F.DAILY_FEATURES]
    contrib = pd.DataFrame(model._prep(rows) * model.beat.coef_[0], index=rows.index, columns=F.DAILY_FEATURES)
    grp = pd.DataFrame({g: contrib[[c for c in cols if c in contrib]].sum(axis=1) for g, cols in GROUPS.items()})
    grp = grp - grp.mean()          # relative to the average stock that day
    out = {}
    for t in tickers:
        if t in grp.index:
            r = grp.loc[t].sort_values(key=abs, ascending=False).head(3)
            out[t] = ", ".join(f"{k} {'+' if v > 0 else '−'}" for k, v in r.items())
    return out


def review(universe: str, days: int = 21) -> str:
    uni = get_universe(universe)
    bn = _bench_name(uni)
    sectors = dict(uni.sectors)
    data, bc, bo, _ = load_daily(universe)
    steps = data.close.index
    last = steps[-1]
    t0 = steps[-1 - days]
    L = ["# Looking back: what the model said, and what happened", "",
         f"Data to **{last.date()}**. Every prediction below is the one the model produced on its date: "
         "models trained only on earlier data, probabilities calibrated only on earlier results, and each "
         "horizon's right to make calls judged only on outcomes known by then, under today's audit rules "
         "(docs/AUDIT.md). Tier = rank on the horizon's model that day (10 = top tenth).", ""]

    def horizon_block(key: str, title: str, back: int) -> None:
        nonlocal L
        op = OUT / f"oos_{universe}_{key}.pkl"
        if not op.exists():
            return
        hz = F.HORIZONS[key]
        oos = pd.read_pickle(op)
        d = oos.index.get_level_values(0)
        target = steps[-1 - back]
        d0 = d[d <= target].max()
        s = _skill_asof(oos, hz, uni, d0, None)
        o = _calls(oos.xs(d0, level=0, drop_level=False), s).dropna(subset=["excess"])
        o = o.reset_index(level=0, drop=True)
        end = steps[min(steps.get_loc(d0) + hz.h, len(steps) - 1)]
        px0, px1 = data.close.loc[d0], data.close.loc[end]
        o["vs_avg"] = o["excess"] - o["excess"].mean()
        ic = o["p_beat_raw"].rank().corr(o["excess"].rank())
        has_calls = (o["call"] == "BUY").any() or (o["call"] == "AVOID").any()
        eng = ENGINES.get(key, "gbdt")
        L.extend([f"## {title}: predictions of {d0.date()}, outcome on {end.date()}", "",
                  f"Engine: {eng}. Status on {d0.date()}: **{s['verdict']}**"
                  + (f" (tested: {s['verdict_tested']}; {s['reason']})" if s["verdict"] == "GATED" else "")
                  + f". {bn} over the period: **{bc.loc[end] / bc.loc[d0] - 1:+.2%}**. "
                  f"Normally {s['base_rate']:.0%} of stocks beat {bn} over this horizon.", "",
                  *_score_lines(o.assign(**{}).set_index(pd.MultiIndex.from_product([[d0], o.index])),
                                bn, by_tier=not has_calls), "",
                  f"Rank correlation, predicted vs actual: **{ic:+.2f}** "
                  f"(long-run average {s.get('ic_mean', float('nan')):+.3f}).", ""])
        buys = o[o["call"] == "BUY"].sort_values("p_beat_raw", ascending=False)
        left = []
        if len(buys):
            kept, left = sector_cap(buys.reset_index().rename(columns={"index": "ticker"}), sectors)
            buys = buys.loc[kept["ticker"]]
        drivers = {}
        if eng == "ridge" and len(buys):
            fit_date = pd.Timestamp(oos.xs(d0, level=0)["fit_date"].iloc[0])
            drivers = _drivers(data, bc, bo, hz, d0, fit_date, list(buys.index))
        if len(buys):
            L += [f"**BUY calls** ({len(buys)} after the 35% sector cap"
                  + (f"; left out: {', '.join(left)}" if left else "") + ")", "",
                  f"| Stock | Sector | Confidence | Tier | Price {d0.date()} | Price {end.date()} | Return | "
                  f"vs {bn} | vs average stock | Right? | What drove the call |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
            for tk, r in buys.iterrows():
                L.append(f"| {tk} | {sectors.get(tk, 'Other')} | {r['confidence']} | {r['tier']} | "
                         f"{px0[tk]:,.2f} | {px1[tk]:,.2f} | {r['fwd']:+.1%} | {r['excess']:+.1%} | "
                         f"{r['vs_avg']:+.1%} | {'yes' if r['excess'] > 0 else 'no'} | {drivers.get(tk, '')} |")
            L.append("")
        L += ["All stocks, by tier:", "",
              f"| Stock | Tier | Call | Price {d0.date()} | Price {end.date()} | Return | vs {bn} |",
              "|---|---|---|---|---|---|---|"]
        for tk, r in o.sort_values("p_beat_raw", ascending=False).iterrows():
            L.append(f"| {tk} | {r['tier']} | {r['call']} | {px0[tk]:,.2f} | {px1[tk]:,.2f} | "
                     f"{r['fwd']:+.1%} | {r['excess']:+.1%} |")
        L.append("")

    horizon_block("3m", "3 months (the horizon that makes BUY calls)", 63)
    horizon_block("1m", "1 month (on probation: leanings only)", days)

    for key in ["intraday", "next_session", "1d", "1w"]:
        op = OUT / f"oos_{universe}_{key}.pkl"
        if not op.exists():
            continue
        hz = H.INTRADAY if key == "intraday" else F.HORIZONS[key]
        cluster = "session" if key == "intraday" else None
        oos = pd.read_pickle(op)
        s = _skill_asof(oos, hz, uni, t0, cluster)
        d = oos.index.get_level_values(0)
        o = _calls(oos[(d >= t0) & (d.normalize() <= last)], s).dropna(subset=["excess"])
        if o.empty:
            continue
        ic = o.groupby(level=0).apply(lambda g: g["p_beat"].rank().corr(g["excess"].rank())).mean()
        kk = o.index.get_level_values(0) if cluster is None else o["session"]
        sp = (o.assign(_k=np.asarray(kk)).groupby("_k")
              .apply(lambda q: q.loc[q["band"].str.startswith("AVOID"), "excess"].mean()
                     - q.loc[q["band"] == "NEUTRAL", "excess"].mean()).dropna())
        L += [f"## {hz.label}: every prediction made in the last {days} sessions", "",
              f"{o.index.get_level_values(0).nunique()} prediction times, {len(o):,} stock predictions. "
              f"Status on {t0.date()}: **{_verdict_text(s)}**.", "",
              *_score_lines(o, bn), "",
              f"Average rank correlation, predicted vs actual: **{ic:+.3f}**. "
              + (f"Within the same date, AVOID-band stocks minus NEUTRAL ones: **{sp.mean():+.3%}** "
                 f"over {len(sp)} dates (AVOID worse on {(sp < 0).mean():.0%} of them)." if len(sp) else ""), ""]
    L += ["One period is a small sample: a model with a real edge still has bad months. Judge it on the "
          "long-run record (`forecast-test`, docs/AUDIT.md)."]
    return "\n".join(L)


def cmd_review(args) -> None:
    text = review(args.universe, args.days)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"review_{args.universe}.md").write_text(text)
    print(text)
