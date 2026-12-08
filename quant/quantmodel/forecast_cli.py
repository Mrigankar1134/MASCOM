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
    bc, bo = bd.close[uni.benchmark], bd.open[uni.benchmark]
    if uni.clean_prices:
        bc, _ = clean_prices(bc)
    bc = bc.reindex(data.close.index).ffill()
    bo = bo.reindex(data.close.index)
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
        snap = _hash(data.close, data.open, bc)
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
            oos = F.run_walk_forward(panel, steps, hz, F.DAILY_FEATURES,
                                     checkpoint=OUT / f"ckpt_{universe}_{key}_{VERSION}_{snap}.pkl")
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
    F.save_skill(skill, OUT / f"skill_{universe}_{hz.key}.json")
    _log(f"{hz.key}: {skill['verdict']} ({skill.get('reason', '')})")
    return skill


def _load_test(universe: str, key: str):
    sp, op = OUT / f"skill_{universe}_{key}.json", OUT / f"oos_{universe}_{key}.pkl"
    if not sp.exists():
        return None, None
    skill = json.loads(sp.read_text())
    cal = F.calibrator(pd.read_pickle(op)) if op.exists() else None
    return skill, cal


def test_report(universe: str, keys: list[str]) -> str:
    L = [f"# Forecast track record ({universe})", "",
         "Every number is out of sample: at each date the models saw only data available then, "
         "and the probabilities were calibrated only on earlier predictions.", "",
         "| Horizon | Verdict | Test period | Ranking skill (IC, t) | IC 1st / 2nd half | AUC | "
         "Brier skill | BUY calls vs index, after costs (t) | AVOID calls vs index (t) |",
         "|---|---|---|---|---|---|---|---|---|"]
    detail = []
    for key in keys:
        sp = OUT / f"skill_{universe}_{key}.json"
        if not sp.exists():
            continue
        s = json.loads(sp.read_text())
        if not s.get("n"):
            L.append(f"| {s.get('label', key)} | {s['verdict']} | — | — | — | — | — | — | — |")
            continue
        f = lambda x, p="+.3f": "—" if x is None else format(x, p)
        L.append(f"| {s['label']} | **{s['verdict']}** | {s['start']} to {s['end']} | "
                 f"{f(s['ic_mean'])} ({f(s['ic_t'], '.1f')}) | {f(s['ic_first_half'])} / "
                 f"{f(s['ic_second_half'])} | {f(s['auc'], '.3f')} | {f(s['brier_skill'], '+.4f')} | "
                 f"{f(s['buy_net_excess'], '+.2%')} ({f(s['buy_net_t'], '.1f')}) | "
                 f"{f(s['avoid_excess'], '+.2%')} ({f(s['avoid_t'], '.1f')}) |")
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
            model = _cached_model(OUT / f"live_{universe}_{key}_{last.date()}_{_hash(data.close.tail(5))}.pkl",
                                  lambda hz=hz, panel=panel: F.fit_latest(panel, steps, hz, F.DAILY_FEATURES))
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
    out = []
    for (_, tk), b, u, q10, q50, q90 in zip(pr.index, pb, pu, pr["q10"], pr["q50"], pr["q90"]):
        base = skill.get("base_rate", 0.5)
        call, conf = F.make_call(b, skill["verdict"], base, bool(skill.get("avoid_proven")))
        out.append({"ticker": tk, "horizon": hz.key, "label": hz.label, "p_beat": b, "p_up": u,
                    "base": base, "q10": q10, "q50": q50, "q90": q90, "band": F.band(b, base),
                    "call": call,
                    "confidence": conf, "verdict": skill["verdict"],
                    "track": F.track_record(skill, b)})
    return out


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #

def _bench_name(uni) -> str:
    return {"NIFTYBEES.NS": "NIFTY"}.get(uni.benchmark, uni.benchmark)


def _verdict_text(s: dict) -> str:
    if s["verdict"] != "PROVEN" and s.get("avoid_proven"):
        return "AVOID calls only (losers are identifiable; winners do not pay for costs)"
    return {"PROVEN": "proven edge", "WEAK": "edge smaller than costs", "NONE": "no proven edge"}[s["verdict"]]


