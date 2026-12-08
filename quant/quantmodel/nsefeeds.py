"""Free NSE files used by the daily checks and the news gate (best effort: each returns None
when NSE does not answer, and the caller reports the check as not done).

* equity list (symbol <-> company name), for mapping announcements to tickers
* CM bhavcopy (official closing prices), to cross-check Yahoo before `plan` writes weights
* price bands (2% / 5% bands are a sign of surveillance or distress)
* ASM / GSM surveillance lists (NSE website API, needs its cookies)
* RSS: online announcements and corporate actions
"""

from __future__ import annotations

import io
import time
import xml.etree.ElementTree as ET
import zipfile

import pandas as pd

from .data import CACHE_DIR
from .nsedata import BASE, UA, _get

WWW = "https://www.nseindia.com"


def _session():
    import requests
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "*/*", "Referer": WWW + "/"})
    try:
        s.get(WWW, timeout=20)                   # sets the cookies the website API wants
    except Exception:                            # noqa: BLE001
        pass
    return s


def equity_list() -> pd.DataFrame | None:
    path = CACHE_DIR / "nse" / "EQUITY_L.csv"
    fresh = path.exists() and (time.time() - path.stat().st_mtime) < 7 * 86400
    if not fresh:
        raw = _get(f"{BASE}/content/equities/EQUITY_L.csv")
        if raw:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df.columns = [c.strip().upper() for c in df.columns]
    return df.rename(columns={"SYMBOL": "symbol", "NAME OF COMPANY": "name"})[["symbol", "name"]]


def cm_bhavcopy(day: pd.Timestamp) -> pd.DataFrame | None:
    """Official closes for one session (UDiFF format)."""
    raw = _get(f"{BASE}/content/cm/BhavCopy_NSE_CM_0_0_0_{day:%Y%m%d}_F_0000.csv.zip")
    if not raw:
        return None
    z = zipfile.ZipFile(io.BytesIO(raw))
    df = pd.read_csv(z.open(z.namelist()[0]))
    df.columns = [c.strip() for c in df.columns]
    df = df[df["SctySrs"].astype(str).str.strip().isin(["EQ", "BE", "BZ"])]
    return pd.DataFrame({"symbol": df["TckrSymb"].astype(str).str.strip(), "series": df["SctySrs"].str.strip(),
                         "close": pd.to_numeric(df["ClsPric"], errors="coerce")}).drop_duplicates("symbol")


def price_bands() -> pd.DataFrame | None:
    raw = _get(f"{BASE}/content/equities/sec_list.csv")
    if not raw:
        return None
    df = pd.read_csv(io.BytesIO(raw))
    df.columns = [c.strip().lower() for c in df.columns]
    band = next((c for c in df.columns if "band" in c), None)
    if band is None or "symbol" not in df:
        return None
    return pd.DataFrame({"symbol": df["symbol"].astype(str).str.strip(),
                         "series": df.get("series", pd.Series("EQ", index=df.index)).astype(str).str.strip(),
                         "band": pd.to_numeric(df[band], errors="coerce")})


def surveillance() -> dict[str, str] | None:
    """{symbol: 'ASM stage' / 'GSM stage'} from the NSE website API, or None if unreachable."""
    s = _session()
    out, ok = {}, False
    for kind, url in (("ASM", f"{WWW}/api/reportASM"), ("GSM", f"{WWW}/api/reportGSM")):
        try:
            r = s.get(url, timeout=30)
            if r.status_code != 200:
                continue
            js = r.json()
            ok = True
        except Exception:                        # noqa: BLE001
            continue
        rows = []
        if isinstance(js, dict):
            for v in js.values():
                if isinstance(v, dict) and isinstance(v.get("data"), list):
                    rows += v["data"]
                elif isinstance(v, list):
                    rows += [x for x in v if isinstance(x, dict)]
        for x in rows:
            sym = str(x.get("symbol") or x.get("Symbol") or "").strip()
            if sym:
                stage = str(x.get("asmSurvIndicator") or x.get("gsmStage") or x.get("stage") or "").strip()
                out[sym] = f"{kind} {stage}".strip()
    return out if ok else None


def rss(name: str) -> list[dict] | None:
    """Items of an NSE RSS feed: Online_announcements, Corporate_action, ..."""
    raw = _get(f"{BASE}/content/RSS/{name}.xml")
    if not raw:
        return None
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return None
    items = []
    for it in root.iter("item"):
        g = lambda k: (it.findtext(k) or "").strip()  # noqa: E731
        items.append({"title": g("title"), "link": g("link"), "description": g("description"), "pubDate": g("pubDate")})
    return items
