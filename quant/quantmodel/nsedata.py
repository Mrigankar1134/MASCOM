"""Free NSE end-of-day data: delivery percentage and futures positioning.

    python -m quantmodel nse-collect --start 2016-01-01     # resumable, one day at a time

Sources (NSE archives, published each evening after the close):

* **Delivery** - ``archives/equities/mto/MTO_DDMMYYYY.DAT``: per symbol, the
  quantity traded and the quantity marked for delivery. Delivery % is the share
  of the day's volume that changed hands for keeps rather than intraday.
* **F&O bhavcopy** - stock futures close, open interest and its change.
  Legacy format ``content/historical/DERIVATIVES/YYYY/MON/foDDMONYYYYbhav.csv.zip``
  up to July 2024, then ``content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip``.

Point in time: a day's files appear in the evening, so every feature built from
them is lagged one trading day before use (`nse_features`).
"""

from __future__ import annotations

import io
import sys
import time
import zipfile

import numpy as np
import pandas as pd

from .data import CACHE_DIR, _atomic_csv

BASE = "https://nsearchives.nseindia.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
UDIFF_FROM = pd.Timestamp("2024-07-08")
PAUSE = 0.6
# Current ticker -> earlier NSE symbols, so renamed companies keep their history.
ALIASES = {"ETERNAL": ["ZOMATO"], "TMPV": ["TATAMOTORS"], "LTM": ["LTIM", "LTI"]}


def _log(m: str) -> None:
    print(f"[nse] {m}", file=sys.stderr, flush=True)


def _get(url: str, session=None) -> bytes | None:
    import requests
    s = session or requests
    for attempt in range(4):
        try:
            r = s.get(url, headers={"User-Agent": UA, "Referer": "https://www.nseindia.com/", "Accept": "*/*"},
                      timeout=60)
        except Exception:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 200 and r.content:
            return r.content
        time.sleep(2 ** attempt * 2)
    return None


def parse_mto(raw: bytes) -> pd.DataFrame:
    rows = []
    for line in raw.decode("latin-1").splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 7 and p[0] == "20" and p[3] == "EQ":
            try:
                rows.append((p[2], float(p[4]), float(p[5])))
            except ValueError:
                continue
    df = pd.DataFrame(rows, columns=["symbol", "traded_qty", "deliv_qty"])
    return df.drop_duplicates("symbol")


def parse_fo(raw: bytes, day: pd.Timestamp) -> pd.DataFrame:
    """Stock futures per symbol: near-month close, total open interest and its change."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    df = pd.read_csv(z.open(z.namelist()[0]))
    df.columns = [c.strip() for c in df.columns]
    if "INSTRUMENT" in df.columns:                       # legacy format
        f = df[df["INSTRUMENT"].str.strip() == "FUTSTK"].copy()
        f = f.rename(columns={"SYMBOL": "symbol", "EXPIRY_DT": "expiry", "CLOSE": "close", "OPEN_INT": "oi",
                              "CHG_IN_OI": "oi_chg"})
    else:                                                # UDiFF format
        f = df[df["FinInstrmTp"].astype(str).str.strip() == "STF"].copy()
        f = f.rename(columns={"TckrSymb": "symbol", "XpryDt": "expiry", "ClsPric": "close", "OpnIntrst": "oi",
                              "ChngInOpnIntrst": "oi_chg"})
    if f.empty:
        return pd.DataFrame(columns=["symbol", "fut_close", "fut_expiry", "oi", "oi_chg"])
    f["symbol"] = f["symbol"].astype(str).str.strip()
    f["expiry"] = pd.to_datetime(f["expiry"].astype(str).str.strip(), errors="coerce", dayfirst=True)
    f = f[f["expiry"] >= day]
    near = f.sort_values("expiry").groupby("symbol").first()
    tot = f.groupby("symbol")[["oi", "oi_chg"]].sum()
    out = pd.DataFrame({"fut_close": near["close"], "fut_expiry": near["expiry"]}).join(tot)
    return out.reset_index()


def _fo_url(day: pd.Timestamp) -> str:
    if day >= UDIFF_FROM:
        return f"{BASE}/content/fo/BhavCopy_NSE_FO_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"
    return f"{BASE}/content/historical/DERIVATIVES/{day:%Y}/{day.strftime('%b').upper()}/fo{day:%d}{day.strftime('%b').upper()}{day:%Y}bhav.csv.zip"


def _one_day(d: pd.Timestamp, root) -> None:
    import requests
    sess = requests.Session()
    dp, fp = root / "deliv" / f"{d:%Y%m%d}.csv.gz", root / "fo" / f"{d:%Y%m%d}.csv.gz"
    if not dp.exists():
        raw = _get(f"{BASE}/archives/equities/mto/MTO_{d:%d%m%Y}.DAT", sess)
        _atomic_csv(parse_mto(raw) if raw else pd.DataFrame(columns=["symbol", "traded_qty", "deliv_qty"]), dp)
        time.sleep(PAUSE)
    if not fp.exists():
        raw = _get(_fo_url(d), sess)
        _atomic_csv(parse_fo(raw, d) if raw else pd.DataFrame(columns=["symbol"]), fp)
        time.sleep(PAUSE)


def collect(days: list[pd.Timestamp], workers: int = 4) -> None:
    """Download and cache delivery and F&O data for each trading day
    (resumable; a few days in parallel, each worker pausing between requests)."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    root = CACHE_DIR / "nse"
    (root / "deliv").mkdir(parents=True, exist_ok=True)
    (root / "fo").mkdir(parents=True, exist_ok=True)
    todo = [d for d in days if not ((root / "deliv" / f"{d:%Y%m%d}.csv.gz").exists()
                                    and (root / "fo" / f"{d:%Y%m%d}.csv.gz").exists())]
    _log(f"{len(days) - len(todo)} days cached, {len(todo)} to download")
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_one_day, d, root) for d in todo]
        for i, f in enumerate(as_completed(futs), 1):
            f.result()
            if i % 100 == 0:
                _log(f"{i}/{len(todo)} downloaded")


