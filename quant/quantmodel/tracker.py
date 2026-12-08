"""Intraday prediction tracker: predict every 30 minutes, record, compare.

    python -m quantmodel track-train                 # morning: fit on recent sessions (up to yesterday)
    python -m quantmodel track-snapshot              # during the session: predict now and record
    python -m quantmodel track-report [--date D]     # after the close: predictions vs what happened
    python -m quantmodel track-replay --date D       # a past session, replayed snapshot by snapshot

At each snapshot (09:45, 10:15, ... 14:45 IST) and for every stock, the model
estimates:

* P(the stock beats NIFTY over the next 60 minutes);
* P(it beats NIFTY from now to the close).

Each prediction is written to a ledger with the price at that moment before
the outcome exists. After the close, the report measures:

* the rank correlation between predicted and actual moves (IC), per snapshot;
* how the top tenth did against the bottom tenth;
* hit rates;
* the same measures for a naive baseline (stocks up most since the open keep
  outperforming).

The model is trained only on sessions before the one it predicts. This
horizon has no proven edge (docs/FORECAST.md, docs/INTRADAY.md), so these are
predictions to track, not trade calls.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import intraday as I

OUT = Path(__file__).resolve().parent.parent / "output" / "tracker"
BARS = 75                                   # 5-minute bars in a full NSE session
SNAP_MIN = list(range(30, 331, 30))         # minutes after 09:15: 09:45 ... 14:45
SNAP_K = [m // 5 - 1 for m in SNAP_MIN]     # index of the last completed bar
TRAIN_SESSIONS = 120
MIN_TRAIN_ROWS = 5000
FEATURES = ["dso", "r30", "r5", "gap", "prev_day", "ret_5s", "rng", "pos", "vwap_dist", "relvol",
            "m_dso", "m_r30", "m_gap", "minute", "dow"]
RAW = {"m_dso", "m_r30", "m_gap", "minute", "dow"}     # same for every stock at a snapshot: not ranked


def _log(m: str) -> None:
    print(f"[tracker] {m}", file=sys.stderr, flush=True)


def _sessions(bars: dict) -> dict[pd.Timestamp, dict[str, np.ndarray]]:
    """Full sessions only: {day: {field: (75, n_tickers) array}}, plus the order of tickers."""
    c = bars["close"]
    sess = c.index.normalize()
    out = {}
    for day in sorted(set(sess)):
        m = sess == day
        if m.sum() != BARS:
            continue
        out[day] = {f: bars[f].loc[m].to_numpy(float) for f in I.FIELDS}
    return out


def _snapshot_frame(day, S, prev, tickers, k, cum_hist, prev2, close5, today_partial=False):
    """Features of every stock at completed bar k of session `day`."""
    o, h, lo, c, v = (S[f] for f in I.FIELDS)
    j = tickers.index(I.INDEX)
    with np.errstate(divide="ignore", invalid="ignore"):
        dso = c[k] / o[0] - 1
        r30 = c[k] / c[max(k - 6, 0)] - 1
        r5 = c[k] / c[k - 1] - 1 if k >= 1 else c[k] / o[0] - 1
        gap = o[0] / prev - 1
        hi, low = np.nanmax(h[:k + 1], axis=0), np.nanmin(lo[:k + 1], axis=0)
        rng = (hi - low) / c[k]
        pos = np.where(hi > low, (c[k] - low) / (hi - low), 0.5)
        tp = np.nancumsum((h + lo + c) / 3 * v, axis=0)[k]
        vv = np.nancumsum(v, axis=0)[k]
        vwap = np.where(vv > 0, tp / np.where(vv > 0, vv, 1), np.nan)
        vwap_dist = (c[k] - vwap) / c[k]
        relvol = vv / cum_hist[k] if cum_hist is not None else np.full(len(tickers), np.nan)
        prev_day = prev / prev2 - 1
        ret_5s = c[k] / close5 - 1
    f = pd.DataFrame({"dso": dso, "r30": r30, "r5": r5, "gap": gap, "prev_day": prev_day, "ret_5s": ret_5s,
                      "rng": rng, "pos": pos, "vwap_dist": vwap_dist, "relvol": relvol}, index=tickers)
    f["m_dso"], f["m_r30"], f["m_gap"] = dso[j], r30[j], gap[j]
    f["minute"], f["dow"] = (k + 1) * 5, day.dayofweek
    f["price"] = c[k]
    if not today_partial:
        end60 = min(k + 12, BARS - 1)
        with np.errstate(divide="ignore", invalid="ignore"):
            fwd60 = c[end60] / c[k] - 1 if k + 12 <= BARS - 1 else np.full(len(tickers), np.nan)
            fwdc = c[BARS - 1] / c[k] - 1
        f["ex60"], f["exc"] = fwd60 - fwd60[j], fwdc - fwdc[j]
    f = f.drop(index=I.INDEX)
    return f


def build(bars: dict, days: list | None = None, partial_day: pd.Timestamp | None = None,
          upto_k: int | None = None) -> pd.DataFrame:
    """Snapshot rows (day, minute, ticker) with features and, for complete
    sessions, labels. `partial_day`: the session in progress, up to bar `upto_k`."""
    tickers = list(bars["close"].columns)
    if I.INDEX not in tickers:
        raise SystemExit("NIFTY (^NSEI) bars are missing from the store.")
    full = _sessions(bars)
    order = sorted(full)
    cum = {d: np.nancumsum(full[d]["volume"], axis=0) for d in order}
    last_close = {d: full[d]["close"][-1] for d in order}
    rows = []
    targets = days if days is not None else order
    for d in targets:
        prior = [x for x in order if x < d]
        if len(prior) < 15:
            continue
        cum_hist = np.nanmean(np.stack([cum[x] for x in prior[-14:]]), axis=0)
        prev, prev2, close5 = last_close[prior[-1]], last_close[prior[-2]], last_close[prior[-5]]
        if d in full and (partial_day is None or d != partial_day):
            S, ks, partial = full[d], SNAP_K, False
        else:
            if partial_day is None or d != partial_day:
                continue
            m = bars["close"].index.normalize() == d
            S = {f: bars[f].loc[m].to_numpy(float) for f in I.FIELDS}
            ks, partial = [upto_k], True
        for k in ks:
            if k is None or k >= len(S["close"]):
                continue
            f = _snapshot_frame(d, S, prev, tickers, k, cum_hist, prev2, close5, partial)
            f.index.name = "ticker"
            f = f.reset_index()
            f.insert(0, "date", d)
            rows.append(f)
    if not rows:
        return pd.DataFrame()
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["price"]) & np.isfinite(out["dso"])]
    return out


def _design(df: pd.DataFrame) -> pd.DataFrame:
    X = df[FEATURES].copy()
    for c in FEATURES:
        if c not in RAW:
            X[c] = df.groupby(["date", "minute"])[c].rank(pct=True)
    return X


class TrackerModel:
    def fit(self, rows: pd.DataFrame) -> "TrackerModel":
        from sklearn.ensemble import HistGradientBoostingClassifier
        X = _design(rows)
        p = dict(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=200,
                 l2_regularization=1.0, random_state=7)
        self.m60 = HistGradientBoostingClassifier(**p).fit(X[rows["ex60"].notna()],
                                                          (rows.loc[rows["ex60"].notna(), "ex60"] > 0).astype(int))
        self.mc = HistGradientBoostingClassifier(**p).fit(X, (rows["exc"] > 0).astype(int))
        self.trained_through = str(pd.Timestamp(rows["date"].max()).date())
        self.n = len(rows)
        return self

    def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
        X = _design(rows)
        out = rows[["date", "minute", "ticker", "price", "dso"]].copy()
        out["p60"] = self.m60.predict_proba(X)[:, 1]
        out["pclose"] = self.mc.predict_proba(X)[:, 1]
        g = out.groupby(["date", "minute"])
        out["tier60"] = np.ceil(g["p60"].rank(pct=True) * 10).clip(1, 10).astype(int)
        out["tierclose"] = np.ceil(g["pclose"].rank(pct=True) * 10).clip(1, 10).astype(int)
        return out


def train(bars: dict, before: pd.Timestamp) -> TrackerModel:
    full = sorted(d for d in _sessions(bars) if d < before)
    days = full[-TRAIN_SESSIONS:]
    rows = build(bars, days).dropna(subset=["exc"])
    if len(rows) < MIN_TRAIN_ROWS:
        raise SystemExit(f"Not enough history to train ({len(rows)} rows).")
    m = TrackerModel().fit(rows)
    _log(f"trained on {len(days)} sessions to {m.trained_through} ({m.n:,} snapshot rows)")
    return m


def _model_for(bars: dict, day: pd.Timestamp) -> TrackerModel:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"model_{day.date()}.pkl"
    if path.exists():
        return pd.read_pickle(path)
    m = train(bars, day)
    tmp = path.with_suffix(".tmp")
    pd.to_pickle(m, tmp)
    os.replace(tmp, path)
    return m


def _ledger(day: pd.Timestamp) -> Path:
    return OUT / f"ledger_{day.date()}.csv"


def _append(pred: pd.DataFrame, day: pd.Timestamp, mode: str) -> None:
    led = _ledger(day)
    pred = pred.assign(recorded_at=str(pd.Timestamp.now("Asia/Kolkata").tz_localize(None).floor("s")), mode=mode)
    if led.exists():
        old = pd.read_csv(led, parse_dates=["date"])
        pred = pd.concat([old[~old["minute"].isin(pred["minute"].unique())], pred])
    tmp = led.with_suffix(".tmp")
    pred.to_csv(tmp, index=False)
    os.replace(tmp, led)


# --------------------------------------------------------------------------- #
# Comparison
# --------------------------------------------------------------------------- #

def _actuals(bars: dict, day: pd.Timestamp, minutes) -> pd.DataFrame:
    """What happened after each recorded snapshot: the stock's return minus
    NIFTY's over the next 60 minutes and to the close."""
    full = _sessions(bars)
    if day not in full:
        raise SystemExit(f"The session {day.date()} is not complete in the store yet.")
    c = full[day]["close"]
    tickers = list(bars["close"].columns)
    j = tickers.index(I.INDEX)
    out = []
    for m in sorted(set(int(x) for x in minutes)):
        k = m // 5 - 1
        if k < 0 or k >= BARS - 1:
            continue
        with np.errstate(divide="ignore", invalid="ignore"):
            fc = c[BARS - 1] / c[k] - 1
            f60 = c[k + 12] / c[k] - 1 if k + 12 <= BARS - 1 else np.full(len(tickers), np.nan)
        out.append(pd.DataFrame({"minute": m, "ticker": tickers, "exc": fc - fc[j], "ex60": f60 - f60[j]}))
    a = pd.concat(out)
    return a[a["ticker"] != I.INDEX]


