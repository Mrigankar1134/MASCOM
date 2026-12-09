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
TRAIN_SESSIONS = 500            # about two years; tested against 120 (docs/ROBUSTNESS.md)
TRAIN_HALF_LIFE = 120.0         # sessions: recent days count more
MIN_TRAIN_ROWS = 5000
FEATURES = ["dso", "r30", "r5", "gap", "prev_day", "ret_5s", "rng", "pos", "vwap_dist", "relvol",
            "m_dso", "m_r30", "m_gap", "minute", "dow"]
RAW = {"m_dso", "m_r30", "m_gap", "minute", "dow"}     # same for every stock at a snapshot: not ranked
# Sector-relative set: stock moves against its own sector's equal-weight move instead of
# NIFTY-level inputs, plus a VWAP x volume conviction term ((close - VWAP) / ATR14 x log RVOL).
SECTOR_FEATURES = ["dso", "r30", "r5", "gap", "prev_day", "ret_5s", "rng", "pos", "vwap_dist", "relvol",
                   "sec_dso", "sec_r30", "conv"]
_SECTORS: dict | None = None


def _sector_of() -> dict:
    global _SECTORS
    if _SECTORS is None:
        from .universes import get_universe
        _SECTORS = dict(get_universe("india_wide").sectors)
    return _SECTORS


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


def _snapshot_frame(day, S, prev, tickers, k, cum_hist, prev2, close5, today_partial=False, atr=None):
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
    sec = pd.Series([_sector_of().get(t, "Other") for t in tickers], index=tickers)
    stocks = f.index != I.INDEX
    for col, src in (("sec_dso", "dso"), ("sec_r30", "r30")):
        med = f.loc[stocks, src].groupby(sec[stocks]).transform("mean")
        f[col] = (f[src] - med.reindex(f.index)).astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        a = atr if atr is not None else np.full(len(tickers), np.nan)
        f["conv"] = (vwap_dist / a) * np.log(np.clip(relvol, 1e-3, None))
        f["atr_pct"] = a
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
          upto_k: int | None = None, full: dict | None = None) -> pd.DataFrame:
    """Snapshot rows (day, minute, ticker) with features and, for complete
    sessions, labels. `partial_day`: the session in progress, up to bar `upto_k`."""
    tickers = list(bars["close"].columns)
    if I.INDEX not in tickers:
        raise SystemExit("NIFTY (^NSEI) bars are missing from the store.")
    full = full if full is not None else _sessions(bars)
    order = sorted(full)
    cum = {d: np.nancumsum(full[d]["volume"], axis=0) for d in order}
    last_close = {d: full[d]["close"][-1] for d in order}
    with np.errstate(divide="ignore", invalid="ignore"):
        drange = {d: (np.nanmax(full[d]["high"], axis=0) - np.nanmin(full[d]["low"], axis=0)) / full[d]["close"][-1]
                  for d in order}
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
            with np.errstate(invalid="ignore"):
                atr = np.nanmean(np.stack([drange[x] for x in prior[-14:]]), axis=0)
            f = _snapshot_frame(d, S, prev, tickers, k, cum_hist, prev2, close5, partial, atr=atr)
            f.index.name = "ticker"
            f = f.reset_index()
            f.insert(0, "date", d)
            rows.append(f)
    if not rows:
        return pd.DataFrame()
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["price"]) & np.isfinite(out["dso"])]
    return out


def _design(df: pd.DataFrame, features: list[str] | None = None) -> pd.DataFrame:
    features = features or FEATURES
    X = df[features].copy()
    for c in features:
        if c not in RAW:
            X[c] = df.groupby(["date", "minute"])[c].rank(pct=True)
    return X


def center_logits(df: pd.DataFrame, col: str, base_rate: float = 0.5, eps: float = 1e-4) -> pd.Series:
    """Probabilities re-centred per snapshot (date, minute) in logit space."""
    p = df[col].clip(eps, 1 - eps)
    lg = np.log(p / (1 - p))
    lg = lg - lg.groupby([df["date"], df["minute"]]).transform("mean") + np.log(base_rate / (1 - base_rate))
    return 1 / (1 + np.exp(-lg))


