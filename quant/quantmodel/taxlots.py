"""Indian capital-gains mechanics for listed shares, for the rebalance sheet.

* Lots are sold first-in, first-out (FIFO), and each lot has its own holding period: a top-up two
  months after the first purchase does not inherit the older lot's date.
* Held more than 12 months: long-term (LTCG); otherwise short-term (STCG).
* Rates on gains from 23 July 2024: STCG 20%, LTCG 12.5% above an exemption of Rs 1.25 lakh of net
  LTCG per financial year (April-March); 4% health and education cess on top. Surcharge, which
  depends on total income, is not modelled.
* Set-off within a year: short-term losses offset short-term gains, then long-term gains;
  long-term losses offset long-term gains only. (Unabsorbed losses carry forward up to 8 years;
  enter them in holdings.json as negative realised amounts.)

holdings.json, per position, either the simple form or lots:

    "SONACOMS.NS": {"qty": 40, "avg_price": 961.2, "bought": "2026-12-09"}
    "SONACOMS.NS": {"lots": [{"date": "2026-06-02", "qty": 25, "cost": 900.0},
                             {"date": "2026-08-14", "qty": 15, "cost": 1063.0}]}

and optionally the year's realised results so far (net, negative for losses):

    "realized_this_fy": {"stcg": 18500.0, "ltcg": 40000.0}
"""

from __future__ import annotations

import pandas as pd

ST_RATE, LT_RATE, CESS, LT_EXEMPT = 0.20, 0.125, 0.04, 125_000.0
LONG_DAYS = 365


def lots(p: dict) -> list[dict]:
    if "lots" in p:
        return sorted(({"date": pd.Timestamp(x["date"]), "qty": float(x["qty"]), "cost": float(x["cost"])}
                       for x in p["lots"] if float(x.get("qty", 0)) > 0), key=lambda x: x["date"])
    if float(p.get("qty", 0)) > 0:
        return [{"date": pd.Timestamp(p.get("bought", "1970-01-01")), "qty": float(p["qty"]),
                 "cost": float(p.get("avg_price", 0.0))}]
    return []


def qty(p: dict) -> float:
    return sum(x["qty"] for x in lots(p))


def fifo_sale(p: dict, n: float, price: float, day: pd.Timestamp) -> list[dict]:
    """The lots consumed by selling n shares, oldest first."""
    out, left = [], n
    for x in lots(p):
        if left <= 0:
            break
        q = min(x["qty"], left)
        days = (day - x["date"]).days
        out.append({"qty": q, "days": days, "long": days > LONG_DAYS - 1, "gain": q * (price - x["cost"])})
        left -= q
    return out


def fy_tax(stcg: float, ltcg: float) -> float:
    """Tax for a year's net short- and long-term results (rupees, cess included)."""
    st, lt = stcg, ltcg
    if st < 0:                       # short-term losses can offset long-term gains
        lt += st
        st = 0.0
    lt_taxable = max(lt - LT_EXEMPT, 0.0)
    return (max(st, 0.0) * ST_RATE + lt_taxable * LT_RATE) * (1 + CESS)


def sale_tax(p: dict, n: float, price: float, day: pd.Timestamp, realized: dict) -> tuple[float, float, float]:
    """(extra tax this sale causes given the year so far, its short-term result, its long-term result)."""
    st0, lt0 = float(realized.get("stcg", 0.0)), float(realized.get("ltcg", 0.0))
    parts = fifo_sale(p, n, price, day)
    st = sum(x["gain"] for x in parts if not x["long"])
    lt = sum(x["gain"] for x in parts if x["long"])
    return fy_tax(st0 + st, lt0 + lt) - fy_tax(st0, lt0), st, lt


def first_lot_state(p: dict, price: float, day: pd.Timestamp) -> tuple[float, int]:
    """(gain as a share of price, days held) of the lot a sale would consume first."""
    ls = lots(p)
    if not ls or price <= 0:
        return 0.0, 0
    x = ls[0]
    return (price - x["cost"]) / price, (day - x["date"]).days


def cliff_lots(p: dict, price: float, day: pd.Timestamp, start: int = 300) -> list[tuple[int, float]]:
    """Profitable lots within reach of the long-term rate: (days left, gain)."""
    out = []
    for x in lots(p):
        days = (day - x["date"]).days
        if start <= days < LONG_DAYS and price > x["cost"]:
            out.append((LONG_DAYS - days, x["qty"] * (price - x["cost"])))
    return out


def harvest_ideas(positions: dict, px: pd.Series, day: pd.Timestamp, realized: dict, cost_rate: float,
                  dp: float) -> list[str]:
    """Tax-loss harvesting (sell and buy back a short-term loser to offset gains realised this year)
    and, from January, using the unused long-term exemption (sell and buy back long-term winners up to
    Rs 1.25 lakh of gain). India has no wash-sale rule; check with your tax adviser."""
    st0, lt0 = float(realized.get("stcg", 0.0)), float(realized.get("ltcg", 0.0))
    ideas = []
    for t, p in positions.items():
        price = float(px.get(t, float("nan")))
        if not price > 0:
            continue
        q = qty(p)
        parts = fifo_sale(p, q, price, day)
        st_loss = -sum(x["gain"] for x in parts if not x["long"] and x["gain"] < 0)
        if st_loss > 0 and (st0 > 0 or lt0 > LT_EXEMPT):
            n_loss = sum(x["qty"] for x in parts if not x["long"] and x["gain"] < 0)
            saving = fy_tax(st0, lt0) - fy_tax(st0 - st_loss, lt0)
            cost = 2 * cost_rate * n_loss * price + dp
            if saving > 2 * cost:
                ideas.append(f"{t.replace('.NS', '')}: sell and buy back {n_loss:.0f} short-term shares at a loss of "
                             f"₹{st_loss:,.0f}; saves about ₹{saving:,.0f} of tax this year for ₹{cost:,.0f} of costs")
    unused = LT_EXEMPT - max(lt0, 0.0)
    if day.month in (1, 2, 3) and unused > 10_000:
        for t, p in positions.items():
            price = float(px.get(t, float("nan")))
            if not price > 0 or unused <= 0:
                continue
            parts = fifo_sale(p, qty(p), price, day)
            lt_gain = sum(x["gain"] for x in parts if x["long"] and x["gain"] > 0)
            if lt_gain > 0:
                use = min(lt_gain, unused)
                frac = use / lt_gain
                n = sum(x["qty"] for x in parts if x["long"] and x["gain"] > 0) * frac
                cost = 2 * cost_rate * n * price + dp
                saving = use * LT_RATE * (1 + CESS)
                if saving > 2 * cost:
                    ideas.append(f"{t.replace('.NS', '')}: before 31 March, sell and buy back {n:.0f} long-term shares "
                                 f"(₹{use:,.0f} of gain, inside the ₹1.25 lakh exemption); raises the cost basis and "
                                 f"saves about ₹{saving:,.0f} of future tax for ₹{cost:,.0f}")
                    unused -= use
    return ideas
