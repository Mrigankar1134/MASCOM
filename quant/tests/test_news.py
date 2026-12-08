import pandas as pd

from quantmodel import news as N


def test_classify_rules():
    assert N.classify("Resignation of Statutory Auditor")[0] == "HARD_VETO"
    assert N.classify("SEBI order in the matter of the company")[0] == "HARD_VETO"
    assert N.classify("Closure of Trading Window")[0] == "ROUTINE"
    assert N.classify("Copy of Newspaper Publication")[0] == "ROUTINE"
    assert N.classify("Financial Results for the quarter ended September 30, 2026")[0] == "EARNINGS"
    cls, sent, _ = N.classify("Company bags order worth Rs 500 crore")
    assert cls == "MATERIAL" and sent > 0
    cls, sent, sev = N.classify("Receipt of warning letter from USFDA")
    assert cls == "MATERIAL" and sent < 0 and sev == "HIGH"
    assert N.classify("General update")[0] == "OTHER"


def test_session_mapping_after_close():
    assert N.session_for(pd.Timestamp("2026-12-09 10:00")) == pd.Timestamp("2026-12-09")
    assert N.session_for(pd.Timestamp("2026-12-09 17:45")) == pd.Timestamp("2026-12-10")
    assert N.session_for(pd.Timestamp("2026-12-11 18:00")) == pd.Timestamp("2026-12-14")   # Friday evening -> Monday


def test_feed_rows_map_to_tickers():
    eq = pd.DataFrame({"symbol": ["SAIL", "TCS"], "name": ["Steel Authority of India Limited", "Tata Consultancy Services Limited"]})
    tmap = N.ticker_map(["SAIL.NS", "TCS.NS"], eq)
    items = [{"title": "Steel Authority of India Limited", "link": "x", "description": "Closure of Trading Window",
              "pubDate": "09-Dec-2026 11:00:00"},
             {"title": "Tata Consultancy Services Limited", "link": "y", "description": "Resignation of auditor",
              "pubDate": "09-Dec-2026 16:00:00"},
             {"title": "Some Other Company Limited", "link": "z", "description": "Order win", "pubDate": "09-Dec-2026 11:00:00"}]
    df = N.rows_from_feed(items, "Online_announcements", tmap, pd.Timestamp("2026-12-09 16:05"))
    assert list(df["ticker"]) == ["SAIL.NS", "TCS.NS"]
    assert df.set_index("ticker").loc["TCS.NS", "event_class"] == "HARD_VETO"
    assert df.set_index("ticker").loc["TCS.NS", "session"] == pd.Timestamp("2026-12-10")
