"""Pre-registered tests of the NSE Technical Analysis Module's claims.

Stages, as in docs/TA_PREREG.md:
  census   detector counts only (no returns)
  events   event studies on DISCOVERY (signal + horizon <= 2022-12-30)
  ic       residual IC of each TA feature on DISCOVERY
  model    walk-forward runs R1 (baseline), R2 (+TA block), R4 (permuted TA
           block); paired IC on DISCOVERY
  unseal   the one look at the HOLD-OUT (2023 onward) for everything above

Run: python -m quantmodel.ta_study <stage> [--universe india]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import technical as T
from .backtest import month_end_dates, run_backtest
from .config import Config
from .data import clean_ohlcv, download_prices, download_series, sanitize_ohlc, clean_prices
from .features import FEATURES, build_panel, compute_features, cross_sectional_rank
from .metrics import india_after_tax
from .ta_params import P
from .universes import get_universe

OUT = Path(__file__).resolve().parent.parent / "output" / "ta"
DISCOVERY_END = pd.Timestamp("2022-12-30")
HOLDOUT_START = pd.Timestamp("2023-01-01")
SEED = 20261207
HORIZONS = (1, 5, 10, 21, 63)

# Detector -> (family, primary horizon h*). Fixed before any return was computed.
DETECTORS: dict[str, tuple[str, int]] = {
    "hammer": ("A", 5), "inverted_hammer": ("A", 5), "hanging_man": ("A", 5),
    "shooting_star": ("A", 5), "bullish_engulfing": ("A", 5), "bearish_engulfing": ("A", 5),
    "piercing": ("A", 5), "dark_cloud": ("A", 5), "bullish_harami": ("A", 5),
    "bearish_harami": ("A", 5), "bullish_harami_cross": ("A", 5), "bearish_harami_cross": ("A", 5),
    "morning_star": ("A", 5), "evening_star": ("A", 5), "doji_top": ("A", 5), "doji_bottom": ("A", 5),
    "breakout": ("B", 21), "double_top": ("B", 21), "double_bottom": ("B", 21),
    "head_shoulders": ("B", 21), "inverse_hs": ("B", 21), "rounded_bottom": ("B", 63),
    "rounded_top": ("B", 63), "gap_breakaway": ("B", 10), "gap_runaway": ("B", 10),
    "gap_exhaustion": ("B", 10), "gap_common": ("B", 5), "island": ("B", 10),
    "rsi_recross": ("E", 10), "stoch_cross": ("E", 10), "macd_cross": ("E", 21),
    "div_rsi": ("E", 21), "div_macd": ("E", 21), "div_mfi": ("E", 21),
    "climax": ("F", 21), "first_dip": ("F", 10),
    "breakout_123": ("G", 21), "pullback_resume": ("G", 21), "wave5_exhaust": ("G", 21),
}

# The TA block for model run R2 (docs/TA_PREREG.md section 4), fixed before R2 runs.
TA_BLOCK = ["clv_21", "candle_net", "gap_signal", "breakout_state", "reversal_pattern_score",
            "retr_depth", "dow_state", "er_63", "macd_hist_pct", "bb_width_pctile", "div_score",
            "updown_vol_63"]


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #

def load(universe: str = "india", start: str = "2006-01-01"):
    uni = get_universe(universe)
    data = download_prices(uni.tickers, start=start, ohlc=True)
    if uni.clean_prices:
        data, log = clean_ohlcv(data)
        for line in log:
            print(f"[data] {line}", file=sys.stderr)
    data, log = sanitize_ohlc(data)
    print(f"[data] sanitize_ohlc: {len(log)} bars fixed", file=sys.stderr)
    bench = download_series(uni.benchmark, start=start)
    if uni.clean_prices:
        bench, _ = clean_prices(bench)
    bench = bench.reindex(data.close.index).ffill()
    return data, bench, uni


def _snapshot_hash(data) -> str:
    import hashlib
    h = hashlib.sha256()
    for f in (data.open, data.high, data.low, data.close, data.volume):
        h.update(np.nan_to_num(f.to_numpy(float), nan=-1.0).round(6).tobytes())
    return h.hexdigest()[:16]


# --------------------------------------------------------------------------- #
# Statistics
# --------------------------------------------------------------------------- #

def clustered_t(a: np.ndarray, groups: np.ndarray) -> tuple[float, float, int]:
    """Mean and month-clustered t (df = clusters - 1)."""
    a = np.asarray(a, float)
    ok = np.isfinite(a)
    a, groups = a[ok], np.asarray(groups)[ok]
    n = len(a)
    if n < 2:
        return np.nan, np.nan, 0
    th = a.mean()
    s = pd.Series(a - th).groupby(groups).sum().to_numpy()
    g = len(s)
    if g < 2:
        return th, np.nan, g
    v = g / (g - 1) * (s ** 2).sum() / n ** 2
    return th, th / np.sqrt(v) if v > 0 else np.nan, g


def nw_t(x: pd.Series, lag: int = 1) -> tuple[float, float]:
    x = pd.Series(x).dropna()
    n = len(x)
    if n < 6:
        return np.nan, np.nan
    m = x.mean()
    e = x - m
    v = (e ** 2).sum() / n
    for k in range(1, lag + 1):
        v += 2 * (1 - k / (lag + 1)) * (e.iloc[k:].to_numpy() * e.iloc[:-k].to_numpy()).sum() / n
    return m, m / np.sqrt(v / n) if v > 0 else np.nan


def block_bootstrap_p(a: np.ndarray, months: np.ndarray, block: int, rng: np.random.Generator,
                      reps: int = 2000) -> float:
    """Two-sided p from a circular moving-block bootstrap over the ordered
    calendar months (empty months included), recentred at the estimate."""
    a = np.asarray(a, float)
    ok = np.isfinite(a)
    a, months = a[ok], np.asarray(months)[ok]
    if len(a) < 10:
        return np.nan
    per = pd.period_range(min(months), max(months), freq="M").astype(str)
    S = pd.Series(a).groupby(months).sum().reindex(per, fill_value=0.0).to_numpy()
    N = pd.Series(a).groupby(months).size().reindex(per, fill_value=0).to_numpy()
    G = len(per)
    th = S.sum() / N.sum()
    nb = int(np.ceil(G / block))
    starts = rng.integers(0, G, size=(reps, nb))
    offs = (starts[:, :, None] + np.arange(block)[None, None, :]) % G
    offs = offs.reshape(reps, -1)[:, :G]
    th_star = S[offs].sum(axis=1) / np.maximum(N[offs].sum(axis=1), 1)
    return float(np.mean(np.abs(th_star - th) >= abs(th)))


def pvalue_t(t: float, df: int, two_sided: bool = False) -> float:
    from scipy import stats
    if not np.isfinite(t) or df < 1:
        return np.nan
    return float(2 * stats.t.sf(abs(t), df) if two_sided else stats.t.sf(t, df))


def bh(p: pd.Series, q: float = 0.10) -> pd.Series:
    """Benjamini-Hochberg: True where rejected at FDR q."""
    p = p.dropna().sort_values()
    m = len(p)
    if m == 0:
        return pd.Series(dtype=bool)
    thresh = q * np.arange(1, m + 1) / m
    below = np.flatnonzero(p.to_numpy() <= thresh)
    k = below.max() + 1 if len(below) else 0
    out = pd.Series(False, index=p.index)
    out.iloc[:k] = True
    return out


# --------------------------------------------------------------------------- #
# Event study
# --------------------------------------------------------------------------- #

class Returns:
    """Pre-computed next-open entry returns and the matching cells, per horizon."""

    def __init__(self, data, feats):
        c, o = data.close, data.open
        self.index = c.index
        self.cols = list(c.columns)
        self.R, self.Rc, self.X, self.Xc = {}, {}, {}, {}
        ok = data.repaired.shift(-1, fill_value=False) if data.repaired is not None else None
        for h in HORIZONS:
            r = c.shift(-h) / o.shift(-1) - 1
            rc = c.shift(-h) / c - 1
            if ok is not None:
                r = r.where(~ok)
            self.R[h], self.Rc[h] = r, rc
            self.X[h] = self._loo(r)
            self.Xc[h] = self._loo(rc)
        ret21 = c / c.shift(21) - 1
        terc = ret21.rank(axis=1, pct=True).apply(lambda s: np.ceil(s * 3).clip(1, 3))
        trend = (c > c.rolling(200, min_periods=180).mean()).astype(float).where(c.notna())
        self.cell = (terc * 2 + trend).where(terc.notna() & trend.notna())
        self.cell_fallback = terc
        self.month = pd.Series(self.index.to_period("M").astype(str), index=self.index)
        # characteristic adjustment inputs (ranked, same date)
        names = ["ret_1m", "mom_12_1", "trend_200", "rsi_14", "dist_52w_high", "vol_63", "dollar_vol_63"]
        self.chars = {k: cross_sectional_rank(feats[k]) for k in names if k in feats}

    def matched_all(self, h: int) -> np.ndarray:
        """Matched excess for every (date, stock) against its ret21 tercile, cached."""
        if not hasattr(self, "_A"):
            self._A = {}
        if h not in self._A:
            X = self.X[h].to_numpy(float)
            cell = self.cell_fallback.to_numpy(float)
            A = np.full_like(X, np.nan)
            for c3 in (1.0, 2.0, 3.0):
                m = np.isfinite(X) & (cell == c3)
                k = m.sum(axis=1, keepdims=True)
                tot = np.where(m, X, 0.0).sum(axis=1, keepdims=True)
                with np.errstate(invalid="ignore", divide="ignore"):
                    v = X - (tot - X) / (k - 1)
                A = np.where(m & (k >= 3), v, A)
            self._A[h] = A
        return self._A[h]

    @staticmethod
    def _loo(r):
        s = r.sum(axis=1)
        n = r.notna().sum(axis=1)
        mean_others = (-r).add(s, axis=0).div((n - 1).where(n > 1), axis=0)
        return r - mean_others

    def abnormal(self, ev: pd.DataFrame, h: int) -> pd.DataFrame:
        """Matched abnormal return a, close-entry version, and characteristic-adjusted a_resid."""
        pos = self.index.get_indexer(ev["date"])
        col = np.array([self.cols.index(t) for t in ev["ticker"]])
        d = ev["direction"].to_numpy(float)
        X, Xc = self.X[h].to_numpy(float), self.Xc[h].to_numpy(float)
        cell, cf = self.cell.to_numpy(float), self.cell_fallback.to_numpy(float)
        a = np.full(len(ev), np.nan)
        ac = a.copy()
        level = np.zeros(len(ev), int)
        for k, (p, j) in enumerate(zip(pos, col)):
            if p < 0 or not np.isfinite(X[p, j]):
                continue
            for lv, grid in ((1, cell), (2, cf)):
                if not np.isfinite(grid[p, j]):
                    continue
                m = (grid[p] == grid[p, j]) & np.isfinite(X[p])
                m[j] = False
                if m.sum() >= 2:
                    a[k] = d[k] * (X[p, j] - X[p, m].mean())
                    mc = m & np.isfinite(Xc[p])
                    if mc.sum() >= 2 and np.isfinite(Xc[p, j]):
                        ac[k] = d[k] * (Xc[p, j] - Xc[p, mc].mean())
                    level[k] = lv
                    break
        resid = self._char_adjusted(pos, col, d, h)
        return pd.DataFrame({"a": a, "a_close": ac, "a_resid": resid, "level": level,
                             "month": self.month.to_numpy()[np.clip(pos, 0, None)]},
                            index=ev.index)

    def _char_adjusted(self, pos, col, d, h):
        X = self.X[h].to_numpy(float)
        Z = np.stack([v.to_numpy(float) for v in self.chars.values()], axis=2) if self.chars else None
        out = np.full(len(pos), np.nan)
        if Z is None:
            return out
        by_date: dict[int, list[int]] = {}
        for k, p in enumerate(pos):
            if p >= 0:
                by_date.setdefault(int(p), []).append(k)
        for p, ks in by_date.items():
            ev_cols = {col[k] for k in ks}
            y = X[p]
            Zp = Z[p]
            m = np.isfinite(y) & np.isfinite(Zp).all(axis=1)
            fit = m.copy()
            fit[list(ev_cols)] = False
            if fit.sum() < 30:
                continue
            A = np.column_stack([np.ones(fit.sum()), Zp[fit]])
            beta, *_ = np.linalg.lstsq(A, y[fit], rcond=None)
            for k in ks:
                j = col[k]
                if m[j]:
                    out[k] = d[k] * (y[j] - np.r_[1.0, Zp[j]] @ beta)
        return out


def _split(ev: pd.DataFrame, idx: pd.DatetimeIndex, h: int, sample: str) -> pd.DataFrame:
    pos = idx.get_indexer(ev["date"])
    exit_pos = np.minimum(pos + h, len(idx) - 1)
    exit_date = idx[exit_pos]
    complete = pos + h < len(idx)
    if sample == "discovery":
        m = complete & (exit_date <= DISCOVERY_END)
    elif sample == "holdout":
        m = complete & (ev["date"].to_numpy() >= np.datetime64(HOLDOUT_START))
    else:
        raise ValueError(sample)
    return ev[m]


def cooldown(ev: pd.DataFrame, idx: pd.DatetimeIndex, h: int) -> pd.DataFrame:
    """Drop repeat events of the same kind and direction in a stock within h days."""
    if ev.empty:
        return ev
    ev = ev.sort_values(["ticker", "kind", "direction", "date"]).copy()
    ev["_p"] = idx.get_indexer(ev["date"])
    keep = []
    for _, g in ev.groupby(["ticker", "kind", "direction"]):
        last = -10 ** 9
        for i, p in zip(g.index, g["_p"]):
            if p - last >= h:
                keep.append(i)
                last = p
    return ev.loc[keep].drop(columns="_p")


def warm(ev: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    first = close.apply(lambda s: s.first_valid_index())
    pos = {t: close.index.get_loc(d) for t, d in first.items() if pd.notna(d)}
    p = close.index.get_indexer(ev["date"])
    need = np.array([pos.get(t, 10 ** 9) for t in ev["ticker"]]) + 302
    return ev[p >= need]


def bar_mask(data) -> pd.DataFrame:
    """True on bars no event may use as signal or entry bar: repaired bars
    and the 3 days after (a bad-tick repair uses the next closes), zero-range or zero-volume bars, opens more than 20%
    from the prior close, and circuit-limit locks (close at the high on a
    ~5/10/20% up day, or at the low on such a down day)."""
    c, o, h, l, v = data.close, data.open, data.high, data.low, data.volume
    rep = data.repaired.fillna(False).astype(bool) if data.repaired is not None else c.isna()
    after = rep.shift(1, fill_value=False) | rep.shift(2, fill_value=False) | rep.shift(3, fill_value=False)
    bad = rep | after | (h <= l) | ~(v > 0) | c.isna() | o.isna()
    bad |= (o / c.shift(1) - 1).abs() > 0.20
    r = (c / c.shift(1) - 1) * 100
    near = sum(((r.abs() - b).abs() <= 0.15) for b in (5, 10, 20)).astype(bool)
    lock = near & (((r > 0) & (c >= h)) | ((r < 0) & (c <= l)))
    return bad | lock


def apply_mask(ev: pd.DataFrame, mask: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    if ev.empty:
        return ev, 0
    m = mask.to_numpy()
    pos = mask.index.get_indexer(ev["date"])
    col = mask.columns.get_indexer(ev["ticker"])
    nxt = np.minimum(pos + 1, len(mask) - 1)
    hit = m[pos, col] | m[nxt, col]
    return ev[~hit], int(hit.sum())


def census(events: pd.DataFrame, idx: pd.DatetimeIndex) -> pd.DataFrame:
    rows = []
    for kind, (fam, h) in DETECTORS.items():
        e = cooldown(events[events["kind"] == kind], idx, h)
        d = _split(e, idx, h, "discovery")
        ho = _split(e, idx, h, "holdout")
        months = d["date"].dt.to_period("M").nunique()
        yrs = d["date"].dt.year.value_counts(normalize=True)
        n = len(d)
        cls = ("confirmatory" if n >= 200 and months >= 60 and d["ticker"].nunique() >= 30
               and (yrs.max() if len(yrs) else 1) <= 0.25
               else "underpowered" if n >= 100 else "untestable")
        rows.append({"detector": kind, "family": fam, "h*": h, "discovery_n": n,
                     "months": months, "stocks": d["ticker"].nunique(),
                     "max_year_share": float(yrs.max()) if len(yrs) else np.nan,
                     "holdout_n": len(ho), "class": cls})
    return pd.DataFrame(rows).set_index("detector")


def event_table(events: pd.DataFrame, rets: Returns, cen: pd.DataFrame, sample: str,
                rng: np.random.Generator, n_placebo: int = 200) -> pd.DataFrame:
    idx = rets.index
    rows = []
    for kind, (fam, h) in DETECTORS.items():
        if cen.at[kind, "class"] == "untestable" and sample == "discovery":
            rows.append({"detector": kind, "family": fam, "h*": h, "class": "untestable",
                         "n": cen.at[kind, "discovery_n"]})
            continue
        e = cooldown(events[events["kind"] == kind], idx, h)
        e = _split(e, idx, h, sample)
        if len(e) < (50 if sample == "holdout" else 100):
            rows.append({"detector": kind, "family": fam, "h*": h, "class": "too few", "n": len(e)})
            continue
        ab = rets.abnormal(e, h)
        th, t, g = clustered_t(ab["a"].to_numpy(), ab["month"].to_numpy())
        p_cl = pvalue_t(t, g - 1, two_sided=True)
        block = 2 if h <= 10 else 3 if h <= 21 else 6
        p_bs = block_bootstrap_p(ab["a"].to_numpy(), ab["month"].to_numpy(), block, rng)
        p = max(p_cl, p_bs) if np.isfinite(p_bs) else p_cl
        _, t_resid, _ = clustered_t(ab["a_resid"].to_numpy(), ab["month"].to_numpy())
        th_c, _, _ = clustered_t(ab["a_close"].to_numpy(), ab["month"].to_numpy())
        net = th - 0.004
        # P4: same stocks, signal moved 63 trading days later
        lag = e.copy()
        lp = idx.get_indexer(lag["date"]) + 63
        lag = lag[lp < len(idx) - h]
        lag["date"] = idx[idx.get_indexer(lag["date"]) + 63]
        if sample == "discovery":
            lag = _split(lag, idx, h, "discovery")
        ab_lag = rets.abnormal(lag, h)
        _, t_lag, _ = clustered_t(ab_lag["a"].to_numpy(), ab_lag["month"].to_numpy())
        # P2: random dates, same stock and calendar year, same direction
        pl = _random_date_placebo(e, rets, h, rng, n_placebo, sample)
        halves = []
        if sample == "discovery":
            yr = e["date"].dt.year.to_numpy()
            for lo, hi in ((0, 2014), (2015, 2100)):
                m = (yr >= lo) & (yr <= hi)
                halves.append(np.nanmean(ab["a"].to_numpy()[m]) if m.any() else np.nan)
        all_h = {}
        for hh in HORIZONS:
            if hh == h:
                continue
            eh = _split(e, idx, hh, sample)
            all_h[f"a_{hh}d"] = np.nanmean(rets.abnormal(eh, hh)["a"]) if len(eh) else np.nan
        rows.append({
            "detector": kind, "family": fam, "h*": h, "class": cen.at[kind, "class"] if sample == "discovery" else "holdout",
            "n": int(np.isfinite(ab["a"]).sum()), "months": g, "a": th, "t": t, "p": p,
            "p_cluster": p_cl, "p_boot": p_bs,
            "hit": float((ab["a"] > 0).mean()), "a_close": th_c, "t_resid": t_resid,
            "t_lag63": t_lag, "placebo_p": pl["p"], "placebo_t": pl["t"],
            "a_first_half": halves[0] if halves else np.nan,
            "a_second_half": halves[1] if halves else np.nan,
            "net_40bps": net, "weak_match": float((ab["level"] == 2).mean()) > 0.3, **all_h})
    return pd.DataFrame(rows).set_index("detector")


def _random_date_placebo(e, rets: Returns, h, rng, n_sets, sample):
    """For each event, draw a random date in the same stock and year; repeat
    n_sets times. p = share of placebo means >= the real mean."""
    idx = rets.index
    years = idx.year.to_numpy()
    col = np.array([rets.cols.index(t) for t in e["ticker"]])
    yr = e["date"].dt.year.to_numpy()
    d = e["direction"].to_numpy(float)
    pools = {}
    for y in np.unique(yr):
        p = np.flatnonzero(years == y)
        p = p[p + h < len(idx)]
        if sample == "discovery":
            p = p[idx[np.minimum(p + h, len(idx) - 1)] <= DISCOVERY_END]
        pools[y] = p
    A = rets.matched_all(h)
    real = np.nanmean([d[k] * A[idx.get_loc(t), col[k]] for k, t in enumerate(e["date"])])
    means = np.empty(n_sets)
    for s in range(n_sets):
        vals = []
        for k in range(len(e)):
            pool = pools[yr[k]]
            if len(pool) == 0:
                continue
            vals.append(d[k] * A[pool[rng.integers(len(pool))], col[k]])
        means[s] = np.nanmean(vals)
    sd = np.nanstd(means)
    return {"p": float((means >= real).mean()),
            "t": float(np.nanmean(means) / (sd if sd > 0 else np.nan))}


def finalize_events(tab: pd.DataFrame) -> pd.DataFrame:
    tab = tab.copy()
    tab["bh_q10"] = False
    conf = tab[tab["class"] == "confirmatory"]
    rej = bh(conf["p"], 0.10)            # one global family, two-sided p
    tab.loc[rej.index, "bh_q10"] = rej
    v = []
    for k, r in tab.iterrows():
        if r.get("class") not in ("confirmatory", "underpowered"):
            v.append(r.get("class", ""))
            continue
        if r["class"] == "underpowered":
            v.append("UNDERPOWERED (estimate only)")
        elif not r["bh_q10"]:
            v.append("NOT SUPPORTED" if r["a"] > 0 else "NOT SUPPORTED (wrong sign)")
        elif r["a"] < 0:
            v.append("CONTRADICTED")
        elif not (r["t_resid"] >= 1.65):
            v.append("KNOWN-FACTOR")
        elif not (r["a_close"] > 0):
            v.append("ENTRY-SENSITIVE")
        elif not (r["placebo_p"] < 0.10) or abs(r["t_lag63"]) >= 2:
            v.append("PLACEBO-EQUIVALENT")
        elif not (r["a_first_half"] > 0 and r["a_second_half"] > 0):
            v.append("UNSTABLE")
        else:
            v.append("SUPPORTED" + ("" if r["net_40bps"] > 0 else ", NOT TRADEABLE"))
    tab["verdict"] = v
    return tab


# --------------------------------------------------------------------------- #
# Feature-level residual IC
# --------------------------------------------------------------------------- #

def residual_ic(panel: pd.DataFrame, name: str, lag_frame: pd.DataFrame | None = None) -> pd.Series:
    """Monthly Spearman IC of feature `name` after OLS on the 17 base features."""
    out = {}
    for d, g in panel.groupby(level="date"):
        g = g.dropna(subset=[name, "fwd_ret"])
        X = g[FEATURES].fillna(0.0).to_numpy()
        y = g[name].to_numpy(float)
        if len(g) < 30 or np.nanstd(y) == 0:
            continue
        A = np.column_stack([np.ones(len(g)), X])
        beta, *_ = np.linalg.lstsq(A, y, rcond=None)
        res = y - A @ beta
        out[d] = pd.Series(res).rank().corr(pd.Series(g["fwd_ret"].to_numpy()).rank())
    return pd.Series(list(out.values()), index=pd.DatetimeIndex(list(out.keys())), dtype=float)


def raw_ic(panel: pd.DataFrame, name: str) -> pd.Series:
    out = {}
    for d, g in panel.groupby(level="date"):
        g = g.dropna(subset=[name, "fwd_ret"])
        if len(g) >= 30 and g[name].nunique() > 1:
            out[d] = g[name].rank().corr(g["fwd_ret"].rank())
    return pd.Series(list(out.values()), index=pd.DatetimeIndex(list(out.keys())), dtype=float)


# --------------------------------------------------------------------------- #
# Model runs and paired IC
# --------------------------------------------------------------------------- #

def _permute_rows(frames: dict[str, pd.DataFrame], seed: int) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    out = {}
    for k, f in frames.items():
        a = f.to_numpy(float).copy()
        for i in range(a.shape[0]):
            a[i] = a[i, rng.permutation(a.shape[1])]
        out[k] = pd.DataFrame(a, index=f.index, columns=f.columns)
    return out


def sharpe_diff_interval(a: pd.Series, b: pd.Series, rng, block: int = 126, reps: int = 1000,
                         level: float = 0.90) -> tuple[float, float]:
    """Moving-block bootstrap (6-month blocks) interval of Sharpe(a) - Sharpe(b)
    on the same days."""
    df = pd.concat([a, b], axis=1).dropna().to_numpy()
    n = len(df)
    if n < 2 * block:
        return np.nan, np.nan

    def sh(x):
        sd = x.std(axis=0)
        return x.mean(axis=0) / np.where(sd > 0, sd, np.nan) * np.sqrt(252)
    nb = int(np.ceil(n / block))
    out = np.empty(reps)
    for i in range(reps):
        st = rng.integers(0, n - block, nb)
        idx = (st[:, None] + np.arange(block)[None, :]).ravel()[:n]
        s_ = sh(df[idx])
        out[i] = s_[0] - s_[1]
    q = (1 - level) / 2
    return float(np.nanquantile(out, q)), float(np.nanquantile(out, 1 - q))


def ic_series(pred: pd.DataFrame, fwd: pd.Series) -> pd.Series:
    df = pred[["ml_score"]].join(fwd.rename("fwd"), how="inner").dropna()
    return df.groupby(level="date").apply(lambda g: g["ml_score"].rank().corr(g["fwd"].rank()))


def paired(ic_a: pd.Series, ic_b: pd.Series, lo=None, hi=None) -> dict:
    d = (ic_b - ic_a).dropna()
    if lo is not None:
        d = d[d.index >= pd.Timestamp(lo)]
    if hi is not None:
        d = d[d.index <= pd.Timestamp(hi)]
    m, t = nw_t(d)
    return {"months": len(d), "mean_d": m, "t": t, "share_pos": float((d > 0).mean()) if len(d) else np.nan}


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #

def _md(df: pd.DataFrame, digits: int = 3) -> str:
    cols = list(df.columns)
    lines = ["| | " + " | ".join(map(str, cols)) + " |", "|---" * (len(cols) + 1) + "|"]
    for i, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append("" if not np.isfinite(v) else f"{v:.{digits}f}")
            else:
                cells.append(str(v))
        lines.append(f"| {i} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _cut(data, end):
    from .data import PriceData
    f = lambda x: None if x is None else x.loc[:end]  # noqa: E731
    return PriceData(f(data.close), f(data.volume), f(data.open), f(data.high), f(data.low), f(data.repaired))


SUBPERIODS = (("2010-14", "2010-01-01", "2014-12-31"), ("2015-19", "2015-01-01", "2019-12-31"),
              ("2020-22", "2020-01-01", "2022-11-30"))
T_ACCEPT = 2.24          # paired IC t for R2 and R3 (two looks, Bonferroni at 5% one-sided)
D_MIN = 0.005


def _events(data, tag: str, universe: str) -> pd.DataFrame:
    path = OUT / f"events_{universe}_{tag}_{P.hash()}.csv.gz"
    if path.exists():
        return pd.read_csv(path, parse_dates=["date"])
    ev = T.all_events(data)
    tmp = path.with_name(path.name + ".tmp")
    ev.to_csv(tmp, index=False, compression="gzip")
    os.replace(tmp, path)
    return ev


def _feature_ic(data, bench, dates, fwd_h, months_lo, months_hi, ta=None):
    feats = compute_features(data.close, data.volume, bench)
    if ta is None:
        ta = T.ta_feature_block(data, bench, level="full", dates=dates)
    raw = set(T.TA_RAW)
    panel = build_panel(data.close, {**feats, **ta}, dates, fwd_h, raw_features=raw)
    lo, hi = pd.Timestamp(months_lo), pd.Timestamp(months_hi)
    sl = lambda x: x[(x.index >= lo) & (x.index <= hi)]  # noqa: E731
    rows = []
    for k in sorted(ta):
        ric = sl(residual_ic(panel, k))
        p_lag = build_panel(data.close, {**feats, k: ta[k].shift(1)}, dates, fwd_h, raw_features=raw)
        ric_lag = sl(residual_ic(p_lag, k))
        m, t = nw_t(ric)
        ml, _ = nw_t(ric_lag)
        row = {"feature": k, "in_block": k in TA_BLOCK, "raw_ic": nw_t(sl(raw_ic(panel, k)))[0],
               "ric": m, "t": t, "lag_retention": ml / m if m else np.nan,
               "max_corr_base": float(panel[[k] + FEATURES].corr(method="spearman")[k].drop(k).abs().max())}
        for nm, a, b in SUBPERIODS:
            seg = ric[(ric.index >= pd.Timestamp(a)) & (ric.index <= pd.Timestamp(b))]
            row[f"ric_{nm}"] = seg.mean() if len(seg) else np.nan
        rows.append(row)
    return pd.DataFrame(rows).set_index("feature")


def _paired_table(ics: dict, lo, hi, subperiods) -> pd.DataFrame:
    rows = []
    for run, ic in ics.items():
        s = ic[(ic.index >= pd.Timestamp(lo)) & (ic.index <= pd.Timestamp(hi))]
        m, t = nw_t(s)
        row = {"run": run, "months": len(s), "mean_ic": m, "t": t}
        if run != "R1" and "R1" in ics:
            pr = paired(ics["R1"], ic, lo, hi)
            row.update({"d_vs_R1": pr["mean_d"], "t_d": pr["t"], "share_pos": pr["share_pos"]})
            for nm, a, b in subperiods:
                pr2 = paired(ics["R1"], ic, a, b)
                row[f"d_{nm}"], row[f"t_{nm}"] = pr2["mean_d"], pr2["t"]
        rows.append(row)
    if "R2" in ics and "R4" in ics:
        pr = paired(ics["R4"], ics["R2"], lo, hi)
        rows.append({"run": "R2 vs R4", "months": pr["months"], "d_vs_R1": pr["mean_d"], "t_d": pr["t"],
                     "share_pos": pr["share_pos"]})
    return pd.DataFrame(rows).set_index("run")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m quantmodel.ta_study")
    ap.add_argument("stage", choices=["census", "events", "ic", "model", "unseal"])
    ap.add_argument("--universe", default="india")
    ap.add_argument("--start", default="2006-01-01")   # as the published baseline
    ap.add_argument("--runs", default="R1,R2,R4")
    ap.add_argument("--placebo-sets", type=int, default=200)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    marker = OUT / f"UNSEALED_{a.universe}.json"
    if a.stage == "unseal" and (OUT / f"unseal_{a.universe}.md").exists():
        raise SystemExit(f"The hold-out was already unsealed ({marker.read_text().strip()}). "
                         "It can be looked at only once.")
    if a.stage == "unseal" and marker.exists():
        # An interrupted unseal printed nothing; finishing the same deterministic
        # computation is the same single look, so it resumes from its saved steps.
        print(f"[unseal] resuming an interrupted unseal ({marker.read_text().strip()})", file=sys.stderr)
    data, bench, uni = load(a.universe, a.start)
    snap = _snapshot_hash(data)
    meta = {"params_hash": P.hash(), "snapshot": snap, "universe": a.universe,
            "last_date": str(data.close.index[-1].date())}
    print(json.dumps(meta), file=sys.stderr)
    frozen = OUT / f"SNAPSHOT_{a.universe}"
    if frozen.exists() and frozen.read_text().strip() != snap:
        raise SystemExit(f"Data snapshot {snap} differs from the frozen {frozen.read_text().strip()}; "
                         "every stage must use the same data.")
    if not frozen.exists():
        tmp = frozen.with_suffix(f".tmp{os.getpid()}")
        tmp.write_text(snap)
        os.replace(tmp, frozen)
    cfg = Config(cost_bps=uni.cost_bps or 10.0)
    fwd_h = cfg.horizon
    # DISCOVERY stages see no price after 2022-12-30: the seal is physical.
    disc = _cut(data, DISCOVERY_END)
    disc_bench = bench.loc[:DISCOVERY_END]

    if a.stage in ("census", "events"):
        events = warm(_events(disc, "disc", a.universe), disc.close)
        events, n_masked = apply_mask(events, bar_mask(disc))
        print(f"[events] {n_masked} events dropped by the bar mask", file=sys.stderr)
        cen = census(events, disc.close.index)
        cen = cen.drop(columns=["holdout_n"])
        cen.to_csv(OUT / f"census_{a.universe}.csv")
        if a.stage == "census":
            print(f"# Detector census ({a.universe}, DISCOVERY, params {P.hash()}, snapshot {snap})\n")
            print(_md(cen))
            return
        rets = Returns(disc, compute_features(disc.close, disc.volume, disc_bench))
        tab = finalize_events(event_table(events, rets, cen, "discovery",
                                          np.random.default_rng(SEED), a.placebo_sets))
        tab.to_csv(OUT / f"events_discovery_{a.universe}.csv")
        print(f"# Event study, DISCOVERY ({a.universe}, params {P.hash()}, snapshot {snap})\n")
        print(_md(tab))
        return

    dates_all = pd.DatetimeIndex(month_end_dates(data.close.index))

    if a.stage == "ic":
        dates = dates_all[dates_all <= DISCOVERY_END]
        ic = _feature_ic(disc, disc_bench, dates, fwd_h, "2010-01-01", "2022-11-30")
        from scipy import stats
        ic["p"] = [2 * stats.norm.sf(abs(t)) if np.isfinite(t) else np.nan for t in ic["t"]]
        ic["bh_q10"] = bh(ic["p"], 0.10).reindex(ic.index).fillna(False).astype(bool)
        sub = ic[[f"ric_{nm}" for nm, _, _ in SUBPERIODS]]
        same_sign = (np.sign(sub).nunique(axis=1) == 1) & sub.notna().all(axis=1)
        ic["gated"] = (ic["bh_q10"] & same_sign & (ic["lag_retention"] >= 0.7)).astype(bool)
        ic.to_csv(OUT / f"feature_ic_discovery_{a.universe}.csv")
        gated = ic.loc[ic["gated"].to_numpy(dtype=bool)].assign(at=ic["t"].abs()).sort_values("at", ascending=False).index[:6]
        (OUT / f"gated_{a.universe}.json").write_text(json.dumps(list(gated)))
        print(f"# Feature residual IC, DISCOVERY ({a.universe}, params {P.hash()})\n")
        print(_md(ic))
        print(f"\nGated features (for R3): {list(gated) or 'none'}")
        return

    _ta: dict = {}

    def ta_block() -> dict:
        """The full TA feature block, computed once and cached on disk."""
        if not _ta:
            cp = OUT / f"tablock_{a.universe}_{P.hash()}_{snap}.pkl"
            if cp.exists():
                _ta.update(pd.read_pickle(cp))
            else:
                _ta.update(T.ta_feature_block(data, bench, level="full", dates=dates_all))
                tmp = cp.with_suffix(".tmp")
                pd.to_pickle(dict(_ta), tmp)
                os.replace(tmp, cp)
        return _ta

    if a.stage == "model":
        gated_path = OUT / f"gated_{a.universe}.json"
        for run in a.runs.split(","):
            path = OUT / f"pred_{run}_{a.universe}.csv"
            if path.exists():
                print(f"[{run}] exists, skipping", file=sys.stderr)
                continue
            if run == "R1":
                extra = {}
            elif run == "R2":
                extra = {k: ta_block()[k] for k in TA_BLOCK}
            elif run == "R4":
                extra = _permute_rows({k: ta_block()[k] for k in TA_BLOCK}, SEED)
            elif run == "R3":
                gated = json.loads(gated_path.read_text()) if gated_path.exists() else []
                if not gated or set(gated) == set(TA_BLOCK):
                    print("[R3] not run: gated set empty or equal to the block", file=sys.stderr)
                    continue
                extra = {k: ta_block()[k] for k in gated}
            else:
                raise SystemExit(f"unknown run {run}")
            raw = frozenset(k for k in extra if k in T.TA_RAW)
            res = run_backtest(data.close, bench, cfg, data.volume, dict(uni.sectors), None,
                               score_mode="ml", extra_features=extra, raw_features=raw,
                               checkpoint=str(OUT / f"ckpt_{run}_{a.universe}_{P.hash()}_{snap}.pkl"))
            pred = res.predictions
            dd = pred.index.get_level_values("date")
            pred[dd <= pd.Timestamp("2022-11-30")].to_csv(path)
            pred[dd > pd.Timestamp("2022-11-30")].to_csv(OUT / f"pred_{run}_{a.universe}.sealed.csv.gz")
            print(f"[{run}] saved {path} (hold-out months sealed separately)", file=sys.stderr)

    fwd = (data.close.shift(-fwd_h) / data.close - 1).stack().rename("fwd")
    fwd.index.names = ["date", "ticker"]
    preds = {}
    for run in ("R1", "R2", "R3", "R4"):
        p = OUT / f"pred_{run}_{a.universe}.csv"
        if not p.exists():
            continue
        df = pd.read_csv(p, index_col=[0, 1], parse_dates=[0])
        if a.stage == "unseal":
            sp = OUT / f"pred_{run}_{a.universe}.sealed.csv.gz"
            df = pd.concat([df, pd.read_csv(sp, index_col=[0, 1], parse_dates=[0])])
        preds[run] = df
    ics = {k: ic_series(v, fwd) for k, v in preds.items()}

    if a.stage == "model":
        rep = _paired_table(ics, "2010-01-01", "2022-11-30", SUBPERIODS)
        rep.to_csv(OUT / f"paired_ic_discovery_{a.universe}.csv")
        print(f"# Model runs, paired IC, DISCOVERY ({a.universe}, params {P.hash()}, snapshot {snap})\n")
        print(_md(rep))
        if "R1" in ics and "R4" in ics:
            d = (ics["R4"] - ics["R1"]).dropna()
            d = d[d.index <= pd.Timestamp("2022-11-30")]
            se = d.std() / np.sqrt(len(d))
            print(f"\nNoise scale from the placebo: sd(d) = {d.std():.4f} over {len(d)} months, so the "
                  f"smallest detectable gain at t = {T_ACCEPT} is about {T_ACCEPT * se:.4f} IC.")
        for run, need in (("R2", T_ACCEPT), ("R3", T_ACCEPT)):
            if run not in rep.index:
                continue
            r = rep.loc[run]
            c1 = r["d_vs_R1"] >= D_MIN and r["t_d"] >= need
            c2 = True
            if run == "R2" and "R2 vs R4" in rep.index:
                c2 = rep.loc["R2 vs R4", "t_d"] >= 1.65
            c3 = all(r[f"d_{nm}"] > 0 and r[f"t_{nm}"] >= -1.0 for nm, _, _ in SUBPERIODS)
            print(f"\n{run}: criterion 1 (gain, t >= {need}) {'PASS' if c1 else 'FAIL'}; "
                  f"criterion 2 (beats placebo) {'PASS' if c2 else 'FAIL'}; "
                  f"criterion 3 (every sub-period positive) {'PASS' if c3 else 'FAIL'}")
        return

    # ---- unseal: the single look at 2023 onward -------------------------------
    if not marker.exists():
        marker.write_text(json.dumps({"when": str(pd.Timestamp.now()), **meta}))
    out = []
    ev_path = OUT / f"events_holdout_{a.universe}.csv"
    if ev_path.exists():
        tab = pd.read_csv(ev_path, index_col=0)
    else:
        events = warm(_events(data, "full", a.universe), data.close)
        events, _ = apply_mask(events, bar_mask(data))
        cen = pd.read_csv(OUT / f"census_{a.universe}.csv", index_col=0)
        rets = Returns(data, compute_features(data.close, data.volume, bench))
        tab = event_table(events, rets, cen, "holdout", np.random.default_rng(SEED + 1), a.placebo_sets)
        tab.to_csv(ev_path)
    out.append(f"# Event study, HOLD-OUT ({a.universe})\n\n" + _md(tab))
    ic_path = OUT / f"feature_ic_holdout_{a.universe}.csv"
    if ic_path.exists():
        ic = pd.read_csv(ic_path, index_col=0)
    else:
        ic = _feature_ic(data, bench, dates_all, fwd_h, "2022-12-01", "2100-01-01", ta=ta_block())
        ic.to_csv(ic_path)
    out.append("# Feature residual IC, HOLD-OUT\n\n" + _md(ic))
    rep = _paired_table(ics, "2022-12-01", "2100-01-01", (("2020-26", "2020-01-01", "2100-01-01"),
                                                         ("2010-26", "2010-01-01", "2100-01-01")))
    rep.to_csv(OUT / f"paired_ic_holdout_{a.universe}.csv")
    out.append("# Model runs, paired IC, HOLD-OUT (2022-12 onward), with 2020-26 and full-sample columns\n\n"
               + _md(rep))
    import copy
    from .cli import _fred_for, _regime_extras
    fred = _fred_for(uni.market) if uni.market == "india" else {}
    extras = _regime_extras(uni.market, a.start)
    port, daily = [], {}
    for run, p in preds.items():
        for overlay in (True, False):
            c2 = copy.deepcopy(cfg)
            if not overlay:
                c2.vol_target, c2.use_regime = None, False
            r = run_backtest(data.close, bench, c2, data.volume, dict(uni.sectors), fred,
                             predictions=p, score_mode="ml", regime_extras=extras)
            st = r.stats.loc["strategy"]
            daily.setdefault(run, {})["risk overlay" if overlay else "fully invested"] = r.returns["strategy"]
            port.append({"run": run, "variant": "risk overlay" if overlay else "fully invested",
                         "CAGR": st["CAGR"], "Volatility": st["Volatility"], "Sharpe": st["Sharpe"],
                         "MaxDrawdown": st["MaxDrawdown"], "Turnover": float(r.turnover.mean()),
                         "AfterTaxCAGR": india_after_tax(r.returns["strategy"])
                         if uni.market == "india" else np.nan})
    port = pd.DataFrame(port).set_index(["run", "variant"])
    lines = []
    for run in ("R2", "R3"):
        if run not in daily:
            continue
        for var in ("risk overlay", "fully invested"):
            lo_, hi_ = sharpe_diff_interval(daily[run][var], daily["R1"][var], np.random.default_rng(SEED))
            lines.append(f"* {run} minus R1, {var}: 90% interval of the Sharpe difference "
                         f"[{lo_:+.3f}, {hi_:+.3f}] ({'FAIL' if hi_ < 0 else 'pass'} guard-rail)")
    port.to_csv(OUT / f"portfolio_{a.universe}.csv")
    out.append("# Portfolio, full sample, from saved predictions (20 bps)\n\n" + _md(port)
               + "\n\n" + "\n".join(lines))
    text = "\n\n".join(out)
    (OUT / f"unseal_{a.universe}.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
