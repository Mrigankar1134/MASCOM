import pandas as pd
import pytest

from quantmodel import taxlots as TL

P = {"lots": [{"date": "2025-01-10", "qty": 10, "cost": 100.0}, {"date": "2025-11-01", "qty": 10, "cost": 150.0}]}


def test_fifo_uses_each_lot_holding_period():
    parts = TL.fifo_sale(P, 15, 200.0, pd.Timestamp("2026-02-01"))
    assert parts[0]["long"] and parts[0]["qty"] == 10 and parts[0]["gain"] == 1000
    assert not parts[1]["long"] and parts[1]["qty"] == 5 and parts[1]["gain"] == 250


def test_exemption_cess_and_setoff():
    assert TL.fy_tax(0, 100_000) == 0                       # inside the Rs 1.25 lakh exemption
    assert TL.fy_tax(0, 225_000) == pytest.approx(100_000 * 0.125 * 1.04)
    assert TL.fy_tax(50_000, 0) == pytest.approx(50_000 * 0.20 * 1.04)
    assert TL.fy_tax(-50_000, 200_000) == pytest.approx(25_000 * 0.125 * 1.04)   # STCL offsets LTCG


def test_sale_tax_is_marginal_to_the_year():
    tax, st, lt = TL.sale_tax(P, 10, 200.0, pd.Timestamp("2026-02-01"), {"ltcg": 0.0})
    assert lt == 1000 and st == 0 and tax == 0              # long-term gain inside the exemption
    tax, st, lt = TL.sale_tax(P, 20, 200.0, pd.Timestamp("2026-02-01"), {"stcg": 0.0})
    assert st == 500 and tax == pytest.approx(500 * 0.20 * 1.04)


def test_tax_cliff_per_lot_and_simple_form():
    simple = {"qty": 5, "avg_price": 100.0, "bought": "2025-03-01"}
    assert TL.qty(simple) == 5
    assert TL.cliff_lots(simple, 120.0, pd.Timestamp("2026-02-01")) == [(28, 100.0)]
    assert TL.cliff_lots(P, 200.0, pd.Timestamp("2026-02-01")) == []   # first lot already long-term, second too young


def test_harvest_idea_when_gains_realised():
    pos = {"X.NS": {"lots": [{"date": "2026-01-05", "qty": 1000, "cost": 100.0}]}}
    ideas = TL.harvest_ideas(pos, pd.Series({"X.NS": 80.0}), pd.Timestamp("2026-02-20"), {"stcg": 50_000.0}, 0.002, 15.93)
    assert ideas and "sell and buy back 1000" in ideas[0]
