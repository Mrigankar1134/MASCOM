import pandas as pd

from quantmodel import news as N


def test_classify_rules():
    assert N.classify("Resignation of Statutory Auditor")[0] == "HARD_VETO"
    assert N.classify("SEBI order in the matter of the company")[0] == "HARD_VETO"
    assert N.classify("Closure of Trading Window")[0] == "ROUTINE"
    assert N.classify("Copy of Newspaper Publication")[0] == "ROUTINE"
    assert N.classify("Financial Results for the quarter ended September 30, 2026")[0] == "EARNINGS"
    cls, sent, _ = N.classify("Company bags order worth Rs 500 crore")
    assert cls == "CATALYST_POS" and sent > 0
    cls, sent, sev = N.classify("Receipt of warning letter from USFDA")
    assert cls == "CATALYST_NEG" and sent < 0 and sev == "HIGH"
    assert N.classify("Cancellation of order by the customer")[0] == "CATALYST_NEG"
    assert N.classify("Scheme of amalgamation")[0] == "MATERIAL"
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


def test_api_rows_use_symbol_and_seq_id():
    items = [{"symbol": "SAIL", "desc": "Credit Rating", "attchmntText": "Rating downgraded by CRISIL",
              "exchdisstime": "09-Dec-2026 12:00:00", "seq_id": "123", "attchmntFile": "f"},
             {"symbol": "XYZ", "desc": "Order win", "attchmntText": "", "exchdisstime": "09-Dec-2026 12:00:00", "seq_id": "9"}]
    df = N.rows_from_api(items, {"SAIL.NS"}, pd.Timestamp("2026-12-09 13:00"))
    assert len(df) == 1 and df["id"].iloc[0] == "nse123" and df["event_class"].iloc[0] == "CATALYST_NEG"


def test_deal_client_types():
    from quantmodel.deals import client_type
    assert client_type("SBI MUTUAL FUND", "Steel Authority of India Limited") == "institution"
    assert client_type("GRAVITON RESEARCH CAPITAL LLP", "Adani Power Limited") == "prop"
    assert client_type("ADANI PROPERTIES PRIVATE LIMITED", "Adani Power Limited") == "promoter"
    assert client_type("RAMESH KUMAR", "Adani Power Limited") == "other"


def test_action_day_after_plan_run():
    from quantmodel.eventstudy import action_day
    s = pd.bdate_range("2026-12-01", periods=10)
    assert action_day(pd.Timestamp("2026-12-02 11:00"), s) == pd.Timestamp("2026-12-03")   # seen at 20:15 that day
    assert action_day(pd.Timestamp("2026-12-02 21:00"), s) == pd.Timestamp("2026-12-04")   # after the run
    assert action_day(pd.Timestamp("2026-12-05 10:00"), s) == pd.Timestamp("2026-12-08")   # Saturday -> Monday run


def test_deal_size_in_raw_units_across_a_later_split():
    import numpy as np

    from quantmodel.deals import overhang
    idx = pd.bdate_range("2025-01-01", periods=40)
    close = pd.DataFrame({"X.NS": 100.0}, index=idx)            # Yahoo-adjusted: 500 raw before a 1:5 split
    k = pd.DataFrame({"X.NS": np.where(idx < idx[30], 5.0, 1.0)}, index=idx)
    raw_shares = pd.DataFrame({"X.NS": np.where(idx < idx[30], 1e7, 5e7)}, index=idx)
    # an institution sells 1% of the company (100,000 raw shares at 490, 2% below the raw close of 500)
    d = pd.DataFrame({"date": [idx[10]], "symbol": ["X"], "client": ["SBI MUTUAL FUND"], "side": ["SELL"],
                      "qty": [1e5], "price": [490.0], "type": ["institution"]})
    ev = overhang(d, close, raw_shares, k=k)
    assert len(ev) == 1
    assert abs(ev["size_pct"].iloc[0] + 0.0098) < 1e-6           # -1% of market cap (490 vs 500), not -0.2%
    assert abs(ev["discount"].iloc[0] + 0.02) < 1e-9


def test_bhavcopy_parse_keeps_company_equities_only():
    import io
    import zipfile

    from quantmodel.pituniverse import parse
    csv = ("SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN\n"
           "SAIL,EQ,100,101,99,100.5,100.5,99,1000,100500,02-JAN-2020,10,INE114A01011\n"
           "NIFTYBEES,EQ,150,151,149,150,150,149,5000,750000,02-JAN-2020,50,INF204KB14I2\n"
           "ABC,BE,10,10,10,10,10,10,5,50,02-JAN-2020,1,INE000A01010\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("cm02JAN2020bhav.csv", csv)
    df = parse(buf.getvalue())
    assert list(df["symbol"]) == ["SAIL"] and df["isin"].iloc[0] == "INE114A01011"
