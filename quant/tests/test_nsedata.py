"""NSE end-of-day parsers and point-in-time features (no network)."""

from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd

from quantmodel import nsedata as N


def test_parse_mto_keeps_eq_series():
    raw = (b"Security Wise Delivery Position\n10,MTO,04012016,1,1\nTrade Date <04-JAN-2016>\n"
           b"Record Type,Sr No,Name,Qty,Deliv,Pct\n20,1,RELIANCE,EQ,1000,700,70.00\n20,2,RELIANCE,BE,50,50,100\n")
    df = N.parse_mto(raw)
    assert df.to_dict("records") == [{"symbol": "RELIANCE", "traded_qty": 1000.0, "deliv_qty": 700.0}]


def _zip(text: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", text)
    return b.getvalue()


def test_parse_fo_both_formats():
    day = pd.Timestamp("2024-01-02")
    legacy = ("INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,SETTLE_PR,CONTRACTS,VAL_INLAKH,"
              "OPEN_INT,CHG_IN_OI,TIMESTAMP\n"
              "FUTSTK,SBIN,25-Jan-2024,0,XX,1,1,1,610,610,1,1,1000,100,02-JAN-2024\n"
              "FUTSTK,SBIN,29-Feb-2024,0,XX,1,1,1,615,615,1,1,200,-10,02-JAN-2024\n"
              "OPTSTK,SBIN,25-Jan-2024,600,CE,1,1,1,20,20,1,1,999,9,02-JAN-2024\n")
    f = N.parse_fo(_zip(legacy), day).set_index("symbol")
    assert f.loc["SBIN", "fut_close"] == 610 and f.loc["SBIN", "oi"] == 1200 and f.loc["SBIN", "oi_chg"] == 90
    udiff = ("TradDt,FinInstrmTp,TckrSymb,XpryDt,ClsPric,OpnIntrst,ChngInOpnIntrst\n"
             "2024-07-08,STF,SBIN,2024-07-25,850,500,50\n2024-07-08,STO,SBIN,2024-07-25,10,999,9\n")
    g = N.parse_fo(_zip(udiff), pd.Timestamp("2024-07-08")).set_index("symbol")
    assert g.loc["SBIN", "fut_close"] == 850 and g.loc["SBIN", "oi"] == 500


def test_features_are_lagged_one_day():
    idx = pd.bdate_range("2024-01-01", periods=80)
    close = pd.DataFrame({"A.NS": np.linspace(100, 120, 80)}, index=idx)
    d = pd.DataFrame({"A.NS": np.r_[np.full(79, 0.4), 0.9]}, index=idx)      # jump on the last day
    f = N.nse_features(close, {"deliv_pct": d})
    assert f["deliv_trend"]["A.NS"].iloc[-1] == f["deliv_trend"]["A.NS"].iloc[-1]   # finite
    assert abs(f["deliv_trend"]["A.NS"].iloc[-1]) < 1e-9                        # the jump is not visible yet


def test_aliases_map_old_symbols(tmp_path, monkeypatch):
    monkeypatch.setattr(N, "CACHE_DIR", tmp_path)
    (tmp_path / "nse" / "deliv").mkdir(parents=True)
    pd.DataFrame({"symbol": ["ZOMATO"], "traded_qty": [100.0], "deliv_qty": [40.0]}).to_csv(
        tmp_path / "nse" / "deliv" / "20240102.csv.gz", index=False)
    p = N.panels(["ETERNAL.NS"])
    assert p["deliv_pct"].loc[pd.Timestamp("2024-01-02"), "ETERNAL.NS"] == 0.4