def predict_report(ticker: str, df: pd.DataFrame, meta: dict) -> str:
    uni = meta["universe"]
    bn = _bench_name(uni)
    d = df[df["ticker"] == ticker].set_index("horizon")
    L = [f"# {ticker}: forecasts by horizon", "",
         f"Daily data to {meta.get('daily_asof', '—')}"
         + (f"; hourly data to {meta['intraday_asof']}" if "intraday_asof" in meta else "") + ".",
         "", f"| Horizon | Call | Confidence | P(beat {bn}) | P(up) | Range vs {bn} (10-90%) | "
         "Horizon's record |", "|---|---|---|---|---|---|---|"]
    for key in ALL_KEYS:
        if key not in d.index:
            continue
        r = d.loc[key]
        L.append(f"| {r['label']} | **{r['call']}** | {r['confidence']} | {r['p_beat']:.0%} "
                 f"(normal {r['base']:.0%}) | "
                 f"{r['p_up']:.0%} | {r['q10']:+.1%} to {r['q90']:+.1%} | "
                 f"{_verdict_text(meta['skills'][key])} |")
    L += ["", "What the calls are based on:", ""]
    for key in ALL_KEYS:
        if key in d.index:
            r = d.loc[key]
            s = meta["skills"][key]
            L.append(f"* **{r['label']}**: {r['track']}. Horizon: {s['reason']}.")
    for n in meta["notes"]:
        L.append(f"* {n}")
    calls = d[d["call"].isin(["BUY", "AVOID"])]
    L += ["", "## Bottom line", ""]
    if calls.empty:
        L.append(f"No horizon gives a call for {ticker} today. Either the horizon has no proven edge, "
                 "or the model's probability is too close to 50% to act on.")
    else:
        for key, r in calls.iterrows():
            L.append(f"* {r['label']}: **{r['call']}** ({r['confidence']} confidence), "
                     f"P(beat {bn}) {r['p_beat']:.0%}; {r['track']}.")
    L += ["", "Probabilities are calibrated on this model's own out-of-sample history. They are "
          "estimates with real uncertainty, not guarantees, and this is not financial advice."]
    return "\n".join(L)


def picks_report(df: pd.DataFrame, meta: dict, top: int = 10) -> str:
    uni = meta["universe"]
    bn = _bench_name(uni)
    L = [f"# Picks by horizon ({len(df['ticker'].unique()) if not df.empty else 0} stocks)", "",
         f"Daily data to {meta.get('daily_asof', '—')}"
         + (f"; hourly data to {meta['intraday_asof']}" if "intraday_asof" in meta else "") + ".", ""]
    for key in ALL_KEYS:
        s = meta["skills"].get(key)
        if s is None:
            continue
        g = df[df["horizon"] == key].sort_values("p_beat", ascending=False)
        if g.empty:
            continue
        L += [f"## {s['label']}: {_verdict_text(s)}", ""]
        if s["verdict"] != "PROVEN" and not s.get("avoid_proven"):
            L += [f"No calls ({s['reason']}). Strongest leanings, for information only:", "",
                  f"* Most likely to beat {bn}: " + ", ".join(
                      f"{t} {p:.0%}" for t, p in zip(g['ticker'].head(5), g['p_beat'].head(5))),
                  "* Least likely: " + ", ".join(
                      f"{t} {p:.0%}" for t, p in zip(g['ticker'].tail(5)[::-1], g['p_beat'].tail(5)[::-1])),
                  ""]
            continue
        lists = [("AVOID", g[g["call"] == "AVOID"].sort_values("p_beat").head(top))]
        if s["verdict"] == "PROVEN":
            lists.insert(0, ("BUY", g[g["call"] == "BUY"].head(top)))
        else:
            L += [f"No BUY calls ({s['reason']}).", ""]
        for action, sub in lists:
            L += [f"**{action}** ({len(g[g['call'] == action])} stocks qualify)", ""]
            if sub.empty:
                L += ["None today.", ""]
                continue
            L += [f"Normally {s['base_rate']:.0%} of stocks beat {bn} over this horizon.", "",
                  f"| Stock | Confidence | P(beat {bn}) | P(up) | Range vs {bn} (10-90%) | Past calls like this |",
                  "|---|---|---|---|---|---|"]
            for _, r in sub.iterrows():
                L.append(f"| {r['ticker']} | {r['confidence']} | {r['p_beat']:.0%} | {r['p_up']:.0%} | "
                         f"{r['q10']:+.1%} to {r['q90']:+.1%} | {r['track']} |")
            L.append("")
    for n in meta["notes"]:
        L.append(f"* {n}")
    L += ["", "Calls come only from horizons whose out-of-sample test showed an edge after trading "
          "costs (`forecast-test`). Not financial advice."]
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
        skill = F.evaluate(oos, hz, _cost(hz, uni), cluster="session" if key == "intraday" else None)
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