TRADABLE_LAST = 15 * 60 + 0      # entries after 15:00 can't be held to the close under MIS square-off


def _snap_time(minute: int) -> str:
    return f"{pd.Timestamp('2000-01-01 09:15') + pd.Timedelta(minutes=int(minute)):%H:%M}"


class TrackerModel:
    def __init__(self, features: list[str] | None = None, half_life: float | None = None):
        self.features = list(features or FEATURES)
        self.half_life = half_life

    def fit(self, rows: pd.DataFrame) -> "TrackerModel":
        from sklearn.ensemble import HistGradientBoostingClassifier
        X = _design(rows, self.features)
        p = dict(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=200,
                 l2_regularization=1.0, random_state=7)
        w = None
        if self.half_life:                      # exponential time decay: recent sessions count more
            d = pd.to_datetime(rows["date"])
            age = d.rank(method="dense", ascending=False) - 1
            w = np.power(0.5, age.to_numpy() / self.half_life)
        has60 = rows["ex60"].notna().to_numpy()
        self.m60 = HistGradientBoostingClassifier(**p).fit(
            X[has60], (rows.loc[has60, "ex60"] > 0).astype(int), sample_weight=None if w is None else w[has60])
        self.mc = HistGradientBoostingClassifier(**p).fit(X, (rows["exc"] > 0).astype(int), sample_weight=w)
        self.trained_through = str(pd.Timestamp(rows["date"].max()).date())
        self.n = len(rows)
        return self

    def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
        X = _design(rows, getattr(self, "features", None))
        out = rows[["date", "minute", "ticker", "price", "dso", "relvol", "m_dso"]].copy()
        out["p60"] = self.m60.predict_proba(X)[:, 1]
        out["pclose"] = self.mc.predict_proba(X)[:, 1]
        # Market-level and time-of-day inputs move every stock's probability together
        # (in the afternoon the whole cross-section can sit below 0.50). The question is
        # relative, so centre each snapshot in logit space: ranks are unchanged and the
        # snapshot's mean probability sits at 0.50.
        for c in ("p60", "pclose"):
            out[f"{c}_c"] = center_logits(out, c)
        g = out.groupby(["date", "minute"])
        out["tier60"] = np.ceil(g["p60"].rank(pct=True) * 10).clip(1, 10).astype(int)
        out["tierclose"] = np.ceil(g["pclose"].rank(pct=True) * 10).clip(1, 10).astype(int)
        return out


def train(bars: dict, before: pd.Timestamp, full: dict | None = None, sessions: int = TRAIN_SESSIONS,
          half_life: float | None = TRAIN_HALF_LIFE, features: list[str] | None = None) -> TrackerModel:
    full = full if full is not None else _sessions(bars)
    days = sorted(d for d in full if d < before)[-sessions:]
    features = features or SECTOR_FEATURES          # adopted 8 Dec 2026 (docs/ROBUSTNESS.md)
    rows = build(bars, days, full=full).dropna(subset=["exc"])
    if len(rows) < MIN_TRAIN_ROWS:
        raise SystemExit(f"Not enough history to train ({len(rows)} rows).")
    m = TrackerModel(features, half_life).fit(rows)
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


def records(merged: pd.DataFrame) -> pd.DataFrame:
    """Per-stock prediction records with outcomes and scoring that does not
    depend on the snapshot's probability level:
    * right_vs_nifty: centred P(beat NIFTY) >= 0.5 agrees with the actual sign;
    * right_tier: a top-two-tier stock beat the snapshot's average stock, or a
      bottom-two-tier stock lagged it (middle tiers: no call)."""
    m = merged.copy()
    if "pclose_c" not in m:
        m["pclose_c"] = center_logits(m, "pclose")
    m["snapshot"] = [_snap_time(x) for x in m["minute"]]
    m["tradable"] = m["minute"] + 9 * 60 + 15 <= TRADABLE_LAST
    m["vs_avg"] = m["exc"] - m.groupby(["date", "minute"])["exc"].transform("mean")
    ok = m["exc"].notna()
    m["right_vs_nifty"] = np.where(ok, (m["pclose_c"] >= 0.5) == (m["exc"] > 0), np.nan)
    m["right_tier"] = np.where(ok & (m["tierclose"] >= 9), m["vs_avg"] > 0,
                               np.where(ok & (m["tierclose"] <= 2), m["vs_avg"] < 0, np.nan))
    cols = ["date", "snapshot", "minute", "tradable", "ticker", "price", "pclose", "pclose_c", "tierclose",
            "exc", "vs_avg", "right_vs_nifty", "right_tier", "p60", "ex60", "dso", "relvol", "m_dso"]
    return m[[c for c in cols if c in m]]


