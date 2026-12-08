"""Fyers adapter, with every HTTP call simulated (no network, no account)."""

from __future__ import annotations

import hashlib
import json

import pandas as pd
import pytest

from quantmodel import fyers as FY


class Resp:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def json(self):
        return self.payload


def test_hash_url_code_and_symbols():
    assert FY.app_id_hash("ABC-100", "s3cret") == hashlib.sha256(b"ABC-100:s3cret").hexdigest()
    url = FY.login_url({"FYERS_APP_ID": "ABC-100", "FYERS_REDIRECT_URI": "https://127.0.0.1/"})
    assert url.startswith("https://api-t1.fyers.in/api/v3/generate-authcode?")
    assert "client_id=ABC-100" in url and "response_type=code" in url
    assert FY.parse_auth_code("https://127.0.0.1/?s=ok&code=200&auth_code=XYZ&state=q") == "XYZ"
    assert FY.parse_auth_code("  XYZ  ") == "XYZ"
    assert FY.symbol("RELIANCE.NS") == "NSE:RELIANCE-EQ"
    assert FY.symbol("M&M.NS") == "NSE:M&M-EQ"
    assert FY.symbol("BAJAJ-AUTO.NS") == "NSE:BAJAJ-AUTO-EQ"
    assert FY.symbol("^NSEI") == "NSE:NIFTY50-INDEX"


def test_history_chunks_converts_to_ist_and_retries(monkeypatch):
    monkeypatch.setattr(FY.time, "sleep", lambda s: None)
    calls = []

    def get(url, params, headers, timeout):
        calls.append((params["range_from"], params["range_to"]))
        assert headers["Authorization"] == "ABC-100:TOK" and url.endswith("/data/history")
        if len(calls) == 1:
            return Resp({}, status=429)                     # rate limited once
        t = int(pd.Timestamp(params["range_from"] + " 09:15", tz="Asia/Kolkata").timestamp())
        return Resp({"s": "ok", "candles": [[t, 10, 11, 9, 10.5, 1000]]})

    df = FY.history("ABC-100", "TOK", "NSE:X-EQ", "2024-01-01", "2024-06-30", get=get, pause=0)
    windows = calls[1:]
    assert windows[0] == ("2024-01-01", "2024-03-30")      # 90-day windows
    assert windows[-1][1] == "2024-06-30"
    assert df.index[0] == pd.Timestamp("2024-01-01 09:15")  # bar start, IST, tz-naive
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]


def test_token_is_saved_privately_and_only_valid_today(tmp_path, monkeypatch):
    monkeypatch.setattr(FY, "HOME", tmp_path)
    cfg = {"FYERS_APP_ID": "ABC-100", "FYERS_SECRET_KEY": "s3cret", "FYERS_REDIRECT_URI": "x"}
    seen = {}

    def post(url, json, timeout):
        seen.update(json)
        return Resp({"s": "ok", "access_token": "TOK"})
    FY.exchange(cfg, "CODE", post=post)
    assert seen == {"grant_type": "authorization_code", "appIdHash": FY.app_id_hash("ABC-100", "s3cret"),
                    "code": "CODE"}
    path = tmp_path / "fyers_token.json"
    assert (path.stat().st_mode & 0o077) == 0               # readable by the owner only
    assert FY.access_token() == "TOK"
    path.write_text(json.dumps({"access_token": "TOK", "date": "2000-01-01"}))
    with pytest.raises(SystemExit):
        FY.access_token()
