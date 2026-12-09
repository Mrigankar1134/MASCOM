import json

import pandas as pd
import pytest

from quantmodel import trades as T

CSV = """symbol,isin,trade_date,exchange,segment,series,trade_type,quantity,price,trade_id
SAIL,INE114A01011,2025-01-10,NSE,EQ,EQ,buy,100,100,1
SAIL,INE114A01011,2025-11-01,NSE,EQ,EQ,buy,50,120,2
SAIL,INE114A01011,2026-02-02,NSE,EQ,EQ,sell,120,150,3
"""


def test_fifo_lots_and_realised_split(tmp_path, monkeypatch):
    f = tmp_path / "tb.csv"
    f.write_text(CSV)
    monkeypatch.setattr(T, "HOLDINGS", tmp_path / "holdings.json")
    T.sync(f, cash=100_000)
    h = json.loads((tmp_path / "holdings.json").read_text())
    lots = h["positions"]["SAIL.NS"]["lots"]
    assert len(lots) == 1 and lots[0]["qty"] == 30 and lots[0]["date"] == "2025-11-01"
    r = h["realized_this_fy"]
    assert r["ltcg"] > 4_700 and r["stcg"] > 500        # 100 shares long-term (+~50 each), 20 short-term (+~30)
    assert h["fy"] == "2025-26"
    cash_after = h["cash"]
    T.sync(f)                                           # syncing the same file again changes nothing
    assert json.loads((tmp_path / "holdings.json").read_text())["cash"] == cash_after


def test_overselling_is_refused(tmp_path, monkeypatch):
    f = tmp_path / "tb.csv"
    f.write_text("symbol,trade_date,trade_type,quantity,price\nSAIL,2026-01-05,sell,10,100\n")
    monkeypatch.setattr(T, "HOLDINGS", tmp_path / "holdings.json")
    with pytest.raises(SystemExit):
        T.sync(f, cash=0)


def test_statutory_charges():
    assert T.charges("BUY", 100_000, 0) == pytest.approx(100 + 15 + 2.97 + 0.1 + 0.18 * 3.07, abs=0.01)
    assert T.charges("SELL", 100_000, 20) == pytest.approx(100 + 2.97 + 0.1 + 0.18 * 23.07 + 20, abs=0.01)


def test_day_first_dates_are_read_day_first(tmp_path):
    f = tmp_path / "tb.csv"
    f.write_text("Date,Scrip Code,Side,Quantity,Price\n01-11-2025,SAIL,Buy,5,100\n10/01/2025,SAIL,Buy,5,90\n")
    df = T.read_tradebook(f)
    assert list(df["date"].dt.strftime("%Y-%m-%d")) == ["2025-01-10", "2025-11-01"]
