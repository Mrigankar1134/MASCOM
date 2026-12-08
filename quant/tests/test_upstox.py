"""Upstox adapter, with every HTTP call simulated (no network)."""

from __future__ import annotations

import gzip
import json

import pandas as pd

from quantmodel import upstox as U


class Resp:
    def __init__(self, payload=None, status=200, content=b""):
        self.payload, self.status_code, self.content = payload, status, content

    def json(self):
        return self.payload

    def raise_for_status(self):
        pass


def test_history_month_windows_encoding_ist_and_retry(monkeypatch):
    monkeypatch.setattr(U.time, "sleep", lambda s: None)
    urls = []

    def get(url, headers, timeout):
        urls.append(url)
        if len(urls) == 1:
            return Resp(status=429)
        frm = url.rsplit("/", 1)[1]
        return Resp({"status": "success", "data": {"candles": [
            [f"{frm}T09:20:00+05:30", 11, 12, 10, 11.5, 200, 0],
            [f"{frm}T09:15:00+05:30", 10, 11, 9, 10.5, 100, 0]]}})   # newest first, as Upstox sends

    df = U.history("NSE_EQ|INE002A01018", "2024-01-15", "2024-03-10", get=get, pause=0)
    calls = urls[1:]
    assert "NSE_EQ%7CINE002A01018/minutes/5/2024-01-31/2024-01-15" in calls[0]     # to/from, one month
    assert calls[1].endswith("/2024-02-29/2024-02-01") and calls[2].endswith("/2024-03-10/2024-03-01")
    assert df.index[0] == pd.Timestamp("2024-01-15 09:15")                           # IST, ascending
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]


def test_history_never_asks_before_2022():
    seen = []

    def get(url, headers, timeout):
        seen.append(url)
        return Resp({"status": "success", "data": {"candles": []}})
    U.history("K", "2020-01-01", "2022-01-10", get=get, pause=0)
    assert len(seen) == 1 and seen[0].endswith("/2022-01-10/2022-01-01")


def test_instrument_keys_map_tickers(tmp_path, monkeypatch):
    monkeypatch.setattr(U, "CACHE_DIR", tmp_path)
    rows = [{"segment": "NSE_EQ", "instrument_type": "EQ", "trading_symbol": "M&M", "instrument_key": "NSE_EQ|INE101A01026"},
            {"segment": "NSE_FO", "instrument_type": "FUT", "trading_symbol": "M&M FUT", "instrument_key": "X"}]
    blob = gzip.compress(json.dumps(rows).encode())
    keys = U.instrument_keys(get=lambda url, timeout: Resp(content=blob))
    assert keys["M&M.NS"] == "NSE_EQ|INE101A01026" and keys["^NSEI"] == "NSE_INDEX|Nifty 50"
    assert "M&M FUT.NS" not in keys