def _read(kind: str) -> pd.DataFrame:
    files = sorted((CACHE_DIR / "nse" / kind).glob("*.csv.gz"))
    parts = []
    for f in files:
        df = pd.read_csv(f)
        if len(df):
            parts.append(df.assign(date=pd.Timestamp(f.name[:8])))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def panels(tickers: list[str]) -> dict[str, pd.DataFrame]:
    """date x ticker panels from the cache: delivery %, futures OI, OI change,
    futures basis (near-month future vs the stock's close, from the daily price data)."""
    sym_for = {}
    for t in tickers:
        s = t.removesuffix(".NS")
        for alt in [s] + ALIASES.get(s, []):
            sym_for[alt] = t
    out = {}
    dv = _read("deliv")
    if len(dv):
        dv = dv[dv["symbol"].isin(sym_for)].assign(ticker=lambda x: x["symbol"].map(sym_for))
        dv["deliv_pct"] = dv["deliv_qty"] / dv["traded_qty"].replace(0, np.nan)
        out["deliv_pct"] = dv.pivot_table(index="date", columns="ticker", values="deliv_pct", aggfunc="last")
    fo = _read("fo")
    if len(fo) and "oi" in fo:
        fo = fo[fo["symbol"].isin(sym_for)].assign(ticker=lambda x: x["symbol"].map(sym_for))
        for c in ("oi", "oi_chg", "fut_close"):
            out[c] = fo.pivot_table(index="date", columns="ticker", values=c, aggfunc="last")
    return out


NSE_FEATURES = ["deliv_pct_20", "deliv_z_60", "deliv_trend", "oi_chg_5", "oi_price_5", "basis"]


def nse_features(close: pd.DataFrame, pan: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Daily features, lagged one trading day (the files appear after the close).
    Stocks without futures get NaN for the F&O features."""
    idx, cols = close.index, close.columns
    nan = pd.DataFrame(np.nan, index=idx, columns=cols)
    f = {}
    if "deliv_pct" in pan:
        d = pan["deliv_pct"].reindex(index=idx, columns=cols)
        f["deliv_pct_20"] = d.rolling(20, min_periods=10).mean()
        m60, s60 = d.rolling(60, min_periods=30).mean(), d.rolling(60, min_periods=30).std()
        f["deliv_z_60"] = (d.rolling(5, min_periods=3).mean() - m60) / s60
        f["deliv_trend"] = d.rolling(5, min_periods=3).mean() - m60
    if "oi" in pan:
        oi = pan["oi"].reindex(index=idx, columns=cols).replace(0, np.nan)
        f["oi_chg_5"] = oi / oi.shift(5) - 1
        r5 = close / close.shift(5) - 1
        f["oi_price_5"] = np.sign(r5) * f["oi_chg_5"]      # + long build-up / short build-down, - covering / unwinding
        fc = pan["fut_close"].reindex(index=idx, columns=cols)
        f["basis"] = fc / close - 1
    return {k: (f[k] if k in f else nan).shift(1) for k in NSE_FEATURES}


def cmd_collect(args) -> None:
    from .data import download_series
    nifty = download_series("^NSEI", start=args.start)
    days = [d for d in nifty.dropna().index if d >= pd.Timestamp(args.start)]
    if args.end:
        days = [d for d in days if d <= pd.Timestamp(args.end)]
    _log(f"{len(days)} trading days from {days[0].date()} to {days[-1].date()}")
    collect(days)
    from .intraday import universe
    pan = panels(universe())
    for k, v in pan.items():
        cov = v.notna().mean()
        _log(f"{k}: {v.shape[0]} days; tickers with data on >50% of days: {(cov > 0.5).sum()}/{len(universe())}")


def add_commands(sub) -> None:
    sp = sub.add_parser("nse-collect", help="download NSE delivery % and F&O positioning (run on the server)")
    sp.add_argument("--start", default="2016-01-01")
    sp.add_argument("--end", default=None)
    sp.set_defaults(func=cmd_collect)
