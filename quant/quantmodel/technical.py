"""Technical analysis from the NSE NCFM *Technical Analysis Module*.

Everything here is causal: rolling windows end at t, and every pattern or
pivot is dated on the bar where it is *confirmed* (the book admits waves and
patterns are only "identified when some distance has been covered", p150).
Parameters come from `ta_params.P` (book values with page numbers, or
pre-registered defaults). Wide frames (dates x tickers) in and out.

The layer is a set of candidates, not a set of truths: none of it carries
model weight unless the pre-registered studies in docs/TA_RESULTS.md say so.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .data import PriceData
from .ta_params import P, TAParams

# --------------------------------------------------------------------------- #
# Primitives (Ch.4)
# --------------------------------------------------------------------------- #


def sma(x, n: int):
    return x.rolling(n, min_periods=n).mean()


def ema(x, n: int):
    """EMA with multiplier 2/(n+1) (p82). Not seeded with an SMA; the
    difference decays away within a few multiples of n."""
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def true_range(high, low, close):
    pc = close.shift(1)
    return np.maximum(high - low, np.maximum((high - pc).abs(), (low - pc).abs()))


def atr(high, low, close, n: int = P.atr_n):
    return true_range(high, low, close).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(close, n: int = P.rsi_n):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(dn > 0, 100.0).where(up.notna())


def rel_volume(volume, n: int = P.vol_baseline):
    v = volume.where(volume > 0)
    base = v.shift(1).rolling(n, min_periods=n // 2).median()
    return v / base


def candle_anatomy(o, h, l, c, repaired=None) -> dict:
    rng = h - l
    body = (c - o).abs()
    top, bot = np.maximum(o, c), np.minimum(o, c)
    valid = rng > 0
    if repaired is not None:
        rep = repaired.astype(bool)
        valid = valid & ~rep & ~rep.shift(1, fill_value=False)
    r = rng.where(valid)
    return {
        "body": body, "rng": rng, "upper": h - top, "lower": bot - l, "top": top, "bot": bot,
        "clv": (c - l) / r, "body_signed": (c - o) / r,
        "shadow_bal": ((bot - l) - (h - top)) / r,
        "white": c > o, "black": c < o, "valid": valid,
    }


def macd(close, fast: int = P.macd_fast, slow: int = P.macd_slow, signal: int = P.macd_signal) -> dict:
    line = ema(close, fast) - ema(close, slow)
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return {"macd": line, "signal": sig, "hist": line - sig,
            "macd_pct": line / close, "signal_pct": sig / close, "hist_pct": (line - sig) / close}


def stochastic(high, low, close, n: int = P.stoch_n, d: int = P.stoch_d) -> dict:
    hh = high.rolling(n, min_periods=n).max()
    ll = low.rolling(n, min_periods=n).min()
    k = 100 * (close - ll) / (hh - ll).replace(0, np.nan)
    return {"k": k, "d": k.rolling(d, min_periods=d).mean()}


def williams_r(high, low, close, n: int = P.stoch_n):
    """Exactly %K - 100 (p97-98), so it adds no information as a feature."""
    return stochastic(high, low, close, n)["k"] - 100


def mfi(high, low, close, volume, n: int = P.mfi_n):
    tp = (high + low + close) / 3
    rmf = tp * volume
    pos = rmf.where(tp > tp.shift(1), 0.0)
    neg = rmf.where(tp < tp.shift(1), 0.0)
    ps = pos.rolling(n, min_periods=n).sum()
    ns = neg.rolling(n, min_periods=n).sum()
    out = 100 - 100 / (1 + ps / ns.replace(0, np.nan))
    return out.where(ns > 0, 100.0).where(ps.notna())


def bollinger(close, n: int = P.bb_n, k: float = P.bb_k, pct_window: int = P.bb_pctile_window) -> dict:
    mid = sma(close, n)
    sd = close.rolling(n, min_periods=n).std(ddof=0)
    up, lo = mid + k * sd, mid - k * sd
    width = (up - lo) / mid
    return {"mid": mid, "upper": up, "lower": lo,
            "pctb": (close - lo) / (up - lo).replace(0, np.nan), "width": width,
            "width_pctile": width.rolling(pct_window, min_periods=pct_window // 2).rank(pct=True)}


def adx(high, low, close, n: int = P.adx_n) -> dict:
    up = high.diff()
    dn = -low.diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0)
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = true_range(high, low, close).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    pdi = 100 * plus_dm.ewm(alpha=1 / n, adjust=False, min_periods=n).mean() / tr
    mdi = 100 * minus_dm.ewm(alpha=1 / n, adjust=False, min_periods=n).mean() / tr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return {"adx": dx.ewm(alpha=1 / n, adjust=False, min_periods=n).mean(),
            "plus_di": pdi, "minus_di": mdi}


def obv(close, volume):
    return (np.sign(close.diff()).fillna(0) * volume.fillna(0)).cumsum()


def updown_volume_ratio(close, volume, n: int = P.updown_window):
    """log(volume on up closes / volume on down closes): Dow principle 5 (p132)."""
    d = close.diff()
    up = volume.where(d > 0, 0.0).rolling(n, min_periods=int(n * 0.6)).sum()
    dn = volume.where(d < 0, 0.0).rolling(n, min_periods=int(n * 0.6)).sum()
    return np.log(up / dn.replace(0, np.nan)).where(up > 0)


def volume_trend(volume, fast: int = P.vol_trend_fast, slow: int = P.vol_trend_slow):
    """log(mean volume fast / slow): rallies on shrinking volume (wave 5, p136)."""
    v = volume.where(volume > 0)
    return np.log(v.rolling(fast, min_periods=fast // 2).mean()
                  / v.rolling(slow, min_periods=slow // 2).mean())


def distribution_days(close, volume, n: int = P.distribution_window):
    """Days with higher volume than the day before and a lower close (p75)."""
    d = (volume > volume.shift(1)) & (close < close.shift(1))
    return d.astype(float).rolling(n, min_periods=n).sum()


def cmf(high, low, close, volume, n: int = 20):
    """Chaikin Money Flow (standard formula, not in the book; report only)."""
    rng = (high - low).replace(0, np.nan)
    mfm = ((close - low) - (high - close)) / rng
    return (mfm * volume).rolling(n, min_periods=n).sum() / volume.rolling(n, min_periods=n).sum()


def elder_impulse(close, ema_n: int = P.elder_ema):
    """+1 when the EMA and the MACD histogram both rise, -1 when both fall (p124)."""
    e = ema(close, ema_n)
    h = macd(close)["hist"]
    up = (e > e.shift(1)) & (h > h.shift(1))
    dn = (e < e.shift(1)) & (h < h.shift(1))
    return up.astype(float) - dn.astype(float)


def rsi_range(close, n: int = P.rsi_n, window: int = P.rsi_range_window) -> dict:
    """RSI's own range: bull markets hold 40-80, bear markets 20-60 (p99-102)."""
    r = rsi(close, n)
    lo = r.rolling(window, min_periods=window // 2).min()
    hi = r.rolling(window, min_periods=window // 2).max()
    return {"rsi": r, "floor": lo, "ceil": hi, "mid": (lo + hi) / 2}


# --------------------------------------------------------------------------- #
# Causal pivots (zigzag), Dow state, Fibonacci retracement (Ch.3, Ch.6)
# --------------------------------------------------------------------------- #

def _theta(high, low, close, k: float, floor: float):
    a = atr(high, low, close)
    return np.maximum(floor, (k * a / close).fillna(floor))


def zigzag(high: np.ndarray, low: np.ndarray, close: np.ndarray, theta: np.ndarray) -> pd.DataFrame:
    """Swing pivots confirmed causally.

    A swing high at bar p is *confirmed* on the first later bar t whose close
    is at least theta[t] below the running maximum High since the last
    confirmed low (and symmetrically for lows). Only `confirm_pos` may be used
    by anything that runs at time t. Returns columns pivot_pos, price, kind
    (+1 high, -1 low), confirm_pos.
    """
    n = len(close)
    rows = []
    ok = ~(np.isnan(high) | np.isnan(low) | np.isnan(close))
    idx = np.flatnonzero(ok)
    if len(idx) < 3:
        return pd.DataFrame(columns=["pivot_pos", "price", "kind", "confirm_pos"])
    t0 = idx[0]
    mode = 0
    rmax, rmax_p = high[t0], t0
    rmin, rmin_p = low[t0], t0
    for t in idx[1:]:
        th = theta[t] if np.isfinite(theta[t]) else 0.05
        if mode >= 0 and high[t] > rmax:
            rmax, rmax_p = high[t], t
        if mode <= 0 and low[t] < rmin:
            rmin, rmin_p = low[t], t
        if mode >= 0 and close[t] <= rmax * (1 - th) and rmax_p < t:
            rows.append((rmax_p, rmax, 1, t))
            mode = -1
            seg = slice(rmax_p + 1, t + 1)
            lows = low[seg]
            j = int(np.nanargmin(lows))
            rmin, rmin_p = lows[j], rmax_p + 1 + j
            continue
        if mode <= 0 and close[t] >= rmin * (1 + th) and rmin_p < t:
            rows.append((rmin_p, rmin, -1, t))
            mode = 1
            seg = slice(rmin_p + 1, t + 1)
            highs = high[seg]
            j = int(np.nanargmax(highs))
            rmax, rmax_p = highs[j], rmin_p + 1 + j
    return pd.DataFrame(rows, columns=["pivot_pos", "price", "kind", "confirm_pos"])


def zigzag_all(data: PriceData, scale: str = "swing", params: TAParams = P) -> dict[str, pd.DataFrame]:
    h, l, c = _hlc(data)
    k, floor = ((params.swing_atr_k, params.swing_min) if scale == "swing"
                else (params.major_atr_k, params.major_min))
    th = _theta(h, l, c, k, floor)
    return {t: zigzag(h[t].to_numpy(float), l[t].to_numpy(float), c[t].to_numpy(float),
                      th[t].to_numpy(float)) for t in c.columns}


def _hlc(data: PriceData):
    c = data.close
    h = data.high if data.high is not None else c
    l = data.low if data.low is not None else c
    return h, l, c


def pivot_state(pivots: dict[str, pd.DataFrame], index: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    """As of each date: the last two confirmed highs and lows (price and bar)."""
    n = len(index)
    keys = ["last_hi", "prev_hi", "last_lo", "prev_lo", "last_hi_pos", "last_lo_pos",
            "prev_hi_pos", "prev_lo_pos"]
    out = {k: {} for k in keys}
    for tk, pv in pivots.items():
        arr = {k: np.full(n, np.nan) for k in keys}
        hi, lo = [], []
        for row in pv.sort_values("confirm_pos").itertuples():
            (hi if row.kind == 1 else lo).append((row.price, row.pivot_pos))
            cp = int(row.confirm_pos)
            if len(hi) >= 1:
                arr["last_hi"][cp], arr["last_hi_pos"][cp] = hi[-1]
            if len(hi) >= 2:
                arr["prev_hi"][cp], arr["prev_hi_pos"][cp] = hi[-2]
            if len(lo) >= 1:
                arr["last_lo"][cp], arr["last_lo_pos"][cp] = lo[-1]
            if len(lo) >= 2:
                arr["prev_lo"][cp], arr["prev_lo_pos"][cp] = lo[-2]
        for k in keys:
            out[k][tk] = pd.Series(arr[k], index=index).ffill()
    return {k: pd.DataFrame(v, index=index) for k, v in out.items()}


def dow_state(ps: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """+1 higher highs and higher lows, -1 lower highs and lower lows, else 0 (p128-133)."""
    up = (ps["last_hi"] > ps["prev_hi"]) & (ps["last_lo"] > ps["prev_lo"])
    dn = (ps["last_hi"] < ps["prev_hi"]) & (ps["last_lo"] < ps["prev_lo"])
    st = up.astype(float) - dn.astype(float)
    return st.where(ps["prev_lo"].notna() & ps["prev_hi"].notna())


def fib_retracement(ps: dict[str, pd.DataFrame], high: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    """Depth of the current pullback within the up-leg from the last confirmed
    swing low: (Hrun - C) / (Hrun - low), Hrun = highest high since that low's
    bar. 0 at a new high, 0.618 at the book's last-chance level (p148-150)."""
    out = {}
    lo_pos = ps["last_lo_pos"]
    lo_px = ps["last_lo"]
    for tk in close.columns:
        h = high[tk].to_numpy(float)
        c = close[tk].to_numpy(float)
        lp = lo_pos[tk].to_numpy(float)
        lv = lo_px[tk].to_numpy(float)
        res = np.full(len(c), np.nan)
        cur, hrun = -1, np.nan
        for t in range(len(c)):
            if np.isnan(lp[t]) or np.isnan(c[t]):
                continue
            p = int(lp[t])
            if p != cur:
                cur = p
                hrun = np.nanmax(h[p:t + 1])
            elif not np.isnan(h[t]):
                hrun = max(hrun, h[t])
            den = hrun - lv[t]
            if den > 0:
                res[t] = min(max((hrun - c[t]) / den, 0.0), 1.5)
        out[tk] = res
    return pd.DataFrame(out, index=close.index)


# --------------------------------------------------------------------------- #
# Support / resistance zones (p46-52)
# --------------------------------------------------------------------------- #

def sr_zones(prices: np.ndarray, kinds: np.ndarray, positions: np.ndarray,
             halfwidth: float) -> list[dict]:
    """Merge pivot prices into zones: sorted, greedily joined while within
    `halfwidth` (a fraction) of the running zone mean. Highs and lows are
    pooled, so an old top can act as later support (role reversal, p51)."""
    order = np.argsort(prices)
    zones: list[dict] = []
    for i in order:
        p = prices[i]
        if zones and abs(p / zones[-1]["level"] - 1) <= halfwidth:
            z = zones[-1]
            z["members"].append(p)
            z["level"] = float(np.mean(z["members"]))
            z["touches"] += 1
            z["kinds"].add(int(kinds[i]))
            z["last_pos"] = max(z["last_pos"], int(positions[i]))
        else:
            zones.append({"level": float(p), "members": [p], "touches": 1,
                          "kinds": {int(kinds[i])}, "last_pos": int(positions[i])})
    for z in zones:
        z["lo"], z["hi"] = min(z["members"]), max(z["members"])
        z["role_reversal"] = len(z["kinds"]) > 1
        del z["members"]
    return zones


def sr_features(pivots: dict[str, pd.DataFrame], data: PriceData, atr_: pd.DataFrame,
                dates: pd.DatetimeIndex, params: TAParams = P) -> dict[str, pd.DataFrame]:
    """Distance (in ATRs, capped at 10) to the nearest zone above and below."""
    c = data.close
    pos_of = {d: i for i, d in enumerate(c.index)}
    res = pd.DataFrame(np.nan, index=c.index, columns=c.columns)
    sup = res.copy()
    for tk, pv in pivots.items():
        if pv.empty:
            continue
        cp = pv["confirm_pos"].to_numpy()
        pp = pv["pivot_pos"].to_numpy()
        px = pv["price"].to_numpy(float)
        kd = pv["kind"].to_numpy()
        cc = c[tk].to_numpy(float)
        aa = atr_[tk].to_numpy(float)
        for d in dates:
            t = pos_of.get(d)
            if t is None or np.isnan(cc[t]) or np.isnan(aa[t]) or aa[t] <= 0:
                continue
            m = (cp <= t) & (pp >= t - params.zone_lookback)
            if not m.any():
                res.iat[t, c.columns.get_loc(tk)] = 10.0
                sup.iat[t, c.columns.get_loc(tk)] = 10.0
                continue
            hw = max(params.zone_halfwidth_min, params.zone_halfwidth_atr * aa[t] / cc[t])
            zones = sr_zones(px[m], kd[m], pp[m], hw)
            above = [z["level"] for z in zones if z["level"] > cc[t]]
            below = [z["level"] for z in zones if z["level"] <= cc[t]]
            j = c.columns.get_loc(tk)
            res.iat[t, j] = min((min(above) - cc[t]) / aa[t], 10.0) if above else 10.0
            sup.iat[t, j] = min((cc[t] - max(below)) / aa[t], 10.0) if below else 10.0
    return {"dist_res_atr": res, "dist_sup_atr": sup}


# --------------------------------------------------------------------------- #
# Event detectors. Each returns a long table:
#   ticker, date, kind, direction, level, target, stop, strength, vol_confirmed
# --------------------------------------------------------------------------- #

_EV_COLS = ["ticker", "date", "kind", "direction", "level", "target", "stop", "strength",
            "vol_confirmed"]


def _ev(rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=_EV_COLS) if rows else pd.DataFrame(columns=_EV_COLS)


def breakouts(data: PriceData, params: TAParams = P) -> pd.DataFrame:
    """Valid breakouts of the 63-day channel: first close above the prior
    channel high, then within 10 days either a close 3% beyond the level or
    three consecutive closes beyond it (p66, p12). Mirror for breakdowns."""
    h, l, c = _hlc(data)
    rv = rel_volume(data.volume) if data.volume is not None else None
    n = params.breakout_channel
    hi = h.shift(1).rolling(n, min_periods=n).max()
    lo = l.shift(1).rolling(n, min_periods=n).min()
    rows = []
    for tk in c.columns:
        cc, H, L = c[tk].to_numpy(float), hi[tk].to_numpy(float), lo[tk].to_numpy(float)
        v = rv[tk].to_numpy(float) if rv is not None else np.full(len(cc), np.nan)
        for direction, lvl in ((1, H), (-1, L)):
            beyond = (cc > lvl) if direction == 1 else (cc < lvl)
            t = 1
            while t < len(cc):
                if beyond[t] and not beyond[t - 1] and np.isfinite(lvl[t]):
                    level, s, run = lvl[t], t, 0
                    for u in range(s, min(s + 11, len(cc))):
                        ok = cc[u] > level if direction == 1 else cc[u] < level
                        run = run + 1 if ok else 0
                        far = (cc[u] >= level * (1 + params.valid_break_pct) if direction == 1
                               else cc[u] <= level * (1 - params.valid_break_pct))
                        if far or run >= params.valid_break_days:
                            vmax = np.nanmax(v[s:u + 1]) if np.isfinite(v[s:u + 1]).any() else np.nan
                            rows.append((tk, c.index[u], "breakout", direction, level, np.nan,
                                         np.nan, float(abs(cc[u] / level - 1)),
                                         bool(vmax >= params.vol_expansion)))
                            t = u
                            break
                t += 1
    return _ev(rows)


def gaps(data: PriceData, atr_: pd.DataFrame, params: TAParams = P) -> pd.DataFrame:
    """Price gaps (p70): an up gap when today's low is above yesterday's high.
    Classified on the gap day with information available then (p71-74):
    exhaustion (extended move + ~2x volume), breakaway (out of a tight base on
    volume), runaway (inside an existing strong move), else common. Also
    records when (if ever) the gap is filled."""
    if not data.has_ohlc:
        return _ev([])
    h, l, c = data.high, data.low, data.close
    rep = data.repaired if data.repaired is not None else pd.DataFrame(False, index=c.index, columns=c.columns)
    rv = rel_volume(data.volume) if data.volume is not None else pd.DataFrame(np.nan, index=c.index, columns=c.columns)
    sma20 = sma(c, 20)
    rng20 = h.rolling(20).max().shift(1) - l.rolling(20).min().shift(1)
    ret20 = c.shift(1) / c.shift(21) - 1
    sig20 = (c / c.shift(1) - 1).rolling(20).std().shift(1) * np.sqrt(20)
    hi20, lo20 = h.shift(1).rolling(20).max(), l.shift(1).rolling(20).min()
    rows = []
    for tk in c.columns:
        H, L, C = h[tk].to_numpy(float), l[tk].to_numpy(float), c[tk].to_numpy(float)
        A = atr_[tk].shift(1).to_numpy(float)
        R = rep[tk].to_numpy(bool)
        V = rv[tk].to_numpy(float)
        for t in range(1, len(C)):
            if R[t] or R[t - 1] or not np.isfinite(A[t]) or A[t] <= 0:
                continue
            if L[t] > H[t - 1]:
                d, g, edge = 1, (L[t] - H[t - 1]) / A[t], H[t - 1]
            elif H[t] < L[t - 1]:
                d, g, edge = -1, (L[t - 1] - H[t]) / A[t], L[t - 1]
            else:
                continue
            if g < params.gap_min_atr:
                continue
            ext = d * (C[t - 1] - sma20[tk].iat[t - 1]) > 3 * A[t]
            vol = V[t] if np.isfinite(V[t]) else 0.0
            if ext and vol >= params.exhaustion_vol_mult:
                kind = "exhaustion"
            elif rng20[tk].iat[t] <= 2.5 * A[t] and vol >= params.vol_expansion and (
                    (d == 1 and C[t] > hi20[tk].iat[t]) or (d == -1 and C[t] < lo20[tk].iat[t])):
                kind = "breakaway"
            elif d * ret20[tk].iat[t] > 1.5 * sig20[tk].iat[t] and vol >= 1.0:
                kind = "runaway"
            else:
                kind = "common"
            fill = np.nan
            for u in range(t + 1, len(C)):
                if (d == 1 and L[u] <= edge) or (d == -1 and H[u] >= edge):
                    fill = u
                    break
            rows.append((tk, c.index[t], f"gap_{kind}", d, edge,
                         c.index[int(fill)] if np.isfinite(fill) else pd.NaT, np.nan,
                         float(g), bool(vol >= params.vol_expansion)))
    out = _ev(rows)
    return out.rename(columns={"target": "filled_on"})


def islands(gap_table: pd.DataFrame, data: PriceData, max_len: int = 10) -> pd.DataFrame:
    """Island cluster (p74): a gap one way, then within 10 bars a gap the other
    way that leaves the bars in between isolated. Dated on the second gap."""
    rows = []
    if gap_table.empty:
        return _ev(rows)
    pos = {d: i for i, d in enumerate(data.close.index)}
    for tk, g in gap_table.groupby("ticker"):
        g = g.sort_values("date")
        recs = list(g.itertuples())
        for i, a in enumerate(recs):
            for b in recs[i + 1:]:
                gap_len = pos[b.date] - pos[a.date]
                if gap_len > max_len:
                    break
                if b.direction == -a.direction:
                    rows.append((tk, b.date, "island", -a.direction, a.level, np.nan, np.nan,
                                 float(gap_len), bool(b.vol_confirmed)))
                    break
    return _ev(rows)


def candle_patterns(data: PriceData, params: TAParams = P) -> pd.DataFrame:
    """Chapter 2 candle patterns, each dated on its confirmation bar.

    Bullish (+1): hammer, inverted hammer, bullish engulfing, piercing,
    bullish harami, morning star, doji at a bottom. Bearish (-1): hanging man,
    shooting star, bearish engulfing, dark cloud cover (non-book mirror of
    piercing), bearish harami, evening star, doji at a top.
    """
    if not data.has_ohlc:
        return _ev([])
    o, h, l, c = data.open, data.high, data.low, data.close
    a = candle_anatomy(o, h, l, c, data.repaired)
    B, R, US, LS = a["body"], a["rng"], a["upper"], a["lower"]
    W, K, ok = a["white"], a["black"], a["valid"]
    sh = lambda x, k: x.shift(k)  # noqa: E731
    lag = params.candle_trend_lag
    down = c.shift(1) < c.shift(1 + lag)     # trend into the first bar of the pattern
    up = c.shift(1) > c.shift(1 + lag)
    down2, up2 = c.shift(2) < c.shift(2 + lag), c.shift(2) > c.shift(2 + lag)
    down3, up3 = c.shift(3) < c.shift(3 + lag), c.shift(3) > c.shift(3 + lag)
    long_body = B > params.long_body_mult * B.shift(1).rolling(params.long_body_window).mean()
    small_body = B <= params.small_body * R
    doji = (B <= params.doji_body * R) & ok
    mid = (o + c) / 2
    rv = rel_volume(data.volume) if data.volume is not None else None
    k2 = params.shadow_body_ratio
    ss, sb = params.small_shadow, params.small_body
    hammer_shape = (LS >= k2 * B) & (US <= ss * R) & ok
    inv_shape = (US >= k2 * B) & (LS <= ss * R) & (B <= sb * R) & ok
    nxt_ok = sh(ok, 0)
    pats = {
        # single candles confirmed by the next bar (dated t)
        "hammer": (sh(hammer_shape, 1) & down2 & (o > c.shift(1)) & (c > o) & nxt_ok, 1),
        "hanging_man": (sh(hammer_shape, 1) & up2 & (c < c.shift(1)) & nxt_ok, -1),
        "inverted_hammer": (sh(inv_shape, 1) & down2 & W & nxt_ok, 1),
        "shooting_star": (sh(inv_shape, 1) & up2 & (o.shift(1) > c.shift(2))
                          & (K | ((o < c.shift(1)) & (c < c.shift(1)))) & nxt_ok, -1),
        # two-candle patterns (dated t)
        "bullish_engulfing": (down & (K.shift(1) | doji.shift(1)) & W & (o < c.shift(1))
                              & (c > o.shift(1)) & ok & ok.shift(1, fill_value=False), 1),
        "bearish_engulfing": (up & (W.shift(1) | doji.shift(1)) & K & (o > c.shift(1))
                              & (c < o.shift(1)) & ok & ok.shift(1, fill_value=False), -1),
        "piercing": (down & K.shift(1) & long_body.shift(1) & W & (o < l.shift(1))
                     & (c > mid.shift(1)) & (c < o.shift(1)) & ok & ok.shift(1, fill_value=False), 1),
        "dark_cloud": (up & W.shift(1) & long_body.shift(1) & K & (o > h.shift(1))
                       & (c < mid.shift(1)) & (c > o.shift(1)) & ok & ok.shift(1, fill_value=False), -1),
        # haramis confirmed by the next bar (dated t)
        "bearish_harami": (up2 & W.shift(2) & long_body.shift(2) & K.shift(1)
                           & (o.shift(1) < c.shift(2)) & (c.shift(1) > o.shift(2))
                           & (c < c.shift(1)) & ok & ok.shift(1, fill_value=False), -1),
        "bullish_harami": (down2 & K.shift(2) & long_body.shift(2) & W.shift(1)
                           & (o.shift(1) > c.shift(2)) & (c.shift(1) < o.shift(2))
                           & (c > c.shift(1)) & ok & ok.shift(1, fill_value=False), 1),
        # three-candle stars (dated t)
        "evening_star": (up2 & W.shift(2) & long_body.shift(2) & small_body.shift(1)
                         & (np.minimum(o, c).shift(1) > c.shift(2)) & K & (c <= mid.shift(2))
                         & ok & ok.shift(1, fill_value=False) & ok.shift(2, fill_value=False), -1),
        "morning_star": (down2 & K.shift(2) & long_body.shift(2) & small_body.shift(1)
                         & (np.maximum(o, c).shift(1) < c.shift(2)) & W & (c >= mid.shift(2))
                         & (o > np.maximum(o, c).shift(1))
                         & ok & ok.shift(1, fill_value=False) & ok.shift(2, fill_value=False), 1),
    }
    # Doji: significant only where rare and in context (p40-42); dated on the
    # next bar if it moves the reversal way.
    rare = doji.astype(float).rolling(params.doji_rare_window).mean().shift(1) < params.doji_rare_share
    top_ctx = up2 & (W.shift(2) & long_body.shift(2) | (rsi(c).shift(1) > params.rsi_overbought))
    bot_ctx = down2 & (K.shift(2) & long_body.shift(2) | (rsi(c).shift(1) < params.rsi_oversold))
    pats["doji_top"] = (doji.shift(1, fill_value=False) & rare.shift(0) & top_ctx & (c < c.shift(1)), -1)
    pats["doji_bottom"] = (doji.shift(1, fill_value=False) & rare & bot_ctx & (c > c.shift(1)), 1)
    harami_cross = doji.shift(1, fill_value=False)

    rows = []
    for name, (mask, d) in pats.items():
        m = mask.fillna(False).astype(bool)
        for tk in c.columns:
            for t in np.flatnonzero(m[tk].to_numpy()):
                vol = rv[tk].iat[t - 1] if rv is not None and t >= 1 else np.nan
                kind = name
                if name.endswith("harami") and bool(harami_cross[tk].iat[t]):
                    kind = name + "_cross"
                rows.append((tk, c.index[t], kind, d, c[tk].iat[t], np.nan, np.nan,
                             float(vol) if np.isfinite(vol) else np.nan,
                             bool(np.isfinite(vol) and vol >= params.vol_expansion)))
    return _ev(rows)


def _pivot_list(pv: pd.DataFrame) -> list:
    return list(pv.sort_values("pivot_pos").itertuples(index=False))


def double_tops_bottoms(pivots: dict[str, pd.DataFrame], data: PriceData,
                        params: TAParams = P) -> pd.DataFrame:
    """Double top/bottom (p62-69): peaks within 3%, a trough at least 10%
    below, at least a month apart, triggered by a valid break of the trough
    (3% or three closes, p66) within 42 days. Bottoms also need volume on the
    break ("volume is more important", p68)."""
    h, l, c = _hlc(data)
    rv = rel_volume(data.volume) if data.volume is not None else None
    rows = []
    for tk, pv in pivots.items():
        pl = _pivot_list(pv)
        cc = c[tk].to_numpy(float)
        hh, ll = h[tk].to_numpy(float), l[tk].to_numpy(float)
        for i in range(2, len(pl)):
            p1, tr, p2 = pl[i - 2], pl[i - 1], pl[i]
            if not (p1.kind == p2.kind == -tr.kind):
                continue
            d = -1 if p1.kind == 1 else 1           # top -> bearish, bottom -> bullish
            a, b = int(p1.pivot_pos), int(p2.pivot_pos)
            if b - a < (params.double_min_sep if d == -1 else params.double_min_sep - 1):
                continue
            if abs(p2.price / p1.price - 1) > params.double_peak_tol:
                continue
            depth = (p1.price - tr.price) / p1.price if d == -1 else (tr.price - p1.price) / p1.price
            if depth < params.double_min_depth:
                continue
            lb = max(0, a - 126)
            if d == -1 and not (hh[a] >= np.nanmax(hh[lb:a + 1]) and cc[a] > cc[lb]):
                continue
            if d == 1 and not (ll[a] <= np.nanmin(ll[lb:a + 1]) and cc[a] < cc[lb]):
                continue
            ext = max(p1.price, p2.price) if d == -1 else min(p1.price, p2.price)
            start = int(p2.confirm_pos)
            run = 0
            for u in range(start, min(start + 43, len(cc))):
                if (d == -1 and cc[u] > ext) or (d == 1 and cc[u] < ext):
                    break
                beyond = cc[u] < tr.price if d == -1 else cc[u] > tr.price
                run = run + 1 if beyond else 0
                far = (cc[u] <= tr.price * (1 - params.valid_break_pct) if d == -1
                       else cc[u] >= tr.price * (1 + params.valid_break_pct))
                if far or run >= params.valid_break_days:
                    vol = rv[tk].iat[u] if rv is not None else np.nan
                    vc = bool(np.isfinite(vol) and vol >= params.vol_expansion)
                    if d == 1 and not vc:
                        break
                    target = tr.price - d * -1 * abs(p1.price - tr.price) if False else (
                        tr.price - abs(p1.price - tr.price) if d == -1 else tr.price + abs(p1.price - tr.price))
                    rows.append((tk, c.index[u], "double_top" if d == -1 else "double_bottom", d,
                                 tr.price, target, ext, float(depth), vc))
                    break
    return _ev(rows)


def head_shoulders(pivots: dict[str, pd.DataFrame], data: PriceData,
                   params: TAParams = P) -> pd.DataFrame:
    """Head and shoulders top and inverse (p52-62): five alternating swing
    pivots, head beyond both shoulders, shoulders within 10% of head height,
    a prior trend, and a valid break of the (sloped) neckline within 30 days.
    The inverse pattern needs breakout volume ("absolutely required", p59)."""
    h, l, c = _hlc(data)
    rv = rel_volume(data.volume) if data.volume is not None else None
    rows = []
    for tk, pv in pivots.items():
        pl = _pivot_list(pv)
        cc = c[tk].to_numpy(float)
        hh, ll = h[tk].to_numpy(float), l[tk].to_numpy(float)
        for i in range(4, len(pl)):
            s1, n1, hd, n2, s2 = pl[i - 4:i + 1]
            if not (s1.kind == hd.kind == s2.kind == -n1.kind == -n2.kind):
                continue
            top = s1.kind == 1
            sign = 1 if top else -1
            if not (sign * hd.price > sign * s1.price and sign * hd.price > sign * s2.price):
                continue
            x1, x2 = int(n1.pivot_pos), int(n2.pivot_pos)
            slope = (n2.price - n1.price) / max(x2 - x1, 1)
            neck_at = lambda t: n1.price + slope * (t - x1)  # noqa: E731
            height = sign * (hd.price - neck_at(int(hd.pivot_pos)))
            if height <= 0 or abs(s1.price - s2.price) > params.hs_shoulder_tol * height:
                continue
            a = int(s1.pivot_pos)
            lb = max(0, a - 126)
            if top and not (hh[a] >= np.nanmax(hh[lb:a + 1])):
                continue
            if not top and not (ll[a] <= np.nanmin(ll[lb:a + 1])):
                continue
            start, run = int(s2.confirm_pos), 0
            for u in range(start, min(start + 31, len(cc))):
                nk = neck_at(u)
                beyond = cc[u] < nk if top else cc[u] > nk
                run = run + 1 if beyond else 0
                far = (cc[u] <= nk * (1 - params.valid_break_pct) if top
                       else cc[u] >= nk * (1 + params.valid_break_pct))
                if far or run >= params.valid_break_days:
                    vol = rv[tk].iat[u] if rv is not None else np.nan
                    vc = bool(np.isfinite(vol) and vol >= params.vol_expansion)
                    if not top and not vc:
                        break
                    rows.append((tk, c.index[u], "head_shoulders" if top else "inverse_hs",
                                 -sign, nk, nk - sign * height, hd.price,
                                 float(np.sign(slope)), vc))
                    break
    return _ev(rows)


def rounded(data: PriceData, window: int = 126, every: int = 5) -> pd.DataFrame:
    """Rounded bottom / top (p69-70), proxied by a quadratic fit to log price
    over 126 days (pre-registered proxy; the book gives no rule): curvature of
    the right sign, the turning point in the middle third, R^2 >= 0.6, a
    U-shaped (bottom) or inverted (top) volume profile, and the first close
    beyond the window's left rim. Evaluated every `every` days for speed."""
    c = data.close
    v = data.volume
    x = np.arange(window, dtype=float)
    X = np.vstack([np.ones(window), x, x ** 2]).T
    proj = np.linalg.pinv(X)                       # 3 x window
    rows = []
    for tk in c.columns:
        y = np.log(c[tk].to_numpy(float))
        lv = np.log(v[tk].where(v[tk] > 0).to_numpy(float)) if v is not None else None
        last_event = -10 ** 9
        for t in range(window, len(y), every):
            seg = y[t - window + 1:t + 1]
            if np.isnan(seg).any():
                continue
            b = proj @ seg
            fit = X @ b
            ss = ((seg - seg.mean()) ** 2).sum()
            r2 = 1 - ((seg - fit) ** 2).sum() / ss if ss > 0 else 0
            if r2 < 0.6 or b[2] == 0:
                continue
            vertex = -b[1] / (2 * b[2])
            if not (window / 3 <= vertex <= 2 * window / 3):
                continue
            d = 1 if b[2] > 0 else -1
            if lv is not None:
                vs = lv[t - window + 1:t + 1]
                if np.isnan(vs).any() or np.sign((proj @ vs)[2]) != d:
                    continue
            rim = seg[0]
            if (d == 1 and seg[-1] > rim) or (d == -1 and seg[-1] < rim):
                if t - last_event > window // 2:
                    rows.append((tk, c.index[t], "rounded_bottom" if d == 1 else "rounded_top", d,
                                 float(np.exp(rim)), np.nan, np.nan, float(r2), True))
                    last_event = t
    return _ev(rows)


def divergences(pivots: dict[str, pd.DataFrame], data: PriceData, indicator: pd.DataFrame,
                name: str, min_sep: int = 10, max_sep: int = 60, tol: float = 0.01) -> pd.DataFrame:
    """Price/indicator divergence (p91-93, 95, 98, 105, 108), dated on the
    confirmation of the second pivot. Strong: price makes a lower low (higher
    high) while the indicator does not. Moderate: price makes a roughly equal
    low (within 1%) while the indicator rises."""
    rows = []
    c = data.close
    for tk, pv in pivots.items():
        ind = indicator[tk].to_numpy(float)
        for kind in (-1, 1):
            sub = pv[pv["kind"] == kind].sort_values("pivot_pos")
            prev = None
            for r in sub.itertuples(index=False):
                if prev is not None:
                    gap = int(r.pivot_pos - prev.pivot_pos)
                    i1, i2 = ind[int(prev.pivot_pos)], ind[int(r.pivot_pos)]
                    if min_sep <= gap <= max_sep and np.isfinite(i1) and np.isfinite(i2):
                        if kind == -1:          # lows -> bullish divergence
                            strong = r.price < prev.price and i2 > i1
                            moderate = abs(r.price / prev.price - 1) <= tol and i2 > i1
                            d = 1
                        else:                   # highs -> bearish divergence
                            strong = r.price > prev.price and i2 < i1
                            moderate = abs(r.price / prev.price - 1) <= tol and i2 < i1
                            d = -1
                        if strong or moderate:
                            rows.append((tk, c.index[int(r.confirm_pos)], f"div_{name}", d, r.price,
                                         np.nan, prev.price, 1.0 if strong else 0.5, False))
                prev = r
    return _ev(rows)


def elliott_proxies(pivots: dict[str, pd.DataFrame], data: PriceData, ps: dict, retr: pd.DataFrame,
                    params: TAParams = P) -> pd.DataFrame:
    """Mechanical stand-ins for the book's Elliott trades (p150-156). They test
    "breakout after a higher low" and "pullback in an uptrend", not wave
    counting, which the book itself calls subjective (p150).

    * breakout_123 (wave 3 emerging, p154): low L0, high H1, higher low L2
      retracing 38.2-78.6% of the first leg; event on the first close above H1.
    * pullback_resume (wave-4 entry / "holy grail", p150, p170): Dow uptrend,
      price above a rising 50/200 structure, a 23.6-61.8% retracement in the
      last 10 days, then a close above the prior 5-day high.
    * wave5_exhaust (p136, p152): a higher swing high made on shrinking volume,
      then the first close below the last swing low.
    """
    h, l, c = _hlc(data)
    rows = []
    for tk, pv in pivots.items():
        pl = _pivot_list(pv)
        cc = c[tk].to_numpy(float)
        for i in range(2, len(pl)):
            a, b, d2 = pl[i - 2], pl[i - 1], pl[i]
            if a.kind == -1 and b.kind == 1 and d2.kind == -1 and d2.price > a.price:
                rr = (b.price - d2.price) / (b.price - a.price)
                lo_r, hi_r = params.wave2_retr_range
                if lo_r <= rr <= hi_r:
                    for u in range(int(d2.confirm_pos), min(int(d2.confirm_pos) + 63, len(cc))):
                        if cc[u] < d2.price:
                            break
                        if cc[u] > b.price:
                            leg = b.price - a.price
                            rows.append((tk, c.index[u], "breakout_123", 1, b.price,
                                         d2.price + params.fib_multiples[0] * leg, d2.price,
                                         float(rr), False))
                            break
    st = dow_state(ps)
    s50, s200 = sma(c, 50), sma(c, 200)
    lo_r, hi_r = params.pullback_retr_range
    in_band = ((retr >= lo_r) & (retr <= hi_r)).astype(float).rolling(10, min_periods=1).max() > 0
    cond = (st == 1) & (c > s200) & (s50 > s200) & in_band & (c > h.shift(1).rolling(5).max())
    first = cond & ~cond.shift(1, fill_value=False)
    for tk in c.columns:
        for t in np.flatnonzero(first[tk].to_numpy()):
            stop = ps["last_hi"][tk].iat[t] - 0.618 * (ps["last_hi"][tk].iat[t] - ps["last_lo"][tk].iat[t])
            rows.append((tk, c.index[t], "pullback_resume", 1, c[tk].iat[t], np.nan, stop,
                         float(retr[tk].iat[t]) if np.isfinite(retr[tk].iat[t]) else np.nan, False))
    if data.volume is not None:
        vt = volume_trend(data.volume)
        for tk, pv in pivots.items():
            highs = pv[pv["kind"] == 1].sort_values("pivot_pos")
            lows = pv[pv["kind"] == -1].sort_values("confirm_pos")
            cc = c[tk].to_numpy(float)
            prev = None
            for r in highs.itertuples(index=False):
                if prev is not None and r.price > prev.price and vt[tk].iat[int(r.pivot_pos)] < 0:
                    lo_before = lows[lows["confirm_pos"] <= r.confirm_pos]
                    if not lo_before.empty:
                        lvl = lo_before["price"].iat[-1]
                        for u in range(int(r.confirm_pos), min(int(r.confirm_pos) + 63, len(cc))):
                            if cc[u] > r.price:
                                break
                            if cc[u] < lvl:
                                rows.append((tk, c.index[u], "wave5_exhaust", -1, lvl, np.nan,
                                             r.price, float(vt[tk].iat[int(r.pivot_pos)]), False))
                                break
                prev = r
    return _ev(rows)


def oscillator_events(data: PriceData, params: TAParams = P) -> pd.DataFrame:
    """RSI re-cross of 30/70 (p90-91), stochastic %K/%D cross inside the
    20/80 zones (p94), MACD signal-line cross weighted by its distance from
    zero (p104)."""
    h, l, c = _hlc(data)
    r = rsi(c)
    st = stochastic(h, l, c)
    m = macd(c)
    dist = (m["macd_pct"].abs() / m["macd_pct"].abs().rolling(252, min_periods=60).median()).clip(upper=2)
    defs = {
        "rsi_recross": ((r > params.rsi_oversold) & (r.shift(1) <= params.rsi_oversold),
                        (r < params.rsi_overbought) & (r.shift(1) >= params.rsi_overbought), None),
        "stoch_cross": ((st["k"] > st["d"]) & (st["k"].shift(1) <= st["d"].shift(1)) & (st["k"].shift(1) < params.stoch_lo),
                        (st["k"] < st["d"]) & (st["k"].shift(1) >= st["d"].shift(1)) & (st["k"].shift(1) > params.stoch_hi), None),
        "macd_cross": ((m["hist"] > 0) & (m["hist"].shift(1) <= 0),
                       (m["hist"] < 0) & (m["hist"].shift(1) >= 0), dist),
    }
    rows = []
    for name, (bull, bear, w) in defs.items():
        for d, mask in ((1, bull), (-1, bear)):
            mk = mask.fillna(False)
            for tk in c.columns:
                for t in np.flatnonzero(mk[tk].to_numpy()):
                    s = float(w[tk].iat[t]) if w is not None and np.isfinite(w[tk].iat[t]) else 1.0
                    rows.append((tk, c.index[t], name, d, c[tk].iat[t], np.nan, np.nan, s, False))
    return _ev(rows)


def climax_volume(data: PriceData, params: TAParams = P) -> pd.DataFrame:
    """"Big volume kills moves. Climax blow-offs ... lead to sideways action"
    (p163): volume above 3x its 63-day median with a move beyond 2 sigma."""
    if data.volume is None:
        return _ev([])
    c, v = data.close, data.volume
    r = c / c.shift(1) - 1
    sig = r.rolling(63, min_periods=40).std().shift(1)
    big = (v > params.climax_vol_mult * v.shift(1).rolling(63, min_periods=40).median()) & (r.abs() > 2 * sig)
    rows = []
    for tk in c.columns:
        for t in np.flatnonzero(big[tk].fillna(False).to_numpy()):
            rows.append((tk, c.index[t], "climax", int(np.sign(r[tk].iat[t])), c[tk].iat[t],
                         np.nan, np.nan, float(abs(r[tk].iat[t]) / sig[tk].iat[t]), True))
    return _ev(rows)


def first_sharp_dip(data: PriceData, atr_: pd.DataFrame) -> pd.DataFrame:
    """"The first sharp dip always finds buyers" (p163): a fall of 2 ATR within
    5 days after 63 straight days above the 50-day average."""
    c = data.close
    above = (c > sma(c, 50)).astype(float)
    streak = above.groupby((above != above.shift()).cumsum(), axis=0).cumsum() if False else None
    run = above.copy()
    for tk in c.columns:
        a = above[tk].to_numpy()
        out = np.zeros(len(a))
        for i in range(len(a)):
            out[i] = (out[i - 1] + 1) if (a[i] == 1 and i > 0) else float(a[i] == 1)
        run[tk] = out
    dip = c <= c.rolling(5).max() - 2 * atr_
    cond = dip & (run.shift(5) >= 63)
    first = cond & ~cond.rolling(21, min_periods=1).max().shift(1).fillna(0).astype(bool)
    rows = []
    for tk in c.columns:
        for t in np.flatnonzero(first[tk].fillna(False).to_numpy()):
            rows.append((tk, c.index[t], "first_dip", 1, c[tk].iat[t], np.nan, np.nan, np.nan, False))
    del streak
    return _ev(rows)


# --------------------------------------------------------------------------- #
# Event encoding
# --------------------------------------------------------------------------- #

def events_to_wide(events: pd.DataFrame, index: pd.DatetimeIndex, columns,
                   kinds=None, weight: str | None = None) -> pd.DataFrame:
    out = pd.DataFrame(0.0, index=index, columns=columns)
    if events is None or events.empty:
        return out
    ev = events if kinds is None else events[events["kind"].isin(kinds)]
    if ev.empty:
        return out
    val = ev["direction"].astype(float)
    if weight is not None:
        val = val * ev[weight].astype(float).fillna(1.0)
    agg = pd.DataFrame({"date": ev["date"], "ticker": ev["ticker"], "v": val}).groupby(["date", "ticker"])["v"].sum()
    wide = agg.unstack("ticker").reindex(index=index, columns=columns).fillna(0.0)
    return wide


def decay(events_wide: pd.DataFrame, tau: float, max_age: int) -> pd.DataFrame:
    """Sum over past events of sign * exp(-age / tau), for ages up to max_age."""
    out = events_wide.copy() * 1.0
    base = events_wide.fillna(0.0)
    for age in range(1, max_age + 1):
        out = out + base.shift(age).fillna(0.0) * np.exp(-age / tau)
    return out


def latest_event_state(events: pd.DataFrame, index, columns, tau: float, max_age: int,
                       value: str = "strength_signed") -> pd.DataFrame:
    """Value of the most recent event, decayed by its age (0 if older than max_age)."""
    out = pd.DataFrame(0.0, index=index, columns=columns)
    if events is None or events.empty:
        return out
    ev = events.sort_values("date").drop_duplicates(["ticker", "date"], keep="last")
    wide = ev.pivot(index="date", columns="ticker", values=value).reindex(index=index, columns=columns)
    pos = pd.DataFrame(np.where(wide.notna(), np.arange(len(index))[:, None], np.nan),
                       index=index, columns=columns).ffill()
    val = wide.ffill()
    age = np.arange(len(index))[:, None] - pos
    res = (val * np.exp(-age / tau)).where(age <= max_age, 0.0).fillna(0.0)
    return res


# --------------------------------------------------------------------------- #
# Feature block (docs/TA_PREREGISTRATION.md lists the registered set)
# --------------------------------------------------------------------------- #

TA_CORE = {
    "updown_vol_63": "Volume on up days vs down days, 63d (Dow principle 5, p132)",
    "vol_trend_21_126": "21d vs 126d average volume (wave 5 on lower volume, p136)",
    "macd_hist_pct": "MACD 12/26/9 histogram / price (p103-107)",
    "bb_width_pctile": "Bollinger bandwidth percentile, 1y (squeeze, p109-110)",
    "rsi_mid_126": "Midpoint of RSI's 6-month range (RSI range shift, p99-102)",
    "adx_14": "ADX 14 (trend strength, p102)",
    "clv_21": "Close location in the day's range, 21d mean (candle pressure, p19)",
    "shadow_bal_21": "Lower minus upper shadow share, 21d mean (p21-25)",
    "overnight_21": "Overnight (open vs prior close) return, 21d sum (gaps, p70)",
    "retr_depth": "Pullback depth in the last up-leg (Fibonacci, p147-150)",
    "dist_res_atr": "Distance to nearest resistance zone, ATRs (p46-52)",
    "dist_sup_atr": "Distance to nearest support zone, ATRs (p46-52)",
    "breakout_state": "Latest valid 63d breakout/breakdown, decayed (p12, p66)",
    "gap_signal": "Latest gap, size x volume, decayed (p70-74)",
}

TA_FULL_EXTRA = {
    "stoch_d": "Stochastic %D 14/3 (p93-96)",
    "mfi_minus_rsi": "Money Flow Index minus RSI (volume-weighted momentum, p107)",
    "bb_pctb": "Bollinger %b (p109-110)",
    "ma_stack": "MA alignment 21>50>150>200 count (p85-88)",
    "sma200_slope_21": "200d SMA slope over 21d (MA direction, p85)",
    "distrib_days_25": "Distribution days in 25 (p75)",
    "elder_impulse_10": "Elder impulse, 10d mean (p124)",
    "dow_state": "Dow trend state on major swings (p128-133)",
    "gap_unfilled": "Unfilled volume gap, last 42d (p71-74)",
    "candle_net": "Confirmed candle patterns, net and decayed (Ch.2)",
    "div_score": "RSI/MACD/MFI divergences, decayed (p91-109)",
    "reversal_pattern_score": "Double top/bottom, H&S, rounded, decayed (p52-70)",
    "elliott_proxy_score": "Breakout-123, pullback-resume, wave-5 exhaustion (p150-156)",
    "osc_event_score": "RSI/stochastic/MACD signal events, decayed (p90-104)",
    "climax_vol": "Climax volume events, decayed (p163)",
    "mkt_state": "Index above rising / below falling 200d (toolkits, p112)",
}

TA_RAW = frozenset({"breakout_state", "gap_signal", "dow_state", "gap_unfilled", "candle_net",
                    "div_score", "reversal_pattern_score", "elliott_proxy_score",
                    "osc_event_score", "climax_vol", "mkt_state"})


def ta_feature_block(data: PriceData, benchmark: pd.Series | None = None, level: str = "core",
                     dates: pd.DatetimeIndex | None = None,
                     params: TAParams = P) -> dict[str, pd.DataFrame]:
    """The TA features for the model. `dates` limits the costly zone features
    to the dates the panel will read (all other features are computed daily)."""
    if not data.has_ohlc:
        raise ValueError("TA features need open/high/low: download with ohlc=True.")
    c, h, l, o, v = data.close, data.high, data.low, data.open, data.volume
    idx, cols = c.index, c.columns
    a = atr(h, l, c)
    anat = candle_anatomy(o, h, l, c, data.repaired)
    f: dict[str, pd.DataFrame] = {}
    f["updown_vol_63"] = updown_volume_ratio(c, v)
    f["vol_trend_21_126"] = volume_trend(v)
    m = macd(c)
    f["macd_hist_pct"] = m["hist_pct"]
    bb = bollinger(c)
    f["bb_width_pctile"] = bb["width_pctile"]
    rr = rsi_range(c)
    f["rsi_mid_126"] = rr["mid"]
    f["adx_14"] = adx(h, l, c)["adx"]
    f["clv_21"] = anat["clv"].rolling(21, min_periods=15).mean()
    f["shadow_bal_21"] = anat["shadow_bal"].rolling(21, min_periods=15).mean()
    on = np.log(o / c.shift(1)).where(anat["valid"])
    f["overnight_21"] = on.rolling(21, min_periods=15).sum()
    piv = zigzag_all(data, "swing", params)
    ps = pivot_state(piv, idx)
    retr = fib_retracement(ps, h, c)
    f["retr_depth"] = retr
    zd = dates if dates is not None else idx
    f.update(sr_features(piv, data, a, zd, params))
    bo = breakouts(data, params)
    if not bo.empty:
        bo = bo.assign(strength_signed=bo["direction"] * np.where(bo["vol_confirmed"], 1.0, 0.5))
    f["breakout_state"] = latest_event_state(bo, idx, cols, params.tau_mid, params.age_mid)
    gp = gaps(data, a, params)
    if not gp.empty:
        rvol = rel_volume(v)
        gv = [min(rvol[t].get(d, np.nan), 3.0) / 3.0 if np.isfinite(rvol[t].get(d, np.nan)) else 0.5
              for t, d in zip(gp["ticker"], gp["date"])]
        gp = gp.assign(strength_signed=gp["direction"] * np.minimum(gp["strength"], 5) / 5 * np.array(gv))
    f["gap_signal"] = latest_event_state(gp, idx, cols, params.tau_mid, params.age_mid)
    if level == "core":
        return f

    st = stochastic(h, l, c)
    f["stoch_d"] = st["d"]
    f["mfi_minus_rsi"] = mfi(h, l, c, v) - rr["rsi"]
    f["bb_pctb"] = bb["pctb"]
    s = {n: sma(c, n) for n in (21, 50, 150, 200)}
    f["ma_stack"] = ((c > s[21]).astype(float) + (s[21] > s[50]).astype(float)
                     + (s[50] > s[150]).astype(float) + (s[150] > s[200]).astype(float)).where(s[200].notna())
    f["sma200_slope_21"] = s[200] / s[200].shift(21) - 1
    f["distrib_days_25"] = distribution_days(c, v)
    f["elder_impulse_10"] = elder_impulse(c).rolling(10, min_periods=10).mean()
    piv_major = zigzag_all(data, "major", params)
    f["dow_state"] = dow_state(pivot_state(piv_major, idx)).fillna(0.0)
    if not gp.empty:
        big = gp[gp["vol_confirmed"]].copy()
        unfilled = []
        for r in big.itertuples(index=False):
            unfilled.append(r)
        g_ev = big.assign(strength_signed=big["direction"].astype(float))
        state = latest_event_state(g_ev, idx, cols, 1e9, params.age_mid)
        # zero out once filled
        for r in big.itertuples(index=False):
            if pd.notna(r.filled_on):
                mask = (idx >= r.filled_on)
                col = state[r.ticker]
                state.loc[mask & (col != 0), r.ticker] = 0.0
        f["gap_unfilled"] = np.sign(state)
    else:
        f["gap_unfilled"] = pd.DataFrame(0.0, index=idx, columns=cols)
    cp = candle_patterns(data, params)
    f["candle_net"] = decay(events_to_wide(cp, idx, cols), params.tau_fast, params.age_fast)
    r14 = rr["rsi"]
    dv = pd.concat([divergences(piv, data, r14, "rsi"), divergences(piv, data, m["macd_pct"], "macd"),
                    divergences(piv, data, mfi(h, l, c, v), "mfi")], ignore_index=True)
    f["div_score"] = decay(events_to_wide(dv, idx, cols, weight="strength"), params.tau_mid, params.age_mid)
    rp = pd.concat([double_tops_bottoms(piv, data, params), head_shoulders(piv, data, params),
                    rounded(data)], ignore_index=True)
    f["reversal_pattern_score"] = decay(events_to_wide(rp, idx, cols), params.tau_slow, params.age_slow)
    el = elliott_proxies(piv, data, ps, retr, params)
    f["elliott_proxy_score"] = decay(events_to_wide(el, idx, cols), params.tau_mid, params.age_mid)
    oe = oscillator_events(data, params)
    f["osc_event_score"] = decay(events_to_wide(oe, idx, cols, weight="strength"),
                                 params.tau_fast, params.age_fast)
    cv = climax_volume(data, params)
    f["climax_vol"] = decay(events_to_wide(cv, idx, cols), params.tau_mid, params.age_mid)
    if benchmark is not None:
        b = benchmark.reindex(idx).ffill()
        b200 = sma(b, 200)
        state = ((b > b200) & (b200 > b200.shift(21))).astype(float) - (
            (b < b200) & (b200 < b200.shift(21))).astype(float)
        f["mkt_state"] = pd.DataFrame(np.repeat(state.to_numpy()[:, None], len(cols), axis=1),
                                      index=idx, columns=cols)
    else:
        f["mkt_state"] = pd.DataFrame(0.0, index=idx, columns=cols)
    warm = c.notna().cumsum() >= 252
    for k in TA_RAW:
        if k in f:
            f[k] = f[k].where(warm)
    return f


def all_events(data: PriceData, params: TAParams = P) -> pd.DataFrame:
    """Every detector's events in one table (for the event studies and reports)."""
    h, l, c = _hlc(data)
    a = atr(h, l, c)
    piv = zigzag_all(data, "swing", params)
    ps = pivot_state(piv, c.index)
    retr = fib_retracement(ps, h, c)
    parts = [breakouts(data, params), candle_patterns(data, params),
             double_tops_bottoms(piv, data, params), head_shoulders(piv, data, params),
             rounded(data), elliott_proxies(piv, data, ps, retr, params),
             oscillator_events(data, params), climax_volume(data, params),
             first_sharp_dip(data, a)]
    gp = gaps(data, a, params)
    if not gp.empty:
        parts.append(gp.drop(columns=["filled_on"]).assign(target=np.nan))
        parts.append(islands(gp, data))
    m = macd(c)
    r14 = rsi(c)
    parts += [divergences(piv, data, r14, "rsi"), divergences(piv, data, m["macd_pct"], "macd")]
    if data.volume is not None:
        parts.append(divergences(piv, data, mfi(h, l, c, data.volume), "mfi"))
    parts = [p for p in parts if p is not None and not p.empty]
    return pd.concat(parts, ignore_index=True) if parts else _ev([])


# --------------------------------------------------------------------------- #
# Single-stock snapshot for `analyze` (the book's checklist, Ch.5 and Ch.7)
# --------------------------------------------------------------------------- #

def ta_snapshot(data: PriceData, ticker: str, benchmark: pd.Series | None = None,
                params: TAParams = P, recent_days: int = 10) -> dict:
    """Today's chart state for one stock, in the book's terms.

    Returns plain numbers and labels; `analyze.stock_report` turns them into
    a checklist. Descriptive only: none of it is a validated signal unless
    docs/TA_RESULTS.md says so.
    """
    d = data.subset([ticker])
    if not d.has_ohlc:
        return {}
    c, h, l = d.close[ticker], d.high[ticker], d.low[ticker]
    v = d.volume[ticker] if d.volume is not None else None
    if c.dropna().shape[0] < 260:
        return {}
    last = float(c.iloc[-1])
    a = atr(d.high, d.low, d.close)[ticker]
    s = {n: sma(d.close, n)[ticker] for n in (21, 50, 200)}
    r = rsi_range(d.close)
    m = macd(d.close)
    ad = adx(d.high, d.low, d.close)
    bb = bollinger(d.close)
    piv = zigzag_all(d, "swing", params)
    piv_major = zigzag_all(d, "major", params)
    ps = pivot_state(piv, d.close.index)
    out = {
        "close": last,
        "atr": float(a.iloc[-1]),
        "above_sma50": bool(last > s[50].iloc[-1]),
        "above_sma200": bool(last > s[200].iloc[-1]),
        "sma200_rising": bool(s[200].iloc[-1] > s[200].iloc[-22]),
        "golden_cross": bool(s[50].iloc[-1] > s[200].iloc[-1]),
        "dow_swing": float(dow_state(ps)[ticker].iloc[-1]),
        "dow_major": float(dow_state(pivot_state(piv_major, d.close.index))[ticker].iloc[-1]),
        "rsi": float(r["rsi"][ticker].iloc[-1]),
        "rsi_floor": float(r["floor"][ticker].iloc[-1]),
        "rsi_ceil": float(r["ceil"][ticker].iloc[-1]),
        "macd_above_signal": bool(m["hist"][ticker].iloc[-1] > 0),
        "macd_above_zero": bool(m["macd"][ticker].iloc[-1] > 0),
        "adx": float(ad["adx"][ticker].iloc[-1]),
        "plus_di_lead": bool(ad["plus_di"][ticker].iloc[-1] > ad["minus_di"][ticker].iloc[-1]),
        "bb_pctb": float(bb["pctb"][ticker].iloc[-1]),
        "bb_width_pctile": float(bb["width_pctile"][ticker].iloc[-1]),
        "retracement": float(fib_retracement(ps, d.high, d.close)[ticker].iloc[-1]),
    }
    if v is not None:
        out["updown_volume"] = float(np.exp(updown_volume_ratio(d.close, d.volume)[ticker].iloc[-1]))
        out["volume_trend"] = float(np.exp(volume_trend(d.volume)[ticker].iloc[-1]))
        out["distribution_days_25"] = float(distribution_days(d.close, d.volume)[ticker].iloc[-1])
    # support / resistance zones from swing pivots of the last year
    pv = piv[ticker]
    t = len(c) - 1
    zones = []
    if not pv.empty:
        mk = (pv["confirm_pos"] <= t) & (pv["pivot_pos"] >= t - params.zone_lookback)
        sub = pv[mk]
        if not sub.empty:
            hw = max(params.zone_halfwidth_min, params.zone_halfwidth_atr * out["atr"] / last)
            zones = sr_zones(sub["price"].to_numpy(float), sub["kind"].to_numpy(),
                             sub["pivot_pos"].to_numpy(), hw)
    above = sorted((z for z in zones if z["level"] > last), key=lambda z: z["level"])
    below = sorted((z for z in zones if z["level"] <= last), key=lambda z: -z["level"])
    out["resistance"] = [(round(z["level"], 2), z["touches"]) for z in above[:2]]
    out["support"] = [(round(z["level"], 2), z["touches"]) for z in below[:2]]
    # Stop and reward/risk (p150, p161-162): stop just under the nearest
    # support (or 2 ATR if none is close), target the nearest resistance.
    sup = below[0]["level"] if below else np.nan
    stop = sup - 0.5 * out["atr"] if np.isfinite(sup) and last - sup <= 4 * out["atr"] else last - 2 * out["atr"]
    # Target: first zone at least 1 ATR overhead; a zone closer than that means
    # price is already testing resistance.
    far = [z for z in above if z["level"] >= last + out["atr"]]
    tgt = far[0]["level"] if far else np.nan
    out["at_resistance"] = bool(above and above[0]["level"] < last + out["atr"])
    out["stop"] = float(stop)
    out["stop_pct"] = float(stop / last - 1)
    out["target"] = float(tgt) if np.isfinite(tgt) else None
    out["reward_risk"] = float((tgt - last) / (last - stop)) if np.isfinite(tgt) and last > stop else None
    ev = all_events(d)
    if not ev.empty:
        recent = ev[ev["date"] >= d.close.index[max(0, len(c) - recent_days)]]
        out["recent_events"] = [(str(x.date.date()), x.kind, int(x.direction))
                                for x in recent.sort_values("date").itertuples()]
    else:
        out["recent_events"] = []
    return out


def snapshot_checklist(snap: dict, params: TAParams = P) -> list[str]:
    """The book's technical checklist as PASS / FAIL / MIXED lines."""
    if not snap:
        return ["* ? Technical checklist needs at least a year of open/high/low/close data"]
    L = []

    def add(state, text):
        tag = {True: "PASS", False: "FAIL", "mixed": "MIXED", None: "?"}[state]
        L.append(f"* {tag}: {text}")
    add(snap["above_sma200"] and snap["sma200_rising"] if snap["above_sma200"] == snap["sma200_rising"] else "mixed",
        f"Primary trend up: price {'above' if snap['above_sma200'] else 'below'} a "
        f"{'rising' if snap['sma200_rising'] else 'falling'} 200-day average (p85-88)")
    dm = snap["dow_major"]
    add(None if np.isnan(dm) else (True if dm > 0 else False if dm < 0 else "mixed"),
        "Dow structure on major swings: "
        + ("higher highs and higher lows" if dm > 0 else "lower highs and lower lows" if dm < 0 else "no clear sequence")
        + " (p128-133)")
    add(True if snap["rsi_floor"] >= 40 else False if snap["rsi_ceil"] <= 60 else "mixed",
        f"RSI range: {snap['rsi_floor']:.0f}-{snap['rsi_ceil']:.0f} over 6 months "
        f"(bull ranges hold 40-80, bear ranges 20-60; p99-102); RSI now {snap['rsi']:.0f}")
    add(snap["macd_above_signal"] if snap["macd_above_signal"] == snap["macd_above_zero"] else "mixed",
        f"MACD {'above' if snap['macd_above_signal'] else 'below'} its signal line and "
        f"{'above' if snap['macd_above_zero'] else 'below'} zero (p103-105)")
    add(True if snap["adx"] > params.adx_trend and snap["plus_di_lead"] else
        False if snap["adx"] > params.adx_trend else "mixed",
        f"ADX {snap['adx']:.0f}: " + ("trending" if snap["adx"] > params.adx_trend else "no strong trend")
        + (", buyers lead (+DI > -DI)" if snap["plus_di_lead"] else ", sellers lead (-DI > +DI)") + " (p102)")
    if "updown_volume" in snap:
        u = snap["updown_volume"]
        add(True if u > 1.1 else False if u < 0.9 else "mixed",
            f"Volume confirms: {u:.2f}x as much volume on up days as on down days, last 3 months (p132)")
        add(snap["distribution_days_25"] <= 5 if snap["distribution_days_25"] <= 7 else False,
            f"{snap['distribution_days_25']:.0f} distribution days in the last 25 (p75)")
    if snap.get("at_resistance"):
        L.append(f"* NOTE: Price is testing resistance at {snap['resistance'][0][0]} (within 1 ATR); "
                 "the book wants a valid break (3% or three closes beyond) before buying (p66)")
    rr = snap.get("reward_risk")
    add(None if rr is None else rr >= params.reward_risk_min,
        f"Reward/risk {rr:.1f} to the next resistance at least 1 ATR overhead (book minimum 1.5; p150, p161)" if rr is not None
        else "Reward/risk: no resistance overhead within a year (price near highs)")
    size = min(1.0, params.max_loss_per_trade / max(-snap["stop_pct"], 1e-9))
    L.append(f"* NOTE: Stop at {snap['stop']:.2f} ({snap['stop_pct']:+.1%}), under the nearest support "
             f"or 2 ATR. Risking {params.max_loss_per_trade:.0%} of capital at that stop allows a position "
             f"of at most {size:.0%} of capital (p162)")
    if np.isfinite(snap["retracement"]):
        rt = snap["retracement"]
        add(True if 0.236 <= rt <= 0.618 else "mixed" if rt < 0.236 else False,
            f"Pullback depth {rt:.0%} of the last up-leg (38.2-61.8% is the book's buy zone; deeper than "
            "61.8% puts the trend in doubt; p147-150)")
    bw = snap["bb_width_pctile"]
    if np.isfinite(bw) and bw <= 0.10:
        L.append(f"* NOTE: Bollinger squeeze (bandwidth in its lowest 10% of the year); a large move often "
                 "follows, direction unknown (p109-110)")
    fmt = lambda zs: ", ".join(f"{lv} ({n} pivot{'s' if n > 1 else ''})" for lv, n in zs)  # noqa: E731
    zones = fmt(snap["support"]) or "none within a year"
    res = fmt(snap["resistance"]) or "none within a year"
    L.append(f"* Support zones: {zones}. Resistance zones: {res} (p46-52)")
    if snap["recent_events"]:
        ev = "; ".join(f"{d} {k.replace('_', ' ')} ({'bullish' if s > 0 else 'bearish'})"
                       for d, k, s in snap["recent_events"][-8:])
        L.append(f"* Signals in the last 10 days: {ev}")
    return L