RVOL_BINS = [0, 1.0, 1.5, 2.5, np.inf]
RVOL_LABELS = ["quiet (<1.0x)", "normal (1.0-1.5x)", "active (1.5-2.5x)", "in play (>2.5x)"]


def _snap_stats(g: pd.DataFrame, ret: str = "exc", prob: str = "pclose") -> pd.Series:
    g = g.dropna(subset=[ret])
    if len(g) < 20:
        return pd.Series({"ic": np.nan, "base_ic": np.nan, "top_minus_bottom": np.nan,
                          "m_dso": g["m_dso"].iloc[0] if len(g) else np.nan})
    ic = g[prob].rank().corr(g[ret].rank())
    base = g["dso"].rank().corr(g[ret].rank())
    q = g[prob].rank(pct=True)
    tmb = g.loc[q > 0.8, ret].mean() - g.loc[q <= 0.2, ret].mean()
    return pd.Series({"ic": ic, "base_ic": base, "top_minus_bottom": tmb, "m_dso": g["m_dso"].iloc[0]})


def multi_day(rec: pd.DataFrame, cost: float = 0.0015) -> dict[str, pd.DataFrame]:
    """Across sessions, tradable snapshots only (09:45-15:00):
    * summary: one observation per day, so the t-statistics carry no
      intraday-overlap inflation;
    * by_time: average per snapshot time;
    * by_regime_ex_post: days where the momentum baseline worked ('trend') or
      failed ('reversal'); diagnostic only, as it uses the outcome;
    * by_regime_ex_ante: NIFTY's move since the open at the snapshot (up, flat,
      down), which a live gate could use;
    * by_rvol: the same within same-time relative-volume buckets."""
    t = rec[rec["tradable"].astype(bool)].copy()
    for c in ("relvol", "m_dso", "dso"):
        if c not in t:
            t[c] = np.nan
    snap = t.groupby(["date", "snapshot"]).apply(_snap_stats).reset_index()
    snap["ic_vs_base"] = snap["ic"] - snap["base_ic"]
    snap["regime_ex_post"] = np.where(snap["base_ic"] > 0, "trend (momentum worked)", "reversal (momentum failed)")
    snap["regime_ex_ante"] = pd.cut(snap["m_dso"], [-np.inf, -0.003, 0.003, np.inf],
                                    labels=["NIFTY down > 0.3%", "NIFTY flat", "NIFTY up > 0.3%"])
    daily = snap.groupby("date")[["ic", "base_ic", "top_minus_bottom"]].mean()
    n = len(daily)
    summary = pd.DataFrame({"mean": daily.mean(), "t (one obs per day)": daily.mean() / (daily.std(ddof=1) / np.sqrt(n)),
                            "share of days > 0": (daily > 0).mean(), "days": n})
    cols = ["ic", "base_ic", "ic_vs_base", "top_minus_bottom"]
    by_time = snap.groupby("snapshot")[cols].mean()
    reg_post = snap.groupby("regime_ex_post")[cols].mean().assign(snapshots=snap.groupby("regime_ex_post").size())
    reg_ante = snap.groupby("regime_ex_ante", observed=True)[cols].mean().assign(
        snapshots=snap.groupby("regime_ex_ante", observed=True).size())
    t["rvol_bucket"] = pd.cut(t["relvol"], RVOL_BINS, labels=RVOL_LABELS)
    rv = []
    for b, g in t.groupby("rvol_bucket", observed=True):
        s_ = g.groupby(["date", "snapshot"]).apply(_snap_stats)
        rv.append({"bucket": b, "rows": len(g), "ic": s_["ic"].mean(), "top_minus_bottom": s_["top_minus_bottom"].mean(),
                   "clears cost floor": bool(s_["top_minus_bottom"].mean() > cost)})
    by_rvol = pd.DataFrame(rv).set_index("bucket") if rv else pd.DataFrame()
    return {"summary": summary, "by_time": by_time, "by_regime_ex_post": reg_post,
            "by_regime_ex_ante": reg_ante, "by_rvol": by_rvol}


