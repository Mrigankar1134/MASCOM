import pandas as pd
import pytest

from quantmodel import llm
from quantmodel import pitpanel as P


def test_split_reissue_is_chained():
    d = pd.bdate_range("2020-01-01", periods=6)
    x = pd.DataFrame({
        "isin": ["INEOLD"] * 3 + ["INENEW"] * 3 + ["INEOTH"] * 2,
        "symbol": ["ABC"] * 6 + ["XYZ"] * 2,
        "date": list(d[:3]) + list(d[3:]) + [d[0], d[5]],
    })
    root = P.link_isins(x)
    assert root["INENEW"] == "INEOLD"
    assert root["INEOTH"] == "INEOTH"


def test_unadjusted_bonus_is_corrected_and_crash_is_kept():
    idx = pd.bdate_range("2021-01-01", periods=3)
    prev = pd.DataFrame({"A": [100.0, 100.0, 34.0], "B": [100.0, 100.0, 80.0]}, index=idx)
    open_ = pd.DataFrame({"A": [100.0, 33.4, 34.0], "B": [100.0, 82.0, 80.0]}, index=idx)
    close = pd.DataFrame({"A": [100.0, 34.0, 35.0], "B": [100.0, 80.0, 80.0]}, index=idx)
    r, n = P._ca_adjusted_returns(close, prev, open_)
    assert n == 1
    assert r.loc[idx[1], "A"] == pytest.approx(34.0 / (100 / 3) - 1)      # 1:2 bonus taken out
    assert r.loc[idx[1], "B"] == pytest.approx(-0.20)                      # a real 20% fall stays


def test_sector_mapping_falls_back_to_unclassified():
    hand = {"TCS.NS": "Tech"}
    assert P.sector_for("TCS", "Banks", hand) == "Tech"
    assert P.sector_for("XBANK", "Banks", hand) == "Financials"
    assert P.sector_for("QQ", "-", hand) == "Unclassified"
    assert P.sector_for("QQ", None, hand) == "Unclassified"


def test_llm_is_fail_open_without_key(monkeypatch):
    monkeypatch.delenv("QUANTMODEL_LLM_KEY", raising=False)
    assert llm.config() is None
    assert llm.chat("s", "u") is None
    assert llm.brief({"status": "ACTIVE", "orders": []}) is None
    assert llm.classify_ambiguous(pd.Timestamp("2026-12-09")).empty


def test_brief_number_check():
    src = '{"nav": 1234567.8, "turnover": 0.1834, "date": "2026-12-09", "qty": 12}'
    assert llm.unsupported_numbers("NAV ₹12,34,568; turnover 18.3%; 12 shares on 2026-12-09", src) == []
    assert llm.unsupported_numbers("NAV ₹13,00,000", src)
    assert llm.unsupported_numbers("turnover 25%", src)


def test_contract_note_checks(monkeypatch, tmp_path):
    note = tmp_path / "note.txt"
    note.write_text("Trade date 05/11/2026  RELIANCE-EQ  Buy 10 @ 1,327.10  Brokerage 0")
    monkeypatch.setenv("QUANTMODEL_LLM_KEY", "dummy")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: '{"trades": ['
                        '{"date": "2026-11-05", "symbol": "RELIANCE-EQ", "side": "Buy", "qty": 10, "price": 1327.1},'
                        '{"date": "2026-11-05", "symbol": "TCS", "side": "SELL", "qty": 5, "price": 3999.0}]}')
    t = llm.parse_contract_note(note)
    assert list(t["symbol"]) == ["RELIANCE"]          # the invented TCS price is not in the note: dropped
    assert t.loc[0, "side"] == "BUY" and t.loc[0, "qty"] == 10


def test_sync_rejects_unknown_file_without_key(monkeypatch, tmp_path):
    from quantmodel import trades
    monkeypatch.delenv("QUANTMODEL_LLM_KEY", raising=False)
    f = tmp_path / "note.pdf"
    f.write_bytes(b"%PDF-1.4")
    with pytest.raises(SystemExit):
        trades._read_any(f)


def test_llm_veto_blocks_adding_and_neg_is_flag(monkeypatch):
    from quantmodel import news
    monkeypatch.setattr(news, "ledger", lambda: pd.DataFrame(columns=["id", "ticker", "session", "event_class"]))
    lab = pd.DataFrame({"id": ["1", "2", "3"], "ticker": ["AAA.NS", "BBB.NS", "CCC.NS"],
                        "session": ["2026-12-08", "2026-12-08", "2026-10-01"],
                        "rule_class": ["OTHER"] * 3, "llm_class": ["HARD_VETO", "CATALYST_NEG", "HARD_VETO"],
                        "reason": ["auditor resigned", "order cancelled", "old"]})
    monkeypatch.setattr(llm, "labels", lambda day=None: lab)
    caps, mult, flags = news.guardrails({"AAA.NS", "BBB.NS", "CCC.NS"}, {"AAA.NS": 0.02}, pd.Timestamp("2026-12-09"))
    assert caps == {"AAA.NS": 0.02}                  # no adding; held weight kept (no forced sale)
    assert "HARD_VETO by the language model" in flags["AAA.NS"]
    assert "flag only" in flags["BBB.NS"] and "BBB.NS" not in caps
    assert "CCC.NS" not in caps                      # outside the 10-session window


def test_llm_gate_fails_open(monkeypatch):
    from quantmodel import news
    monkeypatch.setattr(news, "ledger", lambda: pd.DataFrame(columns=["id", "ticker", "session", "event_class"]))
    monkeypatch.setattr(llm, "labels", lambda day=None: (_ for _ in ()).throw(OSError("disk")))
    assert news.guardrails({"AAA.NS"}, {}, pd.Timestamp("2026-12-09")) == ({}, {}, {})
