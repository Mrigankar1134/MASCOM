"""Fyers API v3: free intraday history and today's bars, for the intraday model.

Run this on your own computer: your app secret stays there, and Fyers needs a
browser login once a day.

1. In the Fyers API dashboard, create an app and set its redirect URL
   (for example https://127.0.0.1/). Note the App ID (like "XXXXXXXX-100") and
   the secret key.
2. Put them in ``~/.quantmodel/fyers.env`` (or in environment variables):

       FYERS_APP_ID=XXXXXXXX-100
       FYERS_SECRET_KEY=...
       FYERS_REDIRECT_URI=https://127.0.0.1/

3. Each trading day, log in:

       python -m quantmodel fyers-login

   It prints a link. Log in to Fyers in your browser; you land on the redirect
   URL with ``auth_code=...`` in the address bar (the page itself may not
   load). Paste that whole address into the terminal. The access token is
   saved to ``~/.quantmodel/fyers_token.json`` for the day.

4. Download history into the bar store, and use Fyers for live scans:

       python -m quantmodel intraday-collect --source fyers --start 2023-01-01
       python -m quantmodel intraday-scan --source fyers

Endpoints and formats follow the official ``fyers-apiv3`` SDK:
login at ``/api/v3/generate-authcode``, token from ``/api/v3/validate-authcode``
with ``appIdHash = sha256("APP_ID:SECRET")``, candles from ``/data/history``
with the header ``Authorization: APP_ID:ACCESS_TOKEN``.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import time
import urllib.parse
from pathlib import Path

import pandas as pd

from .data import CACHE_DIR, _atomic_csv

API = "https://api-t1.fyers.in/api/v3"
DATA = "https://api-t1.fyers.in/data"
HOME = Path(os.environ.get("QUANTMODEL_HOME", Path.home() / ".quantmodel"))
CHUNK_DAYS = 90            # minute-resolution history is requested in windows of this length
# Measured Dec 2026: 5-minute history reaches back only some months (June 2026 served, June
# 2025 not); daily bars back to 2022. Upstox (from January 2022) is the history source.
PAUSE = 1.2                # seconds between requests: faster bursts get "Invalid input" from /data/history


def _log(m: str) -> None:
    print(f"[fyers] {m}", file=sys.stderr, flush=True)


def config() -> dict[str, str]:
    """App ID, secret and redirect URL from the environment or ~/.quantmodel/fyers.env."""
    cfg = {}
    path = HOME / "fyers.env"
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("FYERS_APP_ID", "FYERS_SECRET_KEY", "FYERS_REDIRECT_URI"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    missing = [k for k in ("FYERS_APP_ID", "FYERS_SECRET_KEY", "FYERS_REDIRECT_URI") if not cfg.get(k)]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)}: set them in {path} or the environment "
                         "(see `python -m quantmodel fyers-login --help`).")
    return cfg


def app_id_hash(app_id: str, secret: str) -> str:
    return hashlib.sha256(f"{app_id}:{secret}".encode()).hexdigest()


def login_url(cfg: dict, state: str = "quantmodel") -> str:
    q = urllib.parse.urlencode({"client_id": cfg["FYERS_APP_ID"], "redirect_uri": cfg["FYERS_REDIRECT_URI"],
                                "response_type": "code", "state": state})
    return f"{API}/generate-authcode?{q}"


def parse_auth_code(text: str) -> str:
    """The auth code from a pasted redirect address, or the code itself."""
    text = text.strip()
    if "?" in text or "=" in text:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(text).query or text)
        for k in ("auth_code", "code"):
            if q.get(k):
                return q[k][0]
        raise SystemExit("No auth_code in that address. Paste the full address you were redirected to.")
    return text


def _today_ist() -> str:
    return str(pd.Timestamp.now("Asia/Kolkata").date())


def exchange(cfg: dict, auth_code: str, post=None) -> dict:
    """Swap the auth code for an access token and save it for today."""
    import requests
    post = post or requests.post
    body = {"grant_type": "authorization_code", "appIdHash": app_id_hash(cfg["FYERS_APP_ID"], cfg["FYERS_SECRET_KEY"]),
            "code": auth_code}
    r = post(f"{API}/validate-authcode", json=body, timeout=30).json()
    if r.get("s") != "ok" or not r.get("access_token"):
        raise SystemExit(f"Fyers refused the auth code: {r.get('message', r)}")
    tok = {"access_token": r["access_token"], "date": _today_ist()}
    HOME.mkdir(parents=True, exist_ok=True)
    path = HOME / "fyers_token.json"
    path.write_text(json.dumps(tok))
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    return tok


def access_token() -> str:
    path = HOME / "fyers_token.json"
    if not path.exists():
        raise SystemExit("No Fyers token: run `python -m quantmodel fyers-login` first.")
    tok = json.loads(path.read_text())
    if tok.get("date") != _today_ist():
        raise SystemExit("The Fyers token is from an earlier day: run `python -m quantmodel fyers-login`.")
    return tok["access_token"]


def symbol(ticker: str) -> str:
    """Yahoo-style ticker to a Fyers symbol: RELIANCE.NS -> NSE:RELIANCE-EQ."""
    if ticker == "^NSEI":
        return "NSE:NIFTY50-INDEX"
    return f"NSE:{ticker.removesuffix('.NS')}-EQ"


def history(app_id: str, token: str, sym: str, start: str, end: str, resolution: str = "5",
            get=None, pause: float = PAUSE) -> pd.DataFrame:
    """Candles between two dates (inclusive), requested in CHUNK_DAYS windows.
    Index: bar start in IST (tz-naive); columns open, high, low, close, volume."""
    import requests
    get = get or requests.get
    headers = {"Authorization": f"{app_id}:{token}", "version": "3"}
    rows = []
    a, b = pd.Timestamp(start), pd.Timestamp(end)
    while a <= b:
        e = min(a + pd.Timedelta(days=CHUNK_DAYS - 1), b)
        params = {"symbol": sym, "resolution": resolution, "date_format": "1",
                  "range_from": a.strftime("%Y-%m-%d"), "range_to": e.strftime("%Y-%m-%d"), "cont_flag": "1"}
        for attempt in range(5):
            resp = get(f"{DATA}/history", params=params, headers=headers, timeout=30)
            code = getattr(resp, "status_code", 200)
            if code == 429:
                time.sleep(2 ** attempt * 2)
                continue
            r = resp.json()
            break
        else:
            raise SystemExit(f"Fyers kept rate-limiting {sym}; try again later.")
        if r.get("s") == "ok":
            rows += r.get("candles", [])
        elif r.get("s") != "no_data" and "no data" not in str(r.get("message", "")).lower():
            if r.get("code") in (-8, -15, -16, -17) or "token" in str(r.get("message", "")).lower():
                raise SystemExit(f"Fyers token rejected ({r.get('message')}): run fyers-login again.")
            _log(f"{sym} {params['range_from']}..{params['range_to']}: {r.get('message', r)}")
        time.sleep(pause)
        a = e + pd.Timedelta(days=1)
    if not rows:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "volume"]).drop_duplicates("t")
    idx = pd.to_datetime(df["t"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    return df.drop(columns="t").set_index(pd.DatetimeIndex(idx)).sort_index().astype(float)


def backfill(tickers: list[str], start: str, end: str | None = None, resolution: str = "5",
             get=None, pause: float = PAUSE) -> dict[str, pd.DataFrame]:
    """Download every ticker (resumable: each finished ticker is cached), then
    merge everything into the intraday bar store."""
    from . import intraday as I
    cfg = config()
    tok = access_token()
    end = end or _today_ist()
    cache = CACHE_DIR / "fyers" / f"{resolution}_{start}_{end}"
    cache.mkdir(parents=True, exist_ok=True)
    frames = {}
    for i, t in enumerate(tickers, 1):
        path = cache / f"{t.replace('^', 'IDX_')}.csv.gz"
        if path.exists():
            df = pd.read_csv(path, index_col=0, parse_dates=True)
        else:
            df = history(cfg["FYERS_APP_ID"], tok, symbol(t), start, end, resolution, get=get, pause=pause)
            _atomic_csv(df, path)
            _log(f"{i}/{len(tickers)} {t}: {len(df):,} bars")
        if len(df):
            frames[t] = df
    if not frames:
        raise SystemExit("Fyers returned no data.")
    new = {f: pd.DataFrame({t: df[f] for t, df in frames.items()}) for f in I.FIELDS}
    interval = f"{resolution}m"
    return I.merge_into_store(new, interval)


def today_bars(tickers: list[str], resolution: str = "5", get=None, pause: float = PAUSE) -> dict[str, pd.DataFrame]:
    """Today's bars so far, for a live scan (about 4 minutes for 180 stocks at the safe pace).
    A stock that stays rate-limited is skipped rather than stopping the scan."""
    from . import intraday as I
    cfg = config()
    tok = access_token()
    day = _today_ist()
    frames, skipped = {}, []
    for t in tickers:
        try:
            df = history(cfg["FYERS_APP_ID"], tok, symbol(t), day, day, resolution, get=get, pause=pause)
        except SystemExit as e:
            if "rate-limiting" not in str(e):
                raise                          # a rejected token stops the whole fetch
            skipped.append(t)
            time.sleep(5)
            continue
        if len(df):
            frames[t] = df
    if skipped:
        _log(f"rate-limited, skipped {len(skipped)}: {', '.join(skipped[:10])}")
    return {f: pd.DataFrame({t: df[f] for t, df in frames.items()}) for f in I.FIELDS}


def cmd_login(args) -> None:
    """Interactive by default. --print-url and --code split the two halves, so
    the login can be driven without a terminal (for example over AWS SSM)."""
    cfg = config()
    if getattr(args, "print_url", False):
        print(login_url(cfg))
        return
    if getattr(args, "code", None):
        exchange(cfg, parse_auth_code(args.code))
        print(f"Saved today's Fyers token to {HOME / 'fyers_token.json'}.")
        return
    print("1. Open this link and log in to Fyers:\n")
    print("   " + login_url(cfg) + "\n")
    print("2. You will land on your redirect address (the page may not load).")
    raw = input("   Paste that full address here: ")
    exchange(cfg, parse_auth_code(raw))
    print(f"Saved today's Fyers token to {HOME / 'fyers_token.json'}.")


def add_commands(sub) -> None:
    sp = sub.add_parser("fyers-login", help="daily Fyers login (run on your own computer)",
                        description=__doc__, formatter_class=__import__("argparse").RawDescriptionHelpFormatter)
    sp.add_argument("--print-url", action="store_true", help="only print today's login link")
    sp.add_argument("--code", help="the redirect address (or auth code) after logging in")
    sp.set_defaults(func=cmd_login)
