"""NSE website API (www.nseindia.com/api/...): announcements, large deals, quarterly results (XBRL),
shareholding and pledges. Needs the site's cookies, a browser User-Agent and gentle pacing; runs on
the server. Every response is cached on disk, so backfills resume where they stopped."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time

from .data import CACHE_DIR
from .nsedata import UA

WWW = "https://www.nseindia.com"
ROOT = CACHE_DIR / "nse" / "api"
PAUSE = 1.0


def _log(m: str) -> None:
    print(f"[nseapi] {m}", file=sys.stderr, flush=True)


class Client:
    def __init__(self):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept": "application/json,text/plain,*/*",
                               "Referer": WWW + "/", "Accept-Language": "en-US,en;q=0.9"})
        self._warm()

    def _warm(self):
        try:
            self.s.get(WWW, timeout=20)
            self.s.get(WWW + "/market-data/live-equity-market", timeout=20)
        except Exception:                        # noqa: BLE001
            pass

    def get(self, url: str, kind: str = "json", cache: bool = True, ttl: float | None = None):
        key = hashlib.sha1(url.encode()).hexdigest()
        path = ROOT / kind / key[:2] / key
        if cache and path.exists() and (ttl is None or time.time() - path.stat().st_mtime < ttl):
            raw = path.read_bytes()
            return json.loads(raw) if kind == "json" else raw.decode("utf-8", "ignore")
        for attempt in range(4):
            try:
                r = self.s.get(url, timeout=60)
            except Exception:                    # noqa: BLE001
                time.sleep(2 ** attempt)
                continue
            if r.status_code in (401, 403):
                self._warm()
                time.sleep(2 + 2 ** attempt)
                continue
            if r.status_code == 404:
                return None
            if r.status_code == 200 and r.content:
                time.sleep(PAUSE)
                if cache:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(r.content)
                return r.json() if kind == "json" else r.text
            time.sleep(2 ** attempt * 2)
        return None


def announcements(c: Client, start, end, cache: bool = True) -> list[dict]:
    url = f"{WWW}/api/corporate-announcements?index=equities&from_date={start:%d-%m-%Y}&to_date={end:%d-%m-%Y}"
    js = c.get(url, cache=cache)
    return js if isinstance(js, list) else []


def latest_announcements(c: Client) -> list[dict]:
    js = c.get(f"{WWW}/api/corporate-announcements?index=equities", cache=False)
    return js if isinstance(js, list) else []


def deals_history(c: Client, kind: str, start, end, cache: bool = True) -> list[dict]:
    """kind: 'bulk_deals' or 'block_deals'."""
    url = (f"{WWW}/api/historicalOR/bulk-block-short-deals?optionType={kind}"
           f"&from={start:%d-%m-%Y}&to={end:%d-%m-%Y}")
    js = c.get(url, cache=cache)
    return (js or {}).get("data", []) if isinstance(js, dict) else []


def deals_history_csv(c: Client, kind: str, start, end, cache: bool = True) -> list[dict]:
    """The CSV form returns every row; the JSON form stops at 70 rows per request."""
    import io

    import pandas as pd
    url = (f"{WWW}/api/historicalOR/bulk-block-short-deals?optionType={kind}"
           f"&from={start:%d-%m-%Y}&to={end:%d-%m-%Y}&csv=true")
    text = c.get(url, kind="csv", cache=cache)
    if not text or "Symbol" not in text[:300]:
        return []
    df = pd.read_csv(io.StringIO(text.lstrip("\ufeff").lstrip("ï»¿")), dtype=str)
    df.columns = [str(x).strip().strip('"') for x in df.columns]
    ren = {"Date": "BD_DT_DATE", "Symbol": "BD_SYMBOL", "Security Name": "BD_SCRIP_NAME", "Client Name": "BD_CLIENT_NAME",
           "Buy / Sell": "BD_BUY_SELL", "Quantity Traded": "BD_QTY_TRD", "Trade Price / Wght. Avg. Price": "BD_TP_WATP",
           "Remarks": "BD_REMARKS"}
    df = df.rename(columns=ren)
    for col in ("BD_QTY_TRD", "BD_TP_WATP"):
        df[col] = pd.to_numeric(df[col].astype(str).str.replace(",", "").str.strip(), errors="coerce")
    for col in ("BD_DT_DATE", "BD_SYMBOL", "BD_SCRIP_NAME", "BD_CLIENT_NAME", "BD_BUY_SELL"):
        df[col] = df[col].astype(str).str.strip()
    return df.to_dict("records")


def deals_snapshot(c: Client) -> dict:
    js = c.get(f"{WWW}/api/snapshot-capital-market-largedeal", cache=False)
    return js if isinstance(js, dict) else {}


def results_list(c: Client, symbol: str, ttl: float = 7 * 86400) -> list[dict]:
    js = c.get(f"{WWW}/api/corporates-financial-results?index=equities&period=Quarterly&symbol={symbol}", ttl=ttl)
    return js if isinstance(js, list) else []


def shareholding(c: Client, symbol: str, ttl: float = 7 * 86400) -> list[dict]:
    js = c.get(f"{WWW}/api/corporate-share-holdings-master?index=equities&symbol={symbol}", ttl=ttl)
    return js if isinstance(js, list) else []


def pledge(c: Client, symbol: str, ttl: float = 86400) -> dict:
    js = c.get(f"{WWW}/api/corporate-pledgedata?index=equities&symbol={symbol}", ttl=ttl)
    return js if isinstance(js, dict) else {}


TAG = re.compile(r"<in-[a-z\-]+:([A-Za-z0-9]+)\b[^>]*contextRef=\"([^\"]+)\"[^>]*>\s*([-0-9.Ee+]+)\s*<")


def xbrl_values(text: str) -> dict[str, float]:
    """Numeric facts of the current quarter (context 'OneD'), the reporting date ('OneI'), and the
    year to date ('FourD', stored as 'Tag@ytd'; the cash-flow statement is year to date)."""
    out = {}
    for tag, ctx, val in TAG.findall(text or ""):
        key = tag if ctx in ("OneD", "OneI") else f"{tag}@ytd" if ctx == "FourD" else None
        if key and key not in out:
            try:
                out[key] = float(val)
            except ValueError:
                continue
    return out