def _md_table(df: pd.DataFrame, pct_cols=("top_minus_bottom",), digits=3) -> list[str]:
    cols = list(df.columns)
    L = ["| " + " | ".join([df.index.name or ""] + [str(c) for c in cols]) + " |",
         "|" + "---|" * (len(cols) + 1)]
    for idx, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (bool, np.bool_)):
                cells.append("yes" if v else "no")
            elif isinstance(v, (int, np.integer)):
                cells.append(f"{v:,}")
            elif isinstance(v, (float, np.floating)):
                cells.append("—" if not np.isfinite(v) else (f"{v:+.2%}" if c in pct_cols else f"{v:+.{digits}f}"))
            else:
                cells.append(str(v))
        L.append(f"| {idx} | " + " | ".join(cells) + " |")
    return L


def multi_day_report(rec: pd.DataFrame, title: str, cost: float = 0.0015) -> str:
    r = multi_day(rec, cost)
    s = r["summary"].copy()
    s.index.name = "measure (to close)"
    L = [f"# {title}", "",
         f"{rec['date'].nunique()} sessions, tradable snapshots only (09:45-15:00; later entries cannot be held "
         "to the close under intraday square-off). Top minus bottom = top fifth minus bottom fifth by the model's "
         "score, return vs NIFTY to the close. Baseline = 'up most since the open keeps outperforming'. "
         f"Intraday cost floor: about {cost:.2%} per round trip.", "",
         "## Summary (one observation per day)", "",
         *_md_table(s.drop(columns=["days"]), pct_cols=()), "",
         f"Days: {int(s['days'].iloc[0])}. In this table 'top_minus_bottom' is in fractions (0.001 = 0.10%).", "",
         "## By time of day", "", *_md_table(r["by_time"]), "",
         "## By day type, after the fact (diagnostic: uses the outcome)", "", *_md_table(r["by_regime_ex_post"]), "",
         "## By NIFTY's move since the open at the snapshot (usable live)", "", *_md_table(r["by_regime_ex_ante"]), "",
         "## By relative volume at the snapshot (stocks in play)", "", *_md_table(r["by_rvol"]), ""]
    return "\n".join(L)


def backtest(bars: dict, sessions: int = 250, refit_every: int = 21, train_sessions: int = TRAIN_SESSIONS,
             half_life: float | None = None, features: list[str] | None = None) -> pd.DataFrame:
    """Walk-forward replay of the last `sessions` sessions: each predicted by a
    model trained only on the TRAIN_SESSIONS sessions before its refit date,
    with features from bars up to each snapshot only."""
    idx = bars["close"].index
    days_all = sorted(set(idx.normalize()))
    keep = days_all[-(sessions + train_sessions + 25):]
    m = idx.normalize().isin(keep)
    bars = {f: v.loc[m] for f, v in bars.items()}
    full = _sessions(bars)
    test_days = sorted(full)[-sessions:]
    model, out = None, []
    for i, d in enumerate(test_days):
        if model is None or i % refit_every == 0:
            model = train(bars, d, full, train_sessions, half_life, features)
        rows = build(bars, [d], full=full)
        if rows.empty:
            continue
        pred = model.predict(rows.drop(columns=["ex60", "exc"]))
        merged = pred.merge(rows[["minute", "ticker", "ex60", "exc"]], on=["minute", "ticker"], how="left")
        out.append(records(merged))
        if i % 25 == 0:
            _log(f"backtest {i + 1}/{len(test_days)} {d.date()}")
    return pd.concat(out, ignore_index=True)