def _ic(a, b) -> float:
    ok = np.isfinite(a) & np.isfinite(b)
    return float(pd.Series(a[ok]).rank().corr(pd.Series(b[ok]).rank())) if ok.sum() > 10 else np.nan


def _how(g: pd.DataFrame, t: pd.Timestamp) -> str:
    """'live' if the prediction was recorded within 10 minutes of its snapshot
    time (before the outcome), otherwise 'replay' (computed later from bars
    up to the snapshot only)."""
    rec = pd.to_datetime(g["recorded_at"]).iloc[0] if "recorded_at" in g else None
    if rec is None or pd.isna(rec):
        return "replay"
    snap = rec.normalize() + pd.Timedelta(hours=t.hour, minutes=t.minute)
    return "live" if rec <= snap + pd.Timedelta(minutes=10) else "replay"


def compare(pred: pd.DataFrame, act: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = pred.merge(act[["minute", "ticker", "ex60", "exc"]], on=["minute", "ticker"], how="left")
    per = []
    for minute, g in m.groupby("minute"):
        t = pd.Timestamp("2000-01-01 09:15") + pd.Timedelta(minutes=int(minute))
        r = {"snapshot": f"{t:%H:%M}", "how": _how(g, t)}
        for hz, pcol, ycol, tcol in (("60 min", "p60", "ex60", "tier60"), ("to close", "pclose", "exc", "tierclose")):
            y = g[ycol].to_numpy(float)
            if not np.isfinite(y).any():
                continue
            top, bot = g[g[tcol] == 10][ycol], g[g[tcol] == 1][ycol]
            base = g["dso"].rank(pct=True)
            btop, bbot = g[base >= 0.9][ycol], g[base <= 0.1][ycol]
            r[f"{hz}|IC"] = _ic(g[pcol].to_numpy(float), y)
            r[f"{hz}|top"] = float(top.mean())
            r[f"{hz}|bottom"] = float(bot.mean())
            r[f"{hz}|top beat NIFTY"] = float((top > 0).mean())
            r[f"{hz}|baseline IC"] = _ic(g["dso"].to_numpy(float), y)
            r[f"{hz}|baseline top-bottom"] = float(btop.mean() - bbot.mean())
        per.append(r)
    return pd.DataFrame(per), m


def report(day: pd.Timestamp, pred: pd.DataFrame, act: pd.DataFrame, title_note: str = "") -> str:
    per, m = compare(pred, act)
    L = [f"# Intraday predictions vs what happened, {day.date()}", "",
         title_note or ("'Live' rows were recorded at the snapshot time, before the outcome existed. 'Replay' rows "
                        "were computed later, but from bars up to the snapshot only and a model trained only on "
                        "earlier sessions."), "",
         f"{pred['ticker'].nunique()} stocks, {pred['minute'].nunique()} snapshots. 'vs NIFTY' = the stock's return "
         "minus NIFTY's over the same span. IC = rank correlation between predicted probability and actual move "
         "(0 = no skill). Baseline = 'the stocks up most since the open keep outperforming'.", ""]
    for hz in ("60 min", "to close"):
        cols = [c for c in per.columns if c.startswith(hz + "|")]
        if not cols:
            continue
        L += [f"## Horizon: {hz}", "",
              "| Snapshot | How | IC | Top tier vs NIFTY | Bottom tier vs NIFTY | Top minus bottom | Top tier beat NIFTY | "
              "Baseline IC | Baseline top minus bottom |", "|---|---|---|---|---|---|---|---|---|"]
        for _, r in per.iterrows():
            if pd.isna(r.get(f"{hz}|IC")):
                continue
            L.append(f"| {r['snapshot']} | {r['how']} | {r[f'{hz}|IC']:+.2f} | {r[f'{hz}|top']:+.2%} | {r[f'{hz}|bottom']:+.2%} | "
                     f"{r[f'{hz}|top'] - r[f'{hz}|bottom']:+.2%} | {r[f'{hz}|top beat NIFTY']:.0%} | "
                     f"{r[f'{hz}|baseline IC']:+.2f} | {r[f'{hz}|baseline top-bottom']:+.2%} |")
        v = per.dropna(subset=[f"{hz}|IC"])
        spread = (v[f"{hz}|top"] - v[f"{hz}|bottom"])
        L += ["", f"**Day:** average IC {v[f'{hz}|IC'].mean():+.3f} (baseline {v[f'{hz}|baseline IC'].mean():+.3f}); "
                  f"top tier minus bottom tier {spread.mean():+.2%} on average, positive at "
                  f"{(spread > 0).sum()} of {len(spread)} snapshots; top-tier stocks beat NIFTY "
                  f"{v[f'{hz}|top beat NIFTY'].mean():.0%} of the time.", ""]
    L += ["## Top and bottom picks at each snapshot (to the close)", "",
          "| Snapshot | How | Top 3 predicted (actual vs NIFTY) | Bottom 3 predicted (actual vs NIFTY) |",
          "|---|---|---|---|"]
    for minute, g in m.groupby("minute"):
        t = pd.Timestamp("2000-01-01 09:15") + pd.Timedelta(minutes=int(minute))
        g = g.sort_values("pclose", ascending=False)
        fmt = lambda s: ", ".join(f"{r.ticker.replace('.NS', '')} {r.exc:+.1%}" for r in s.itertuples())  # noqa: E731
        L.append(f"| {t:%H:%M} | {_how(g, t)} | {fmt(g.head(3))} | {fmt(g.tail(3).iloc[::-1])} |")
    L += ["", "One session is a tiny sample: judge the model on many days (`track-report --all`). "
              "Tracking only; not trade calls."]
    return "\n".join(L)


def report_all() -> str:
    days = sorted(OUT.glob("compare_*.csv"))
    if not days:
        return "No compared sessions yet."
    per = pd.concat([pd.read_csv(p).assign(day=p.stem.split("_", 1)[1]) for p in days])
    L = ["# Intraday tracker: all sessions so far", "", "| Session | 60-min IC | 60-min top minus bottom | "
         "To-close IC | To-close top minus bottom | Baseline to-close IC |", "|---|---|---|---|---|---|"]
    for day, g in per.groupby("day"):
        L.append(f"| {day} | {g['60 min|IC'].mean():+.3f} | {(g['60 min|top'] - g['60 min|bottom']).mean():+.2%} | "
                 f"{g['to close|IC'].mean():+.3f} | {(g['to close|top'] - g['to close|bottom']).mean():+.2%} | "
                 f"{g['to close|baseline IC'].mean():+.3f} |")
    L += ["", f"Across {per['day'].nunique()} sessions: average to-close IC {per['to close|IC'].mean():+.3f}, "
              f"60-min IC {per['60 min|IC'].mean():+.3f}."]
    return "\n".join(L)


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #

def _live_bars(source: str) -> dict:
    if source == "upstox":
        from .upstox import today_bars
    elif source == "fyers":
        from .fyers import today_bars
    else:
        return I.collect()
    live = today_bars(I.universe() + [I.INDEX])
    if live["close"].empty:
        raise SystemExit("No bars today: the market is closed.")
    return I.merge_into_store(live)


def cmd_train(args) -> None:
    bars = I.load_store()
    today = pd.Timestamp.now("Asia/Kolkata").tz_localize(None).normalize()
    _model_for(bars, today)


def cmd_snapshot(args) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    bars = _live_bars(args.source)
    now = pd.Timestamp.now("Asia/Kolkata").tz_localize(None)
    today = now.normalize()
    idx = bars["close"].index[bars["close"].index.normalize() == today]
    if len(idx) == 0:
        print("No bars today: the market is closed.")
        return
    done = idx[idx + pd.Timedelta(minutes=5) <= now]           # completed bars only
    k = len(done) - 1
    if k < 5:
        print("Too early: the first snapshot is at 09:45.")
        return
    rows = build(bars, [today], partial_day=today, upto_k=k)
    model = _model_for(bars, today)
    pred = model.predict(rows)
    _append(pred, today, "live")
    t = done[-1] + pd.Timedelta(minutes=5)
    print(f"# Snapshot {t:%H:%M} IST ({len(pred)} stocks; model trained to {model.trained_through})\n")
    top = pred.sort_values("pclose", ascending=False)
    fmt = lambda s: ", ".join(f"{r.ticker.replace('.NS', '')} ({r.pclose:.0%})" for r in s.itertuples())  # noqa: E731
    print(f"Most likely to beat NIFTY by the close: {fmt(top.head(5))}")
    print(f"Least likely: {fmt(top.tail(5).iloc[::-1])}")
    top60 = pred.sort_values("p60", ascending=False)
    print(f"Next 60 minutes, most likely: {', '.join(r.ticker.replace('.NS', '') for r in top60.head(5).itertuples())}")
    print(f"\nRecorded to {_ledger(today)}. Tracking only; not trade calls.")


def _report_day(day: pd.Timestamp, bars: dict, note: str = "") -> str:
    led = _ledger(day)
    if not led.exists():
        raise SystemExit(f"No predictions recorded for {day.date()}.")
    pred = pd.read_csv(led, parse_dates=["date"])
    act = _actuals(bars, day, pred["minute"].unique())
    text = report(day, pred, act, note)
    per, merged = compare(pred, act)
    per.to_csv(OUT / f"compare_{day.date()}.csv", index=False)
    rec = merged.assign(snapshot=[f"{pd.Timestamp('2000-01-01 09:15') + pd.Timedelta(minutes=int(m)):%H:%M}"
                                  for m in merged["minute"]],
                        right_to_close=np.where(merged["exc"].notna(),
                                                (merged["pclose"] >= 0.5) == (merged["exc"] > 0), np.nan))
    rec[["snapshot", "ticker", "price", "pclose", "tierclose", "exc", "right_to_close", "p60", "ex60"]].to_csv(
        OUT / f"record_{day.date()}.csv", index=False)
    (OUT / f"report_{day.date()}.md").write_text(text)
    return text


def cmd_report(args) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if args.all:
        text = report_all()
        (OUT / "report_all.md").write_text(text)
        print(text)
        return
    day = pd.Timestamp(args.date) if args.date else pd.Timestamp.now("Asia/Kolkata").tz_localize(None).normalize()
    bars = _live_bars(args.source) if args.source and not args.date else I.load_store()
    print(_report_day(day, bars))


def cmd_replay(args) -> None:
    """Predict a past session snapshot by snapshot (model trained only on
    earlier sessions, features only from bars up to each snapshot), then compare."""
    OUT.mkdir(parents=True, exist_ok=True)
    day = pd.Timestamp(args.date)
    bars = I.load_store()
    model = train(bars, day)
    rows = build(bars, [day])
    if rows.empty:
        raise SystemExit(f"{day.date()} is not a complete session in the store.")
    pred = model.predict(rows.drop(columns=["ex60", "exc"]))
    _append(pred, day, "replay")
    note = (f"**Replay:** made after the close, but each prediction uses only bars up to its snapshot and a model "
            f"trained only on sessions before {day.date()} (through {model.trained_through}).")
    print(_report_day(day, bars, note))


def add_commands(sub) -> None:
    t = sub.add_parser("track-train", help="fit the intraday tracker on recent sessions (morning)")
    t.set_defaults(func=cmd_train)
    s = sub.add_parser("track-snapshot", help="predict now (60 min and to the close) and record it")
    s.add_argument("--source", choices=["upstox", "fyers", "yahoo"], default="upstox")
    s.set_defaults(func=cmd_snapshot)
    r = sub.add_parser("track-report", help="recorded predictions vs what happened")
    r.add_argument("--date", default=None)
    r.add_argument("--source", choices=["upstox", "fyers", "yahoo"], default="upstox")
    r.add_argument("--all", action="store_true", help="summary across every compared session")
    r.set_defaults(func=cmd_report)
    p = sub.add_parser("track-replay", help="replay a past session snapshot by snapshot, then compare")
    p.add_argument("--date", required=True)
    p.set_defaults(func=cmd_replay)
