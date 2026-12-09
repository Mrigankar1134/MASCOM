"""Keep holdings.json in step with what you actually traded (docs/ROBUSTNESS.md, "Execution").

    python -m quantmodel sync-trades tradebook.csv [--cash 500000] [--brokerage 0]
    quantmodel-run sync-trades        # server: processes new files uploaded to s3://<bucket>/trades/

Reads a broker tradebook CSV (Zerodha Console and Upstox exports, or any CSV with date, symbol,
buy/sell, quantity and price columns) and updates `output/upgrades/holdings.json`:

* each buy becomes a FIFO lot (date, quantity, cost per share including buy-side charges);
* each sell consumes the oldest lots first; the gain after sell-side charges is split into short-term
  (lots held 12 months or less) and long-term, and added to `realized_this_fy` (reset each April);
* cash moves by the trade value and charges when a cash balance is kept;
* trades already applied (by trade id, or by date+symbol+side+quantity+price) are skipped, so the
  same file can be synced twice safely.

Charges, when the file has none: STT 0.1% each side, stamp duty 0.015% on buys, exchange 0.00297%,
SEBI 0.0001%, GST 18% on brokerage + exchange + SEBI, and the depository charge once per stock per
sell day. Brokerage defaults to zero (discount delivery); pass --brokerage per order otherwise.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from .construct import DP_CHARGE
from .upgrades import OUT as UP_OUT

HOLDINGS = UP_OUT / "holdings.json"
COLS = {
    "date": ["trade_date", "date", "trade date", "order_execution_time", "trade time"],
    "symbol": ["symbol", "tradingsymbol", "scrip code", "scrip", "instrument", "ticker"],
    "side": ["trade_type", "side", "buy/sell", "buy / sell", "transaction type", "type"],
    "qty": ["quantity", "qty", "filled qty", "traded qty"],
    "price": ["price", "trade price", "avg price", "average price", "rate"],
    "trade_id": ["trade_id", "trade id", "trade num", "trade no", "tradeid"],
    "fees": ["charges", "total charges", "fees"],
}


def _log(m: str) -> None:
    print(f"[trades] {m}", file=sys.stderr, flush=True)


def read_tradebook(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str)
    low = {c.strip().lower(): c for c in df.columns}
    pick = {}
    for key, names in COLS.items():
        for n in names:
            if n in low:
                pick[key] = low[n]
                break
    missing = [k for k in ("date", "symbol", "side", "qty", "price") if k not in pick]
    if missing:
        raise SystemExit(f"{path}: cannot find columns for {missing}; columns are {list(df.columns)}")
    out = pd.DataFrame({k: df[v] for k, v in pick.items()})
    raw = out["date"].astype(str).str.strip()
    iso = raw.str.match(r"^\d{4}-\d{2}-\d{2}")             # 2025-11-01 is year-month-day, never day-first
    out["date"] = pd.concat([pd.to_datetime(raw[iso].str[:10], format="%Y-%m-%d", errors="coerce"),
                             pd.to_datetime(raw[~iso], format="mixed", dayfirst=True, errors="coerce")]).sort_index().dt.normalize()
    out["symbol"] = out["symbol"].str.strip().str.upper().str.replace(r"-EQ$|\.NS$", "", regex=True)
    out["side"] = out["side"].str.strip().str.upper().map(lambda s: "BUY" if s.startswith("B") else "SELL")
    for c in ("qty", "price", "fees"):
        if c in out:
            out[c] = pd.to_numeric(out[c].astype(str).str.replace(",", ""), errors="coerce")
    out = out.dropna(subset=["date", "qty", "price"])
    return out.sort_values(["date", "side"]).reset_index(drop=True)      # BUY before SELL on the same day


def charges(side: str, value: float, brokerage: float) -> float:
    stt = 0.001 * value
    stamp = 0.00015 * value if side == "BUY" else 0.0
    exch, sebi = 0.0000297 * value, 0.000001 * value
    gst = 0.18 * (brokerage + exch + sebi)
    return stt + stamp + exch + sebi + gst + brokerage


def _fy(d: pd.Timestamp) -> str:
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


MODEL_COST_BPS = 20.0          # the backtests' assumption: 0.20% a side, charges and slippage together


def plan_reference(ticker: str, day: pd.Timestamp, plans_dir: Path | None = None) -> tuple[float | None, str | None]:
    """(reference price, plan date): the order price of `ticker` on the latest archived sheet dated before
    the trade (a 20:15 sheet is traded from the next session), at most 10 days old."""
    d = plans_dir or (UP_OUT / "plans")
    if not d.exists():
        return None, None
    for p in sorted(d.glob("plan_*.json"), reverse=True):
        pd_ = pd.Timestamp(p.stem[5:])
        if pd_ >= day or (day - pd_).days > 10:
            continue
        for o in json.loads(p.read_text()).get("orders", []):
            if o.get("ticker") == ticker and o.get("price"):
                return float(o["price"]), str(pd_.date())
        return None, str(pd_.date())
    return None, None


def apply(h: dict, trades: pd.DataFrame, brokerage: float = 0.0) -> tuple[dict, list[str]]:
    from .taxlots import LONG_DAYS
    h.setdefault("positions", {})
    h.setdefault("processed_trades", [])
    h.setdefault("executions", [])
    seen = set(h["processed_trades"])
    log = []
    sold_today: set[tuple[str, str]] = set()
    for r in trades.itertuples():
        key = str(r.trade_id) if getattr(r, "trade_id", None) and str(r.trade_id) != "nan" else \
            f"{r.date.date()}|{r.symbol}|{r.side}|{r.qty:g}|{r.price:g}"
        if key in seen:
            continue
        fy = _fy(r.date)
        if h.get("fy") != fy:                        # a new financial year starts the tally again
            h["fy"], h["realized_this_fy"] = fy, {"stcg": 0.0, "ltcg": 0.0}
        t = f"{r.symbol}.NS"
        value = r.qty * r.price
        fee = float(r.fees) if "fees" in trades and pd.notna(getattr(r, "fees", None)) else charges(r.side, value, brokerage)
        ref, plan_day = plan_reference(t, r.date)
        sign = 1 if r.side == "BUY" else -1
        h["executions"].append({"date": str(r.date.date()), "ticker": t, "side": r.side, "qty": float(r.qty),
                                "fill": float(r.price), "reference": ref, "plan_date": plan_day,
                                "slippage_bps": round(sign * (r.price / ref - 1) * 1e4, 1) if ref else None,
                                "charges_bps": round(fee / value * 1e4, 1) if value else None})
        h["executions"] = h["executions"][-500:]
        pos = h["positions"].setdefault(t, {"lots": []})
        if "lots" not in pos:                        # simple form -> one lot
            pos = {"lots": [{"date": pos.get("bought", str(r.date.date())), "qty": pos.get("qty", 0),
                             "cost": pos.get("avg_price", 0.0)}]}
            h["positions"][t] = pos
        if r.side == "BUY":
            pos["lots"].append({"date": str(r.date.date()), "qty": float(r.qty), "cost": (value + fee) / r.qty})
            if "cash" in h:
                h["cash"] = round(h["cash"] - value - fee, 2)
            log.append(f"BUY {r.qty:g} {r.symbol} @ {r.price:g} (charges ₹{fee:,.2f})")
        else:
            if (t, str(r.date.date())) not in sold_today:
                fee += DP_CHARGE
                sold_today.add((t, str(r.date.date())))
            left, st, lt = float(r.qty), 0.0, 0.0
            net_per_share = (value - fee) / r.qty
            lots = sorted(pos["lots"], key=lambda x: x["date"])
            for lot in lots:
                if left <= 0:
                    break
                q = min(lot["qty"], left)
                gain = q * (net_per_share - lot["cost"])
                held = (r.date - pd.Timestamp(lot["date"])).days
                if held > LONG_DAYS - 1:
                    lt += gain
                else:
                    st += gain
                lot["qty"] -= q
                left -= q
            if left > 1e-9:
                raise SystemExit(f"Sell of {r.qty:g} {r.symbol} on {r.date.date()} exceeds the shares held; "
                                 "sync earlier tradebooks first, or add the opening lots to holdings.json.")
            pos["lots"] = [x for x in lots if x["qty"] > 1e-9]
            h["realized_this_fy"]["stcg"] = round(h["realized_this_fy"].get("stcg", 0.0) + st, 2)
            h["realized_this_fy"]["ltcg"] = round(h["realized_this_fy"].get("ltcg", 0.0) + lt, 2)
            if "cash" in h:
                h["cash"] = round(h["cash"] + value - fee, 2)
            log.append(f"SELL {r.qty:g} {r.symbol} @ {r.price:g}: short-term ₹{st:,.0f}, long-term ₹{lt:,.0f}")
        if not pos["lots"]:
            h["positions"].pop(t, None)
        seen.add(key)
        h["processed_trades"].append(key)
    return h, log


def _read_any(path: str | Path) -> pd.DataFrame:
    """A tradebook CSV, else (PDF, text, or a CSV whose columns are not recognised) a contract note read by
    the optional language model and checked against the note's own text."""
    p = Path(path)
    if p.suffix.lower() == ".csv":
        try:
            return read_tradebook(p)
        except SystemExit as e:
            err = str(e)
    else:
        err = f"{p.name} is not a CSV tradebook"
    from .llm import config, parse_contract_note
    if config() is None:
        raise SystemExit(err + " (no language-model key for contract notes)")
    t = parse_contract_note(p)
    if t.empty:
        raise SystemExit(err + "; the contract-note reader found no trades that passed its checks")
    _log(f"{p.name}: {len(t)} trades read from the contract note by the language model")
    return t


def sync(path: str | Path, cash: float | None = None, brokerage: float = 0.0) -> list[str]:
    h = json.loads(HOLDINGS.read_text()) if HOLDINGS.exists() else {}
    if cash is not None:
        h["cash"] = float(cash)
    elif "cash" not in h:
        h["cash"] = 0.0
    trades = _read_any(path)
    h, log = apply(h, trades, brokerage)
    HOLDINGS.parent.mkdir(parents=True, exist_ok=True)
    tmp = HOLDINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(h, indent=1))
    tmp.replace(HOLDINGS)
    _log(f"{path}: {len(log)} new trades applied; {len(h['positions'])} positions, cash ₹{h['cash']:,.0f}")
    return log


def cmd_sync(args) -> None:
    for line in sync(args.file, args.cash, args.brokerage):
        print(line)


def add_commands(sub) -> None:
    p = sub.add_parser("sync-trades", help="apply a broker tradebook CSV to holdings.json (FIFO lots, realised gains)")
    p.add_argument("file")
    p.add_argument("--cash", type=float, default=None, help="set the cash balance before applying (first sync)")
    p.add_argument("--brokerage", type=float, default=0.0, help="brokerage per order, if the file has no charges")
    p.set_defaults(func=cmd_sync)