def report_all() -> str:
    files = sorted(OUT.glob("record_*.csv"))
    if not files:
        return "No compared sessions yet."
    rec = pd.concat([pd.read_csv(f, parse_dates=["date"]) for f in files])
    return multi_day_report(rec, "Intraday tracker: all live and replayed sessions")


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #

def completed_only(live: dict, now: pd.Timestamp, minutes: int = 5) -> dict:
    """Drop any bar that has not finished by `now` (a 09:46 run sees the 09:45 bar half-formed),
    so no partial bar reaches features, labels or the bar store."""
    keep = live["close"].index + pd.Timedelta(minutes=minutes) <= now
    return {f: v.loc[keep] for f, v in live.items()}


def _live_bars(source: str) -> dict:
    if source in ("combined", "auto"):
        from . import livefeed
        fetch = livefeed.today_bars if source == "combined" else livefeed.today_bars_auto
        live, stats = fetch(I.universe() + [I.INDEX])
        live = completed_only(live, pd.Timestamp.now("Asia/Kolkata").tz_localize(None))
        msg = livefeed.describe(stats)
        print(msg + "\n")
        _log_sources(stats)
        if live["close"].empty:
            raise SystemExit("No bars today: the market is closed.")
        return I.adjust_corporate_actions(I.merge_into_store(live))
    if source == "upstox":
        from .upstox import today_bars
    elif source == "fyers":
        from .fyers import today_bars
    else:
        return I.collect()
    live = completed_only(today_bars(I.universe() + [I.INDEX]), pd.Timestamp.now("Asia/Kolkata").tz_localize(None))
    if live["close"].empty:
        raise SystemExit("No bars today: the market is closed.")
    return I.adjust_corporate_actions(I.merge_into_store(live))


def _log_sources(stats: dict) -> None:
    now = pd.Timestamp.now("Asia/Kolkata").tz_localize(None)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"sources_{now.date()}.csv"
    row = pd.DataFrame([{"time": now.strftime("%H:%M:%S"), **stats}])
    row.to_csv(path, mode="a", header=not path.exists(), index=False)


def cmd_train(args) -> None:
    bars = I.adjust_corporate_actions(I.load_store())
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
    pred["has_filing"] = pred["ticker"].map(_filings_today(today, now, set(pred["ticker"]))).fillna(False)
    _append(pred, today, "live")
    t = done[-1] + pd.Timedelta(minutes=5)
    print(f"# Snapshot {t:%H:%M} IST ({len(pred)} stocks; model trained to {model.trained_through})\n")
    top = pred.sort_values("pclose", ascending=False)
    fmt = lambda s: ", ".join(f"{r.ticker.replace('.NS', '')} ({r.pclose:.0%})" for r in s.itertuples())  # noqa: E731
    print(f"Most likely to beat NIFTY by the close: {fmt(top.head(5))}")
    print(f"Least likely: {fmt(top.tail(5).iloc[::-1])}")
    top60 = pred.sort_values("p60", ascending=False)
    print(f"Next 60 minutes, most likely: {', '.join(r.ticker.replace('.NS', '') for r in top60.head(5).itertuples())}")
    _plan_timing(pred, rows)
    print(f"\nRecorded to {_ledger(today)}. Tracking only; not trade calls.")


def timing_advice(gap_atr, k_atr, tier, price, gap, dso, atr) -> str:
    """Buy timing for a pending plan order.

    * Gapped up more than 1.5 ATR at the open (often a fresh catalyst that can trend all day):
      do not wait blindly; place a capped limit at the previous close + 0.5 ATR, which fills only
      if the gap fades.
    * Rallied intraday to more than 1.5 ATR above VWAP with a weak intraday rank: wait for the
      afternoon; with a strong rank, buy half now and half later.
    """
    if np.isfinite(gap_atr) and gap_atr > 1.5 and np.isfinite(price):
        prev = price / ((1 + dso) * (1 + gap))
        return f"gap-up: limit at ₹{prev * (1 + 0.5 * atr):,.2f} (previous close + 0.5 ATR), fills only if the gap fades"
    if np.isfinite(k_atr) and k_atr > 1.5:
        return ("wait for the afternoon: extended above VWAP with a weak intraday rank" if (tier or 10) <= 5
                else "extended but strong: buy half now, half later")
    return "fine to buy"


