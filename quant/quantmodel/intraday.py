"""Intraday model for NSE stocks, from free data only.

    python -m quantmodel intraday-collect      # add the latest Yahoo 5-minute bars to the local store
    python -m quantmodel intraday-test         # walk-forward test of the setups (docs/INTRADAY.md)
    python -m quantmodel intraday-scan         # today's setups, scored; logged to the paper ledger
    python -m quantmodel intraday-paper        # how the paper trades turned out

Data (free): Yahoo Finance 5-minute bars (the last 60 sessions; the local store
keeps everything ever collected, so history grows with every run), or Fyers
(free with an account: years of history, see `fyers.py`); daily bars, NIFTY 50
and India VIX. No order placement.

Design:
1. **Stocks in play.** A liquid universe wider than the 74 large caps, filtered
   each morning to names with abnormal participation: relative volume of the
   opening bars against the same window over the last 14 sessions, plus a gap or
   opening range that is large against the 14-day ATR.
2. **Primary setups** (rules, high recall):
   - ORB5: direction of the first 5-minute candle on a stock in play, entered
     at the 09:25 open (Yahoo reports no volume for the 09:15 bar, so the
     volume check uses the 09:20 bar and the entry waits for it);
   - ORB15: first 5-minute close beyond the 15-minute opening range, entered
     at the next bar's open;
   - VWAP fade: price at least 0.5 ATR from the session VWAP while NIFTY is
     flat, faded at the next bar's open.
3. **Triple-barrier labels.** Profit at +0.5 ATR, stop at -0.25 ATR, time exit
   at 15:10. If one bar touches both, the stop is assumed to fill first.
4. **Meta-labelling.** A regularised logistic model, trained only on earlier
   sessions' setups, predicts P(trade wins after costs) and filters the setups.
5. **Costs.** STT, brokerage, exchange, SEBI, stamp duty, GST and slippage for an
   intraday (MIS) round trip, per trade size.

All thresholds are fixed here before testing (`IntradayParams`); none are tuned
on the test sessions.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .data import CACHE_DIR, _atomic_csv, download_prices
from .forecast import nw_t
from .universes import get_universe

OUT = Path(__file__).resolve().parent.parent / "output" / "intraday"
# The bar store: one file per month and field, so a finished month never changes
# (cheap to keep in git). Override with QUANTMODEL_INTRADAY_STORE.
STORE = Path(os.environ.get("QUANTMODEL_INTRADAY_STORE", CACHE_DIR / "intraday"))

# Liquid NSE stocks beyond the 74 large caps (F&O names), so that a handful are
# "in play" on most days. Tickers Yahoo does not serve are dropped at download.
EXTRA_LIQUID = """
ABB ADANIENSOL ADANIGREEN ADANIPOWER ALKEM ANGELONE APOLLOTYRE ASHOKLEY ASTRAL AUBANK AUROPHARMA
BALKRISIND BANDHANBNK BANKINDIA BDL BHARATFORG BHEL BIOCON BOSCHLTD BSE CANBK CDSL CGPOWER COFORGE
COLPAL CONCOR CUMMINSIND DALBHARAT DEEPAKNTR DELHIVERY DIXON EXIDEIND FEDERALBNK GLENMARK GMRAIRPORT
GODREJPROP HDFCAMC HINDPETRO HINDZINC HUDCO ICICIPRULI IDEA IDFCFIRSTB IEX IGL INDHOTEL INDUSTOWER
IRCTC IRFC IREDA JINDALSTEL JSWENERGY JUBLFOOD KALYANKJIL KPITTECH LAURUSLABS LICHSGFIN LODHA LTF
LUPIN MANAPPURAM MARICO MAZDOCK MFSL MOTHERSON MPHASIS MRF MUTHOOTFIN NATIONALUM NAUKRI NHPC NMDC
NYKAA OBEROIRLTY OFSS OIL PAGEIND PAYTM PERSISTENT PETRONET PFC PHOENIXLTD PIIND POLICYBZR POLYCAB
PRESTIGE RECLTD SAIL SBICARD SHREECEM SOLARINDS SONACOMS SRF SUPREMEIND SUZLON TATACHEM TATACOMM
TATAELXSI TATATECH TIINDIA TORNTPHARM TORNTPOWER UNIONBANK UNOMINDA UPL VBL VOLTAS YESBANK ZYDUSLIFE
""".split()
INDEX = "^NSEI"
VIX = "^INDIAVIX"


@dataclass(frozen=True)
class IntradayParams:
    rvol_min: float = 1.5            # opening volume vs the same window, last 14 sessions
    rvol_days: int = 14
    move_min_atr: float = 0.5        # |gap| or opening range, in 14-day ATRs (ORB15)
    orb5_range_min_atr: float = 0.15  # first-candle range, in ATRs (ORB5)
    min_traded_value: float = 5e8    # 20-day median daily traded value, rupees (spread guard)
    vwap_dist_atr: float = 0.5       # VWAP fade trigger
    nifty_flat: float = 0.003        # |NIFTY return since open| for the VWAP fade
    take_profit_atr: float = 0.5
    stop_atr: float = 0.25
    last_entry: str = "14:30"
    time_exit: str = "15:10"
    trade_value: float = 100_000.0   # rupees per trade, for the fixed brokerage fee
    slippage: float = 0.0005         # round trip: half-spread and impact, both legs
    open_slippage: float = 0.0003    # extra for entries in the first 10 minutes
    min_train_sessions: int = 15
    min_oos_trades: int = 300
    logic: str = "v3"                # bump when the setup logic changes (v2: 09:20-bar opening
                                     # volume; v3: skip sessions gapping > 20%, i.e. corporate actions)

    def hash(self) -> str:
        return hashlib.sha1(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:10]


P = IntradayParams()


def _log(m: str) -> None:
    print(f"[intraday] {m}", file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- #
# Costs
# --------------------------------------------------------------------------- #

def round_trip_cost(trade_value: float = P.trade_value, entry_minute: int = 30,
                    p: IntradayParams = P) -> float:
    """Cost of an intraday (MIS) round trip on NSE cash equity, as a fraction
    of the trade value: STT 0.025% on the sell leg; brokerage the lower of
    Rs 20 and 0.03% per order; exchange transaction charge about 0.00297% and
    SEBI fee 0.0001% per leg; stamp duty 0.003% on the buy leg; 18% GST on
    brokerage, exchange and SEBI charges; plus slippage."""
    brokerage = 2 * min(20.0, 0.0003 * trade_value) / trade_value
    exchange = 2 * 0.0000297
    sebi = 2 * 0.000001
    stt = 0.00025
    stamp = 0.00003
    gst = 0.18 * (brokerage + exchange + sebi)
    slip = p.slippage + (p.open_slippage if entry_minute < 10 else 0.0)
    return brokerage + exchange + sebi + stt + stamp + gst + slip


# --------------------------------------------------------------------------- #
# Data: a local store of 5-minute bars that grows with every collection
# --------------------------------------------------------------------------- #

FIELDS = ("open", "high", "low", "close", "volume")


def universe() -> list[str]:
    base = list(get_universe("india").tickers)
    return list(dict.fromkeys(base + [f"{t}.NS" for t in EXTRA_LIQUID]))


def _download(tickers: list[str], interval: str = "5m", period: str = "60d") -> dict[str, pd.DataFrame]:
    import yfinance as yf
    raw = yf.download(tickers, period=period, interval=interval, auto_adjust=False, progress=False,
                      group_by="column", threads=True)
    out = {}
    for f in FIELDS:
        df = raw[f.capitalize()].copy() if isinstance(raw.columns, pd.MultiIndex) \
            else raw[[f.capitalize()]].rename(columns={f.capitalize(): tickers[0]})
        idx = pd.DatetimeIndex(df.index)
        if idx.tz is not None:
            idx = idx.tz_convert("Asia/Kolkata").tz_localize(None)
        df.index = idx
        out[f] = df
    keep = out["close"].dropna(how="all").index
    return {f: v.loc[keep] for f, v in out.items()}


def _month_files(interval: str, field: str) -> list[Path]:
    return sorted((STORE / interval).glob(f"*_{field}.csv.gz"))


def _read_field(interval: str, field: str) -> pd.DataFrame | None:
    files = _month_files(interval, field)
    legacy = STORE / f"{interval}_{field}.csv.gz"              # single-file store (before monthly files)
    parts = [pd.read_csv(f, index_col=0, parse_dates=True) for f in files]
    if legacy.exists():
        parts.append(pd.read_csv(legacy, index_col=0, parse_dates=True))
    if not parts:
        return None
    df = pd.concat(parts, axis=0)
    return df[~df.index.duplicated(keep="first")].sort_index()


def collect(tickers: list[str] | None = None, interval: str = "5m") -> dict[str, pd.DataFrame]:
    """Merge the latest Yahoo bars into the store (new values win on overlap)."""
    tickers = tickers or universe() + [INDEX]
    return merge_into_store(_download(tickers, interval), interval)


def merge_into_store(new: dict[str, pd.DataFrame], interval: str = "5m") -> dict[str, pd.DataFrame]:
    """Merge bars (field -> DataFrame, IST timestamps x tickers) into the
    monthly store; only the months they touch are rewritten."""
    (STORE / interval).mkdir(parents=True, exist_ok=True)
    months = sorted(set(new["close"].index.to_period("M")))
    for f in FIELDS:
        for m in months:
            path = STORE / interval / f"{m}_{f}.csv.gz"
            part = new[f][new[f].index.to_period("M") == m]
            old = pd.read_csv(path, index_col=0, parse_dates=True) if path.exists() else None
            merged = part if old is None else part.combine_first(old)
            merged = merged.sort_index().loc[:, lambda d: d.notna().any()]
            _atomic_csv(merged, path)
        legacy = STORE / f"{interval}_{f}.csv.gz"
        if legacy.exists():                                   # migrate the old single-file store
            old = pd.read_csv(legacy, index_col=0, parse_dates=True)
            for m in sorted(set(old.index.to_period("M"))):
                path = STORE / interval / f"{m}_{f}.csv.gz"
                part = old[old.index.to_period("M") == m]
                cur = pd.read_csv(path, index_col=0, parse_dates=True) if path.exists() else None
                _atomic_csv(part if cur is None else cur.combine_first(part), path)
            legacy.unlink()
    out = load_store(interval)
    s = out["close"].index.normalize()
    _log(f"store {STORE}: {out['close'].shape[1]} tickers, {s.nunique()} sessions, "
         f"{s.min().date()} to {s.max().date()}")
    return out


def load_store(interval: str = "5m") -> dict[str, pd.DataFrame]:
    out = {}
    for f in FIELDS:
        df = _read_field(interval, f)
        if df is None:
            raise SystemExit("No intraday data yet: run `python -m quantmodel intraday-collect`.")
        out[f] = df
    cols = out["close"].columns
    idx = out["close"].index
    # Continuous trading only: bars starting 09:15-15:25 (some feeds add 15:30+ bars).
    t = idx.hour * 60 + idx.minute
    idx = idx[(t >= 9 * 60 + 15) & (t <= 15 * 60 + 25)]
    # Every field on the same rows and columns (fields are stored separately).
    return {f: v.reindex(index=idx, columns=cols) for f, v in out.items()}


def corporate_action_factors(close5: pd.DataFrame, daily_close: pd.DataFrame, jump: float = 0.04) -> pd.DataFrame:
    """Per (session, stock) price factors that put broker bars (not adjusted for splits, bonuses
    or demergers) on the same basis as Yahoo's adjusted daily closes.

    The ratio of Yahoo's close to the session's last bar is about 1 and steady, except that it
    steps when a corporate action is adjusted in one series and not the other. The ratio is
    median-filtered over 5 sessions, cut into segments wherever it steps by more than 4%, and
    each segment's median becomes its factor (relative to the latest segment). Factors are
    constant between steps, so no day-to-day noise is added; any step, including a 1:5 bonus
    (-16.7%) or a 10-18% demerger that the 20%-gap guard would miss, is removed."""
    sess = close5.groupby(close5.index.normalize()).last()
    yc = daily_close.reindex(index=sess.index, columns=sess.columns)
    with np.errstate(divide="ignore", invalid="ignore"):
        lvl = np.log(yc / sess).rolling(5, center=True, min_periods=1).median()
    out = pd.DataFrame(1.0, index=sess.index, columns=sess.columns)
    for t in sess.columns:
        x = lvl[t].dropna()
        if len(x) < 5:
            continue
        seg = (x.diff().abs() > jump).cumsum()
        if seg.iloc[-1] == 0:
            continue
        level = x.groupby(seg).transform("median")
        out[t] = np.exp(level - level.iloc[-1]).reindex(out.index).ffill().bfill()
    return out


def adjust_corporate_actions(bars: dict, daily_close: pd.DataFrame | None = None) -> dict:
    """Bars with prices multiplied (and volumes divided) by `corporate_action_factors`."""
    c = bars["close"]
    stocks = [t for t in c.columns if t != INDEX]
    if daily_close is None:
        start = (c.index.min() - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
        try:
            daily_close = download_prices(stocks, start=start, min_obs=20).close
        except Exception as e:                      # noqa: BLE001 - no daily data: leave bars as they are
            _log(f"corporate-action adjustment skipped: {e}")
            return bars
    fac = corporate_action_factors(c[stocks], daily_close)
    steps = int((fac.diff().abs() > 1e-9).sum().sum())
    if steps:
        _log(f"corporate actions adjusted: {steps} step(s) in {int((fac != 1).any().sum())} stock(s)")
    F = fac.reindex(c.index.normalize()).set_axis(c.index).reindex(columns=c.columns).fillna(1.0)
    out = {}
    for f, v in bars.items():
        out[f] = v / F if f == "volume" else v * F
    return out


def daily_context(tickers: list[str], end: pd.Timestamp,
                  first: pd.Timestamp | None = None) -> dict[str, pd.DataFrame]:
    """Daily ATR(14), 20-day median traded value, 5/20-day returns (all known
    before the session), and India VIX, per (session, ticker). Daily data
    starts 6 months before the first session (or 18 months before `end`)."""
    first = first if first is not None else end - pd.DateOffset(months=12)
    start = (first - pd.DateOffset(months=6)).strftime("%Y-%m-%d")
    e = (end + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    d = download_prices([t for t in tickers if t != INDEX], start=start, end=e, ohlc=True, min_obs=60)
    c, h, lo, v = d.close, d.high, d.low, d.volume
    tr = pd.concat([h - lo, (h - c.shift(1)).abs(), (lo - c.shift(1)).abs()]).groupby(level=0).max()
    atr = tr.reindex(c.index).rolling(14, min_periods=10).mean() / c
    tv = (c * v).rolling(20, min_periods=10).median()
    vix = download_prices([VIX], start=start, end=e, min_obs=30).close.iloc[:, 0]
    # Shift by one day: a session uses only what was known at the previous close.
    return {"atr": atr.shift(1), "traded_value": tv.shift(1), "ret_5d": (c / c.shift(5) - 1).shift(1),
            "ret_20d": (c / c.shift(20) - 1).shift(1), "vix": vix.shift(1)}


# --------------------------------------------------------------------------- #
# Setups and triple-barrier labels
# --------------------------------------------------------------------------- #

def _minute(ts: pd.Timestamp) -> int:
    return (ts.hour * 60 + ts.minute) - (9 * 60 + 15)


def _barrier(o, h, lo, c, entry_i: int, exit_i: int, direction: int, tp: float, sl: float):
    """Walk bars from the entry bar to the time exit. Returns (gross return,
    outcome, exit bar). Stop first when one bar touches both barriers."""
    entry = o[entry_i]
    if not np.isfinite(entry) or entry <= 0:
        return np.nan, "", entry_i
    if direction > 0:
        tgt, stop = entry * (1 + tp), entry * (1 - sl)
    else:
        tgt, stop = entry * (1 - tp), entry * (1 + sl)
    for i in range(entry_i, exit_i):
        hi, low = h[i], lo[i]
        if not (np.isfinite(hi) and np.isfinite(low)):
            continue
        hit_stop = low <= stop if direction > 0 else hi >= stop
        hit_tgt = hi >= tgt if direction > 0 else low <= tgt
        if hit_stop:
            return direction * (stop / entry - 1), "stop", i
        if hit_tgt:
            return direction * (tgt / entry - 1), "target", i
    px = o[exit_i] if exit_i < len(o) and np.isfinite(o[exit_i]) else c[min(exit_i, len(c)) - 1]
    return direction * (px / entry - 1), "time", exit_i


def session_setups(day: pd.Timestamp, bars: dict[str, pd.DataFrame], ctx: dict, hist_vol: dict,
                   p: IntradayParams = P, upto: pd.Timestamp | None = None,
                   prev_close: pd.Series | None = None) -> list[dict]:
    """Every primary setup on one session, with features at the decision bar and
    (if the session is complete) its triple-barrier outcome. `upto` limits the
    bars used (live scanning): setups are only found on completed bars."""
    sel = bars["close"].index.normalize() == day
    idx = bars["close"].index[sel]
    if upto is not None:
        idx = idx[idx <= upto]
    if len(idx) < 2:            # a decision bar and the bar it is entered on
        return []
    minutes = np.array([_minute(t) for t in idx])
    last_entry = _minute(pd.Timestamp(f"2000-01-01 {p.last_entry}"))
    exit_m = _minute(pd.Timestamp(f"2000-01-01 {p.time_exit}"))
    exit_candidates = np.flatnonzero(minutes >= exit_m)
    complete = upto is None and len(exit_candidates) > 0
    exit_i = int(exit_candidates[0]) if len(exit_candidates) else len(idx)
    nb = {f: bars[f].loc[idx] for f in FIELDS}
    n_o, n_c = nb["open"][INDEX].to_numpy(), nb["close"][INDEX].to_numpy()
    nifty_since_open = n_c / n_o[0] - 1 if np.isfinite(n_o[0]) else np.full(len(idx), np.nan)
    since_open_all = nb["close"].div(nb["open"].iloc[0]) - 1
    uni_mean = since_open_all.drop(columns=[INDEX], errors="ignore").mean(axis=1).to_numpy()
    if prev_close is None:
        before = bars["close"].loc[:day - pd.Timedelta(seconds=1)]
        prev_close = before.ffill().iloc[-1] if len(before) else None
    vix = ctx["vix"].asof(day) if len(ctx["vix"]) else np.nan
    out = []
    for tk in nb["close"].columns:
        if tk == INDEX:
            continue
        o, h, lo, c, v = (nb[f][tk].to_numpy(float) for f in FIELDS)
        if not np.isfinite(o[0]) or prev_close is None or not np.isfinite(prev_close.get(tk, np.nan)):
            continue
        atr = ctx["atr"][tk].asof(day) if tk in ctx["atr"] else np.nan
        tv = ctx["traded_value"][tk].asof(day) if tk in ctx["traded_value"] else np.nan
        if not (np.isfinite(atr) and atr > 0 and np.isfinite(tv)) or tv < p.min_traded_value:
            continue
        hv5, hv15 = hist_vol.get((tk, 5)), hist_vol.get((tk, 15))
        rvol5 = v[1] / hv5 if hv5 and len(v) >= 2 else np.nan
        rvol15 = np.nansum(v[1:3]) / hv15 if hv15 and len(v) >= 3 else np.nan
        gap = o[0] / prev_close[tk] - 1
        if abs(gap) > 0.20:          # unadjusted split, bonus or demerger: not a real move
            continue
        or5 = (h[0] - lo[0]) / prev_close[tk]
        or15_hi, or15_lo = np.nanmax(h[:3]), np.nanmin(lo[:3])
        or15 = (or15_hi - or15_lo) / prev_close[tk]
        tp, vol = np.cumsum(np.nan_to_num((h + lo + c) / 3 * v)), np.cumsum(np.nan_to_num(v))
        vwap = np.where(vol > 0, tp / np.where(vol > 0, vol, 1), np.nan)
        base = {"date": day, "ticker": tk, "atr": atr, "rvol5": rvol5, "rvol15": rvol15,
                "gap_atr": gap / atr, "or5_atr": or5 / atr, "or15_atr": or15 / atr,
                "first_clv": ((c[0] - lo[0]) - (h[0] - c[0])) / (h[0] - lo[0]) if h[0] > lo[0] else 0.0,
                "vix": vix, "ret_5d": ctx["ret_5d"][tk].asof(day) if tk in ctx["ret_5d"] else np.nan,
                "ret_20d": ctx["ret_20d"][tk].asof(day) if tk in ctx["ret_20d"] else np.nan,
                "log_traded_value": np.log(tv)}

        def add(setup: str, decision_i: int, direction: int):
            entry_i = decision_i + 1
            if entry_i >= len(idx) or direction == 0:
                return
            row = dict(base)
            if decision_i < 2:          # the 15-minute window is not complete yet
                row["rvol15"], row["or15_atr"] = np.nan, np.nan
            if decision_i < 1:          # the 09:20 bar's volume is not known yet
                row["rvol5"] = np.nan
            row.update(setup=setup, direction=direction, decision=idx[decision_i],
                       entry_time=idx[entry_i] if entry_i < len(idx) else pd.NaT,
                       entry_minute=int(minutes[entry_i]),
                       since_open=c[decision_i] / o[0] - 1,
                       rel_nifty=(c[decision_i] / o[0] - 1) - nifty_since_open[decision_i],
                       rel_universe=(c[decision_i] / o[0] - 1) - uni_mean[decision_i],
                       nifty_since_open=nifty_since_open[decision_i],
                       vwap_dist_atr=(c[decision_i] - vwap[decision_i]) / (atr * prev_close[tk]),
                       cost=round_trip_cost(p.trade_value, int(minutes[entry_i]), p),
                       entry_price=o[entry_i])
            if complete:
                g, outcome, xi = _barrier(o, h, lo, c, entry_i, exit_i, direction,
                                          p.take_profit_atr * atr, p.stop_atr * atr)
                row.update(gross=g, outcome=outcome, net=g - row["cost"] if np.isfinite(g) else np.nan,
                           exit_time=idx[min(xi, len(idx) - 1)])
            out.append(row)

        in_play5 = np.isfinite(rvol5) and rvol5 >= p.rvol_min and base["or5_atr"] >= p.orb5_range_min_atr
        if in_play5:
            # Direction of the first candle, decided once the 09:20 bar's volume is known.
            add("ORB5", 1, int(np.sign(c[0] - o[0])))
        in_play15 = (np.isfinite(rvol15) and rvol15 >= p.rvol_min
                     and (abs(base["gap_atr"]) >= p.move_min_atr or base["or15_atr"] >= p.move_min_atr))
        if in_play15:
            for k in range(3, len(idx) - 1):
                if minutes[k + 1] > last_entry:
                    break
                if c[k] > or15_hi:
                    add("ORB15", k, 1)
                    break
                if c[k] < or15_lo:
                    add("ORB15", k, -1)
                    break
        if in_play15 or in_play5:
            for k in range(6, len(idx) - 1):
                if minutes[k + 1] > last_entry:
                    break
                d = (c[k] - vwap[k]) / (atr * prev_close[tk])
                if abs(d) >= p.vwap_dist_atr and abs(nifty_since_open[k]) < p.nifty_flat:
                    add("VWAP_FADE", k, -int(np.sign(d)))
                    break
    return out


def _hist_volume(bars: dict, day: pd.Timestamp, p: IntradayParams = P) -> dict:
    """Average volume of the first 5 and first 15 minutes over the previous
    `rvol_days` sessions, per ticker."""
    v = bars["volume"]
    sess = v.index.normalize()
    prior = sorted(set(sess[sess < day]))[-p.rvol_days:]
    if len(prior) < 5:
        return {}
    out = {}
    vp = v[sess.isin(prior)]
    rank = vp.groupby(vp.index.normalize()).cumcount().to_numpy()   # bar number within its session
    # Yahoo reports no volume for the 09:15 bar on most NSE stocks, so opening
    # volume is measured on the 09:20 bar ("5") and the 09:20-09:25 bars ("15").
    v5 = vp[rank == 1].mean()
    m15 = (rank == 1) | (rank == 2)
    v15 = vp[m15].groupby(vp.index.normalize()[m15]).sum().mean()
    for tk in v.columns:
        m5, m15 = v5.get(tk, np.nan), v15.get(tk, np.nan)
        if np.isfinite(m5) and m5 > 0:
            out[(tk, 5)] = m5
        if np.isfinite(m15) and m15 > 0:
            out[(tk, 15)] = m15
    return out


def build_setups(bars: dict, ctx: dict, p: IntradayParams = P) -> pd.DataFrame:
    """Setups for every session. The previous close and the opening-volume
    history are computed once for all sessions (same values as
    `_hist_volume`, which serves single-session scans)."""
    close, v = bars["close"], bars["volume"]
    sess = close.index.normalize()
    prev_close = close.groupby(sess).last().ffill().shift(1)
    rank = v.groupby(sess).cumcount().to_numpy()
    s1, s12 = rank == 1, (rank == 1) | (rank == 2)
    v5 = v[s1].groupby(sess[s1]).sum(min_count=1)
    v15 = v[s12].groupby(sess[s12]).sum(min_count=1)
    hv5 = v5.rolling(p.rvol_days, min_periods=5).mean().shift(1)
    hv15 = v15.rolling(p.rvol_days, min_periods=5).mean().shift(1)
    rows = []
    for day in prev_close.index:
        if day not in hv5.index or hv5.loc[day].isna().all():
            continue
        hv = {}
        for tk in close.columns:
            a, b = hv5.at[day, tk], hv15.at[day, tk] if day in hv15.index else np.nan
            if np.isfinite(a) and a > 0:
                hv[(tk, 5)] = a
            if np.isfinite(b) and b > 0:
                hv[(tk, 15)] = b
        rows += session_setups(day, bars, ctx, hv, p, prev_close=prev_close.loc[day])
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Meta-labelling and the walk-forward test
# --------------------------------------------------------------------------- #

META_FEATURES = ["direction", "rvol5", "rvol15", "gap_atr", "or5_atr", "or15_atr", "first_clv", "vix",
                 "ret_5d", "ret_20d", "log_traded_value", "entry_minute", "since_open", "rel_nifty",
                 "rel_universe", "nifty_since_open", "vwap_dist_atr", "is_orb5", "is_orb15", "is_vwap"]


def _design(s: pd.DataFrame) -> pd.DataFrame:
    X = s.assign(is_orb5=(s["setup"] == "ORB5").astype(float), is_orb15=(s["setup"] == "ORB15").astype(float),
                 is_vwap=(s["setup"] == "VWAP_FADE").astype(float))
    X = X[META_FEATURES].astype(float)
    # Signed versions: a feature's meaning flips with the trade's direction.
    for f in ("gap_atr", "since_open", "rel_nifty", "rel_universe", "vwap_dist_atr", "ret_5d", "ret_20d",
              "first_clv", "nifty_since_open"):
        X[f"{f}_x_dir"] = X[f] * X["direction"]
    return X


class MetaModel:
    def fit(self, s: pd.DataFrame):
        from sklearn.linear_model import LogisticRegression
        X = _design(s)
        self.mu, self.sd = X.mean(), X.std().replace(0, 1).fillna(1)
        Z = ((X - self.mu) / self.sd).fillna(0).clip(-5, 5)
        self.m = LogisticRegression(C=0.1, max_iter=1000).fit(Z, (s["net"] > 0).astype(int))
        self.cols = list(X.columns)
        return self

    def predict(self, s: pd.DataFrame) -> np.ndarray:
        X = _design(s)[self.cols]
        Z = ((X - self.mu) / self.sd).fillna(0).clip(-5, 5)
        return self.m.predict_proba(Z)[:, 1]


def walk_forward(setups: pd.DataFrame, p: IntradayParams = P) -> pd.DataFrame:
    """P(win after costs) for each session's setups from a model trained only on
    earlier sessions (labels close within the session, so no purge is needed)."""
    s = setups.dropna(subset=["net"]).sort_values("date").reset_index(drop=True)
    s["p_win"] = np.nan
    days = sorted(s["date"].unique())
    for i, day in enumerate(days):
        if i < p.min_train_sessions:
            continue
        tr = s[s["date"] < day]
        if len(tr) < 100 or tr["net"].gt(0).nunique() < 2:
            continue
        m = MetaModel().fit(tr)
        here = s["date"] == day
        s.loc[here, "p_win"] = m.predict(s[here])
    return s


def _stats(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"n": 0}
    per = t.groupby("date")["net"].mean()
    return {"n": len(t), "sessions": int(per.size), "win": float((t["net"] > 0).mean()),
            "gross": float(t["gross"].mean()), "net": float(t["net"].mean()), "t": nw_t(per.sort_index(), 0),
            "target": float((t["outcome"] == "target").mean()), "stop": float((t["outcome"] == "stop").mean())}


def evaluate(wf: pd.DataFrame, p: IntradayParams = P, seed: int = 0) -> dict:
    oos = wf.dropna(subset=["p_win"])
    res = {"params": asdict(p), "params_hash": p.hash(), "sessions_total": int(wf["date"].nunique()),
           "oos_sessions": int(oos["date"].nunique()),
           "start": str(pd.Timestamp(oos["date"].min()).date()) if len(oos) else None,
           "end": str(pd.Timestamp(oos["date"].max()).date()) if len(oos) else None, "setups": {}}
    rng = np.random.default_rng(seed)
    for setup in ["ORB5", "ORB15", "VWAP_FADE", "ALL"]:
        o = oos if setup == "ALL" else oos[oos["setup"] == setup]
        if o.empty:
            continue
        taken = o[o["p_win"] >= 0.5]
        half = sorted(o["date"].unique())
        mid = half[len(half) // 2] if half else None
        # Placebo: the same entries with a random direction.
        # (Reversing a trade negates its gross return; a barrier exit is not
        # symmetric, so this is an approximation used only as a sanity check.)
        flip = rng.choice([-1, 1], size=len(o))
        same = flip == o["direction"].to_numpy()
        plac = o.assign(gross=np.where(same, o["gross"], -o["gross"]))
        plac = plac.assign(net=plac["gross"] - plac["cost"])
        r = {"all_setups": _stats(o), "meta_filtered": _stats(taken),
             "first_half": _stats(taken[taken["date"] < mid]) if mid is not None else {},
             "second_half": _stats(taken[taken["date"] >= mid]) if mid is not None else {},
             "random_direction": _stats(plac)}
        for nm, lo_, hi_ in (("09:20-10:30", 0, 75), ("10:30-13:30", 75, 255), ("13:30-15:10", 255, 400)):
            r[f"time {nm}"] = _stats(taken[(taken["entry_minute"] >= lo_) & (taken["entry_minute"] < hi_)])
        r["vix <= 15"] = _stats(taken[taken["vix"] <= 15])
        r["vix > 15"] = _stats(taken[taken["vix"] > 15])
        for extra in (0.0005, 0.0010):
            r[f"costs +{extra:.2%}"] = _stats(taken.assign(net=taken["net"] - extra))
        m = r["meta_filtered"]
        ok = (m.get("n", 0) >= p.min_oos_trades and m["net"] > 0 and m["t"] >= 2.0
              and r["first_half"].get("net", -1) > 0 and r["second_half"].get("net", -1) > 0)
        a = r["all_setups"]
        if m.get("n", 0) < p.min_oos_trades and a.get("n", 0) >= p.min_oos_trades and a["net"] <= 0:
            # The filter takes too few trades to judge, but the setup itself has a clear record.
            r["verdict"] = "NO EDGE"
            r["reason"] = (f"taken on every signal ({a['n']:,} trades) it averages {a['net']:+.3%} after costs "
                           f"(t {a['t']:.1f}); the meta filter approves only {m.get('n', 0)}")
        elif m.get("n", 0) < p.min_oos_trades:
            r["verdict"] = "INSUFFICIENT DATA"
            r["reason"] = (f"{m.get('n', 0)} out-of-sample trades; at least {p.min_oos_trades} are needed. "
                           "Keep collecting: the store grows with every run.")
        elif ok:
            r["verdict"], r["reason"] = "PROVEN", "positive after costs (t >= 2) in both halves"
        else:
            r["verdict"], r["reason"] = "NO EDGE", "not positive after costs with t >= 2 in both halves"
        res["setups"][setup] = r
    return res


# --------------------------------------------------------------------------- #
# Reports and commands
# --------------------------------------------------------------------------- #

def _fmt(s: dict) -> str:
    if not s or not s.get("n"):
        return "| 0 | | | | | |"
    return (f"| {s['n']:,} | {s['win']:.0%} | {s['gross']:+.3%} | {s['net']:+.3%} | {s['t']:.1f} | "
            f"{s['target']:.0%} / {s['stop']:.0%} |")


def report(res: dict) -> str:
    L = ["# Intraday test (free data)", "",
         f"Sessions in the store: {res['sessions_total']}; out of sample: {res['oos_sessions']} "
         f"({res['start']} to {res['end']}). Parameters `{res['params_hash']}` fixed in "
         "`IntradayParams` before testing.", "",
         f"Costs per round trip at Rs {P.trade_value:,.0f}: {round_trip_cost(P.trade_value, 30):.3%} "
         f"(after 09:25), {round_trip_cost(P.trade_value, 5):.3%} (first 10 minutes), slippage included.", ""]
    for setup, r in res["setups"].items():
        L += [f"## {setup}: **{r['verdict']}**", "", r["reason"] + ".", "",
              "| Slice | Trades | Win after costs | Gross | Net | t (by session) | Target / stop hit |",
              "|---|---|---|---|---|---|---|"]
        for k in ["all_setups", "meta_filtered", "first_half", "second_half", "random_direction",
                  "time 09:20-10:30", "time 10:30-13:30", "time 13:30-15:10", "vix <= 15", "vix > 15",
                  "costs +0.05%", "costs +0.10%"]:
            L.append(f"| {k.replace('_', ' ')} " + _fmt(r.get(k, {})))
        L.append("")
    return "\n".join(L)


def _context_for(bars) -> dict:
    idx = bars["close"].index
    return daily_context(list(bars["close"].columns), idx.max().normalize(), idx.min().normalize())


def cmd_collect(args) -> None:
    src = getattr(args, "source", "yahoo")
    if src in ("fyers", "upstox") and args.resolution != "5":
        raise SystemExit("The intraday model is built on 5-minute bars (its opening windows count "
                         "5-minute bars); use --resolution 5.")
    if src == "fyers":
        from .fyers import backfill
        backfill(universe() + [INDEX], args.start, args.end, args.resolution)
    elif src == "upstox":
        from .upstox import backfill as up_backfill
        up_backfill(universe() + [INDEX], args.start, args.end, int(args.resolution))
    else:
        collect()


def cmd_test(args) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    bars = load_store()
    ctx = _context_for(bars)
    setups = build_setups(bars, ctx)
    _log(f"{len(setups):,} setups on {setups['date'].nunique() if len(setups) else 0} sessions")
    wf = walk_forward(setups)
    wf.to_csv(OUT / "setups_oos.csv.gz", index=False)
    res = evaluate(wf)
    tmp = OUT / "skill.tmp"
    tmp.write_text(json.dumps(res, default=lambda x: None if isinstance(x, float) and not np.isfinite(x) else x,
                              indent=1))
    os.replace(tmp, OUT / "skill.json")
    text = report(res)
    (OUT / "report.md").write_text(text)
    print(text)


def cmd_scan(args) -> None:
    """Today's setups on completed bars, scored by a model trained on every
    labelled session in the store, logged to the paper ledger."""
    OUT.mkdir(parents=True, exist_ok=True)
    src = getattr(args, "source", "yahoo")
    if src in ("fyers", "upstox"):
        if src == "fyers":
            from .fyers import today_bars
        else:
            from .upstox import today_bars
        live_bars = today_bars(universe() + [INDEX])
        if live_bars["close"].empty:
            print("No bars today: the market is closed (weekend or NSE holiday).")
            return
        bars = merge_into_store(live_bars)
    else:
        bars = collect()
    ctx = _context_for(bars)
    today = bars["close"].index.max().normalize()
    if today != pd.Timestamp.now("Asia/Kolkata").tz_localize(None).normalize():
        print(f"No bars today (latest session {today.date()}): the market is closed.")
        return
    hist = build_setups({f: v[v.index.normalize() < today] for f, v in bars.items()}, ctx).dropna(subset=["net"])
    skill = json.loads((OUT / "skill.json").read_text()) if (OUT / "skill.json").exists() else {"setups": {}}
    hv = _hist_volume(bars, today)
    last_bar = bars["close"].index.max()
    live = pd.DataFrame(session_setups(today, bars, ctx, hv, upto=last_bar - pd.Timedelta(minutes=5)))
    print(f"# Intraday scan, {last_bar} (completed bars only; Yahoo data, may lag)\n")
    if live.empty:
        print("No setups yet today.")
        return
    model = MetaModel().fit(hist) if len(hist) >= 100 else None
    live["p_win"] = model.predict(live) if model else np.nan
    fresh_after = last_bar - pd.Timedelta(minutes=10)
    live["fresh"] = pd.to_datetime(live["decision"]) >= fresh_after
    print(f"{int(live['fresh'].sum())} setups triggered on the last completed bars; "
          f"{int((~live['fresh']).sum())} earlier today (their entry has passed).\n")
    print("| Stock | Setup | Side | Triggered | Entry (next bar open) | Stop | Target | P(win after costs) | Status |")
    print("|---|---|---|---|---|---|---|---|---|")
    for _, r in live.sort_values(["fresh", "p_win"], ascending=[False, False]).iterrows():
        ref = r["entry_price"] if np.isfinite(r["entry_price"]) else \
            bars["close"][r["ticker"]].loc[:r["decision"]].iloc[-1]
        side = "LONG" if r["direction"] > 0 else "SHORT"
        stop = ref * (1 - r["direction"] * P.stop_atr * r["atr"])
        tgt = ref * (1 + r["direction"] * P.take_profit_atr * r["atr"])
        verdict = skill.get("setups", {}).get(r["setup"], {}).get("verdict", "UNTESTED")
        if not r["fresh"]:
            status = "missed (entry has passed)"
        elif verdict == "PROVEN" and r["p_win"] >= 0.5:
            status = "TRADE"
        else:
            status = f"PAPER ONLY ({verdict})"
        trig = pd.Timestamp(r["decision"]) + pd.Timedelta(minutes=5)
        print(f"| {r['ticker']} | {r['setup']} | {side} | {trig:%H:%M} | {ref:,.2f} | {stop:,.2f} | {tgt:,.2f} | "
              f"{r['p_win']:.0%} | {status} |")
    led = OUT / "paper_ledger.csv"
    live.assign(logged_at=str(pd.Timestamp.now("Asia/Kolkata"))).to_csv(
        led, mode="a", header=not led.exists(), index=False)
    print(f"\nLogged {len(live)} setups to {led}. Not financial advice; no orders are placed.")


def cmd_paper(args) -> None:
    led = OUT / "paper_ledger.csv"
    if not led.exists():
        print("No paper trades yet: run intraday-scan during market hours.")
        return
    ledger = pd.read_csv(led, parse_dates=["date", "decision"]).drop_duplicates(["date", "ticker", "setup"])
    bars = load_store()
    ctx = _context_for(bars)
    rows = []
    for day, g in ledger.groupby("date"):
        hv = _hist_volume(bars, day)
        res = pd.DataFrame(session_setups(day, bars, ctx, hv))
        if res.empty:
            continue
        m = g.merge(res[["ticker", "setup", "gross", "net", "outcome"]], on=["ticker", "setup"], how="left")
        rows.append(m)
    if not rows:
        print("Paper trades are not complete yet.")
        return
    r = pd.concat(rows)
    took = r[r["p_win"] >= 0.5]
    print(f"Paper setups: {len(r)}; scored >= 50%: {len(took)}; average net {took['net'].mean():+.3%}, "
          f"win after costs {(took['net'] > 0).mean():.0%}.")


def add_commands(sub) -> None:
    for name, fn, hlp in (("intraday-collect", cmd_collect, "add the latest Yahoo 5-minute bars to the store"),
                          ("intraday-test", cmd_test, "walk-forward test of the intraday setups"),
                          ("intraday-scan", cmd_scan, "today's intraday setups, logged to the paper ledger"),
                          ("intraday-paper", cmd_paper, "how the paper trades turned out")):
        sp = sub.add_parser(name, help=hlp)
        if name in ("intraday-collect", "intraday-scan"):
            sp.add_argument("--source", choices=["yahoo", "upstox", "fyers"], default="yahoo",
                            help="yahoo (last 60 sessions), upstox (no login; from Jan 2022) or "
                                 "fyers (your account; years)")
        if name == "intraday-collect":
            sp.add_argument("--start", default="2023-01-01", help="first day to download (fyers)")
            sp.add_argument("--end", default=None, help="last day (fyers; default today)")
            sp.add_argument("--resolution", default="5", help="minutes per bar (fyers)")
        sp.set_defaults(func=fn)