def sell_timing_advice(k_atr, tier) -> str:
    """Timing for a pending plan sale (the mirror of `timing_advice`):
    * weak intraday rank (to-close tier 1-2) or popped more than 1 ATR above VWAP: sell this morning;
    * strong intraday rank (tier 8-10): let the move run, sell in the afternoon (13:46-14:46);
    * otherwise: fine to sell now."""
    if (tier or 5) <= 2 or (np.isfinite(k_atr) and k_atr > 1.0):
        return "sell this morning: weak intraday rank or stretched above VWAP"
    if (tier or 5) >= 8:
        return "strong intraday: sell in the afternoon (13:46-14:46)"
    return "fine to sell"


def _filings_today(day: pd.Timestamp, now: pd.Timestamp, tickers: set) -> pd.Series:
    """Per stock: a material NSE filing (not routine) that can act on this session and was
    published before now, so news-driven moves can be separated from the rest."""
    try:
        from .news import ledger
        led = ledger()
        led = led[(pd.to_datetime(led["session"]) == day) & (pd.to_datetime(led["published_at_ist"]) <= now)
                  & ~led["event_class"].isin(["ROUTINE", "OTHER"])]
        hit = set(led["ticker"])
    except Exception:                      # noqa: BLE001
        hit = set()
    return pd.Series([t in hit for t in sorted(tickers)], index=sorted(tickers))


def _plan_timing(pred: pd.DataFrame, rows: pd.DataFrame) -> None:
    """Execution timing for the 3-month plan's pending buys: is the stock stretched today?"""
    import json
    path = OUT.parent / "upgrades" / "plan_latest.json"
    if not path.exists():
        return
    orders = [o for o in json.loads(path.read_text()).get("orders", [])
              if o.get("action") in ("BUY", "ADD", "SELL", "TRIM")]
    if not orders:
        return
    p = pred.set_index("ticker")
    v = rows.set_index("ticker")
    lines, recs = [], []
    for o in orders:
        t = o["ticker"]
        if t not in p.index:
            continue
        g = lambda c: float(v.loc[t, c]) if c in v and t in v.index else np.nan  # noqa: E731
        stretch, atr, gap, dso, price = g("vwap_dist"), g("atr_pct"), g("gap"), g("dso"), g("price")
        ok = np.isfinite(atr) and atr > 0
        k_atr = stretch / atr if ok and np.isfinite(stretch) else np.nan
        gap_atr = gap / atr if ok and np.isfinite(gap) else np.nan
        tier = int(np.ceil(p["pclose_c"].rank(pct=True)[t] * 10)) if "pclose_c" in p else None
        if o["action"] in ("SELL", "TRIM"):
            advice = sell_timing_advice(k_atr, tier)
        else:
            advice = timing_advice(gap_atr, k_atr, tier, price, gap, dso, atr)
        lines.append(f"{o['action']} {t.replace('.NS', '')} (to-close tier {tier}, gap {gap_atr:+.1f} ATR, "
                     f"{k_atr:+.1f} ATR vs VWAP: {advice})")
        recs.append({"ticker": t, "action": o["action"], "advice": advice,
                     "gap_atr": None if not np.isfinite(gap_atr) else round(gap_atr, 2),
                     "vwap_atr": None if not np.isfinite(k_atr) else round(k_atr, 2), "tier": tier})
    if lines:
        print("\nPlan orders, timing check: " + "; ".join(lines))
        try:                                   # the website shows the latest advice next to each order
            stamp = pd.Timestamp.now("Asia/Kolkata").strftime("%Y-%m-%d %H:%M")
            (OUT / "plan_timing_latest.json").write_text(json.dumps({"at": stamp, "orders": recs}, indent=1))
        except OSError:
            pass


def _report_day(day: pd.Timestamp, bars: dict, note: str = "") -> str:
    led = _ledger(day)
    if not led.exists():
        raise SystemExit(f"No predictions recorded for {day.date()}.")
    pred = pd.read_csv(led, parse_dates=["date"])
    act = _actuals(bars, day, pred["minute"].unique())
    text = report(day, pred, act, note)
    per, merged = compare(pred, act)
    per.to_csv(OUT / f"compare_{day.date()}.csv", index=False)
    records(merged).to_csv(OUT / f"record_{day.date()}.csv", index=False)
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
    bars = _live_bars(args.source) if args.source and not args.date else I.adjust_corporate_actions(I.load_store())
    print(_report_day(day, bars))


def cmd_replay(args) -> None:
    """Predict a past session snapshot by snapshot (model trained only on
    earlier sessions, features only from bars up to each snapshot), then compare."""
    OUT.mkdir(parents=True, exist_ok=True)
    day = pd.Timestamp(args.date)
    bars = I.adjust_corporate_actions(I.load_store())
    model = train(bars, day)
    rows = build(bars, [day])
    if rows.empty:
        raise SystemExit(f"{day.date()} is not a complete session in the store.")
    pred = model.predict(rows.drop(columns=["ex60", "exc"]))
    _append(pred, day, "replay")
    note = (f"**Replay:** made after the close, but each prediction uses only bars up to its snapshot and a model "
            f"trained only on sessions before {day.date()} (through {model.trained_through}).")
    print(_report_day(day, bars, note))


def cmd_backtest(args) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tag = f"_{args.tag}" if args.tag else ""
    path = OUT / f"backtest_records{tag}.csv.gz"
    feats = [f for f in FEATURES if f not in RAW] if args.no_market else None
    if args.feature_set == "sector":
        feats = SECTOR_FEATURES
    elif feats is None:
        feats = FEATURES
    if args.report_only and path.exists():
        rec = pd.read_csv(path, parse_dates=["date"])
    else:
        rec = backtest(I.adjust_corporate_actions(I.load_store()), args.sessions, train_sessions=args.train_sessions,
                       half_life=args.half_life or None, features=feats)
        rec.to_csv(path, index=False)
    desc = (f"training {args.train_sessions} sessions" + (f", half-life {args.half_life:g}" if args.half_life else "")
            + (", no market-level features" if args.no_market else "")
            + (", sector-relative + VWAP x volume features" if args.feature_set == "sector" else ""))
    text = multi_day_report(rec, f"Intraday tracker, walk-forward backtest ({rec['date'].nunique()} sessions, "
                                 f"{pd.Timestamp(rec['date'].min()).date()} to {pd.Timestamp(rec['date'].max()).date()}; "
                                 f"{desc})")
    (OUT / f"backtest_report{tag}.md").write_text(text)
    print(text)


def add_commands(sub) -> None:
    b = sub.add_parser("track-backtest", help="walk-forward replay of the tracker over past sessions")
    b.add_argument("--sessions", type=int, default=250)
    b.add_argument("--report-only", action="store_true", help="rebuild the report from saved records")
    b.add_argument("--train-sessions", type=int, default=TRAIN_SESSIONS)
    b.add_argument("--half-life", type=float, default=TRAIN_HALF_LIFE, help="time-decay half-life in sessions "
                   "(0 = none)")
    b.add_argument("--no-market", action="store_true", help="drop market-level and time features")
    b.add_argument("--tag", default="", help="suffix for the output files")
    b.add_argument("--feature-set", default="sector", choices=["base", "sector"])
    b.set_defaults(func=cmd_backtest)
    t = sub.add_parser("track-train", help="fit the intraday tracker on recent sessions (morning)")
    t.set_defaults(func=cmd_train)
    s = sub.add_parser("track-snapshot", help="predict now (60 min and to the close) and record it")
    s.add_argument("--source", choices=["upstox", "fyers", "combined", "auto", "yahoo"], default="upstox")
    s.set_defaults(func=cmd_snapshot)
    r = sub.add_parser("track-report", help="recorded predictions vs what happened")
    r.add_argument("--date", default=None)
    r.add_argument("--source", choices=["upstox", "fyers", "combined", "auto", "yahoo"], default="upstox")
    r.add_argument("--all", action="store_true", help="summary across every compared session")
    r.set_defaults(func=cmd_report)
    p = sub.add_parser("track-replay", help="replay a past session snapshot by snapshot, then compare")
    p.add_argument("--date", required=True)
    p.set_defaults(func=cmd_replay)
