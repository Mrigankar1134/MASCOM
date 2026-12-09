"""Optional language-model helpers. Every use is fail-open: with no key, a timeout or a bad
answer, the rule-based result stands and the job carries on. Never used by v3, the optimiser's
numbers or the intraday snapshots.

    python -m quantmodel llm-check                  # one test call: provider, model, latency

Three uses:
* `classify_ambiguous(day)` at 20:05: NSE filings the rules left as OTHER, or as MATERIAL with
  no direction, get a suggested class and a one-line reason. Logged to output/news/llm_labels.csv
  and shown as a flag; the rule-based class (and so the plan's veto) is unchanged.
* `brief(plan)`: a short plain-English summary of the rebalance sheet, using only its own numbers.
* `parse_contract_note(path)`: trades from a contract note (PDF or text) that `sync-trades`
  cannot read as a tradebook CSV.

Configuration (environment, loaded from SSM by quantmodel-run for the jobs that use it):
  QUANTMODEL_LLM_KEY       API key (SSM /quantmodel/llm/API_KEY)
  QUANTMODEL_LLM_PROVIDER  gemini (default, Google AI Studio key) | openrouter   (SSM /quantmodel/llm/PROVIDER)
  QUANTMODEL_LLM_MODEL     model id, else the provider's default (SSM /quantmodel/llm/MODEL)
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

PROVIDERS = {
    "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "google/gemini-3.1-flash-lite"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "gemini-3.5-flash-lite"),
}
TIMEOUT = 30


def _log(m: str) -> None:
    print(f"[llm] {m}", file=sys.stderr, flush=True)


def config() -> dict | None:
    key = os.environ.get("QUANTMODEL_LLM_KEY", "").strip()
    if not key:
        return None
    prov = os.environ.get("QUANTMODEL_LLM_PROVIDER", "gemini").strip().lower() or "gemini"
    if prov not in PROVIDERS:
        _log(f"unknown provider {prov!r}; use one of {sorted(PROVIDERS)}")
        return None
    url, model = PROVIDERS[prov]
    return {"key": key, "provider": prov, "url": url, "model": os.environ.get("QUANTMODEL_LLM_MODEL", "").strip() or model}


def chat(system: str, user: str, json_out: bool = False, max_tokens: int = 800, timeout: int = TIMEOUT) -> str | None:
    """One completion, or None on any failure (fail-open)."""
    cfg = config()
    if cfg is None:
        return None
    import requests
    body = {"model": cfg["model"], "temperature": 0, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if json_out:
        body["response_format"] = {"type": "json_object"}
    try:
        r = requests.post(cfg["url"], json=body, timeout=timeout,
                          headers={"Authorization": f"Bearer {cfg['key']}", "Content-Type": "application/json"})
        if r.status_code != 200:
            _log(f"{cfg['provider']} answered {r.status_code}: {r.text[:200]}")
            return None
        return r.json()["choices"][0]["message"]["content"]
    except Exception as e:                                  # noqa: BLE001
        _log(f"call failed: {type(e).__name__}: {str(e)[:200]}")
        return None


def _json(text: str | None):
    if not text:
        return None
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"[\[{].*[\]}]", t, re.S)
        try:
            return json.loads(m.group(0)) if m else None
        except ValueError:
            return None


# --------------------------------------------------------------------------- #
# 1. Ambiguous filings
# --------------------------------------------------------------------------- #

LABELS = ("HARD_VETO", "CATALYST_NEG", "CATALYST_POS", "EARNINGS", "MATERIAL", "ROUTINE")
CLASSIFY_SYSTEM = (
    "You classify Indian stock-exchange (NSE) corporate filings for a long-only equity investor. "
    "Classes: HARD_VETO (auditor resignation, SEBI order, fraud at the company, payment default, tax raid, "
    "pledge invoked, equity trading suspended); CATALYST_NEG (clearly bad for the share price: lost or cancelled "
    "order, plant shutdown, regulator warning letter, rating downgrade, large penalty); CATALYST_POS (clearly good: "
    "large order win, regulatory approval, rating upgrade); EARNINGS (financial results); MATERIAL (significant but "
    "direction unclear: M&A, fund-raising, capex, management change); ROUTINE (procedural or immaterial for a large "
    "company). Judge only from the text. Answer JSON: {\"items\": [{\"id\": ..., \"class\": ..., \"reason\": "
    "\"<= 20 words\"}]}.")


_SYN = [(r"\b(disposal|divest\w*|disinvest\w*|sale of (unit|division|subsidiar\w*|business))\b", " divest "),
        (r"\b(acquisition|acquir\w*)\b", " acquire "), (r"\b(amalgamation|merger|scheme of arrangement)\b", " merge "),
        (r"\b(allotment|allot\w*)\b", " allot "), (r"\b(financial results?|results?)\b", " results ")]
_STOP = set("the of and or to in on for a an by with has have informed exchange about regarding update company "
            "limited ltd intimation under regulation sebi lodr subject is be this that from as at its xbrl".split())


def _tokens(text: str, company: str = "") -> set[str]:
    t = str(text).lower()
    for pat, rep in _SYN:
        t = re.sub(pat, rep, t)
    drop = set(re.findall(r"[a-z]+", str(company).lower()))
    return {w for w in re.findall(r"[a-z]{3,}", t) if w not in _STOP and w not in drop}


def group_filings(df: pd.DataFrame, sim: float = 0.5, hours: float = 24.0) -> pd.Series:
    """Group id per row: one company's filings within `hours` that are the same disclosure, i.e. (a) the
    same filing from two feeds, (b) NSE's companion '-XBRL' copy, or (c) word overlap (Jaccard, with
    synonyms such as disposal/divestment folded together) of at least `sim`."""
    g = pd.Series(range(len(df)), index=df.index)
    t = pd.to_datetime(df["published_at_ist"])
    text = (df["summary"].fillna("").astype(str) + " " + df.get("text", pd.Series("", index=df.index)).fillna("").astype(str))
    for tk, idx in df.groupby("ticker").groups.items():
        idx = list(t.loc[idx].sort_values().index)
        tok = {i: _tokens(text[i], tk.replace(".NS", "")) for i in idx}
        xb = {i: "xbrl" in text[i].lower() for i in idx}
        def join(a, b):
            old, new = g[b], g[a]
            g[g == old] = new
        for a_pos, a in enumerate(idx):
            for b in idx[a_pos + 1:]:
                if (t[b] - t[a]).total_seconds() > hours * 3600:
                    break
                ta, tb = tok[a], tok[b]
                if len(ta & tb) / max(len(ta | tb), 1) >= sim:
                    join(a, b)
        plain = [i for i in idx if not xb[i]]
        for x in (i for i in idx if xb[i]):           # an XBRL copy joins the nearest plain filing within 2 hours
            near = min(plain, key=lambda i: abs((t[i] - t[x]).total_seconds()), default=None)
            if near is not None and abs((t[near] - t[x]).total_seconds()) <= 2 * 3600:
                join(near, x)
    return g


def classify_ambiguous(day: pd.Timestamp, limit: int = 60) -> pd.DataFrame:
    """Suggested classes for the session's ambiguous filings (forward-only, logged, not used as a gate)."""
    from .news import OUT, ledger
    led = ledger()
    if led.empty or config() is None:
        return pd.DataFrame()
    t = led[pd.to_datetime(led["session"]) == day]
    amb = t[(t["event_class"] == "OTHER") | ((t["event_class"] == "MATERIAL") & (t["sentiment"].fillna(0) == 0))]
    path = OUT / "llm_labels.csv"
    done = set(pd.read_csv(path)["id"].astype(str)) if path.exists() else set()
    amb = amb[~amb["id"].astype(str).isin(done)]
    if amb.empty:
        return pd.DataFrame()
    # one call per disclosure: duplicates (two feeds, XBRL companions, same text) share the label
    amb = amb.assign(_g=group_filings(amb), _xbrl=amb["summary"].astype(str).str.lower().str.contains("xbrl"),
                     _len=amb["text"].astype(str).str.len() if "text" in amb else 0)
    reps = amb.sort_values(["_xbrl", "_len"], ascending=[True, False]).drop_duplicates("_g").head(limit)
    members = amb.groupby("_g")
    cfg = config()
    rows = []
    for i in range(0, len(reps), 15):
        part = reps.iloc[i:i + 15]
        items = [{"id": str(r.id), "company": str(r.ticker).replace(".NS", ""),
                  "text": str(r.text if isinstance(getattr(r, "text", None), str) else r.summary)[:900]}
                 for r in part.itertuples()]
        ans = _json(chat(CLASSIFY_SYSTEM, json.dumps({"filings": items}, ensure_ascii=False), json_out=True,
                         max_tokens=1500))
        got = {str(x.get("id")): x for x in (ans or {}).get("items", []) if isinstance(x, dict)}
        for r in part.itertuples():
            x = got.get(str(r.id))
            if x and x.get("class") in LABELS:
                for m in members.get_group(r._g).itertuples():
                    rows.append({"id": str(m.id), "ticker": r.ticker, "session": str(day.date()),
                                 "rule_class": m.event_class, "llm_class": x["class"],
                                 "reason": str(x.get("reason", ""))[:200], "model": cfg["model"],
                                 "at": pd.Timestamp.now("Asia/Kolkata").strftime("%Y-%m-%d %H:%M"),
                                 "dup_of": "" if m.id == r.id else str(r.id)})
    df = pd.DataFrame(rows)
    if len(df):
        OUT.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, mode="a", header=not path.exists(), index=False)
    _log(f"{len(amb)} ambiguous filings, {len(reps)} distinct disclosures sent, {len(df)} labelled")
    return df


def labels(day: pd.Timestamp | None = None) -> pd.DataFrame:
    from .news import OUT
    path = OUT / "llm_labels.csv"
    if not path.exists():
        return pd.DataFrame(columns=["id", "ticker", "session", "rule_class", "llm_class", "reason"])
    df = pd.read_csv(path, dtype={"id": str}).drop_duplicates("id", keep="last")
    return df if day is None else df[pd.to_datetime(df["session"]) == day]


# --------------------------------------------------------------------------- #
# 2. Plan brief
# --------------------------------------------------------------------------- #

BRIEF_SYSTEM = (
    "You write a brief of a portfolio rebalance sheet for its owner: one paragraph, at most 90 words, plain "
    "English, no headings, no advice or recommendations. The JSON holds labelled facts. Copy numbers exactly as "
    "written (they are already formatted); never compute, add or round. Never write the JSON key names or "
    "underscores: say 'buy orders worth ₹X in total', not 'total_buys_value'. Start with opening_sentence exactly as "
    "written, then cover, in order: the "
    "orders (how many buys and sells and their totals, then the three largest by name, shares and value); flagged "
    "stocks being traded, by name with a two- or three-word topic each; failed guardrails only if there are any; "
    "the next rebalance date only if there is one. Leave out anything empty or zero.")

_NUM = r"\d[\d,]*(?:\.\d+)?"


def unsupported_numbers(text: str, source: str) -> list[str]:
    """Numbers (3+ digits, or any percentage) in `text` that match no number in `source`, allowing for
    rounding, Indian digit grouping and fractions shown as percentages."""
    vals = [float(x.replace(",", "")) for x in re.findall(_NUM, source)]
    bad = []
    for m in re.finditer(_NUM + r"(\s*%)?", text):
        raw, pct = m.group(0).split("%")[0].strip(), "%" in m.group(0)
        x = float(raw.rstrip(".").replace(",", ""))
        if not pct and len(raw.replace(",", "").split(".")[0]) < 3:
            continue
        cands = [v * 100 for v in vals] + vals if pct else vals
        if not any(abs(x - v) <= max(0.51 if not pct else 0.051, 0.005 * abs(v)) for v in cands):
            bad.append(m.group(0))
    return bad


def inr(x: float) -> str:
    """₹ with Indian digit grouping, whole rupees: 1234567 -> ₹12,34,567."""
    n = int(round(abs(float(x))))
    t = str(n)
    if len(t) > 3:
        head, tail = t[:-3], t[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        t = f"{head},{tail}"
    return ("-" if x < 0 else "") + "₹" + t


def _short(flag: str, n: int = 70) -> str:
    """'MATERIAL: Amalgamation/Merger: Tech Mahindra has informed ...' -> 'Amalgamation/Merger: Tech Mahindra has ...'"""
    t = re.sub(r"^[A-Z_]+:\s*", "", str(flag)).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " ..."


def brief_facts(plan: dict) -> dict:
    """The sheet as labelled, pre-formatted facts, so the model has nothing to compute or misread."""
    orders = [o for o in plan.get("orders", []) if o.get("qty")]
    val = lambda o: abs(o["qty"]) * o["price"]  # noqa: E731
    name = lambda t: str(t).replace(".NS", "")  # noqa: E731
    side = {a: sorted([o for o in orders if o["action"] in a], key=val, reverse=True)
            for a in (("BUY", "ADD"), ("SELL", "TRIM"))}
    traded = {o["ticker"] for o in orders}
    reg = plan.get("regime") or {}
    f = {
        "sheet_date": plan.get("date"),
        "opening_sentence": ("These are paper orders, tracked for research and not placed; the default allocation is a "
                             "Momentum 30 fund." if plan.get("mode", "research") != "live" else
                             "This sheet runs in live mode."),
        "sheet_status": plan.get("status"), "status_reasons": plan.get("reasons") or [],
        "rebalance_due_today": bool(plan.get("rebalance_due")), "crash_risk_trim": bool(plan.get("crash_trim")),
        "account_value": inr(plan.get("nav") or 0), "cash_before_orders": inr(plan.get("cash") or 0),
        "next_rebalance": plan.get("next_rebalance") or "not scheduled yet",
        "market": (f"NIFTY {reg['nifty_vs_200d']:+.1%} vs its 200-day average; "
                   f"{reg['breadth_50d']:.0%} of stocks above their 50-day average"
                   if {"nifty_vs_200d", "breadth_50d"} <= set(reg) else None),
        "estimated_trading_costs_total": inr(sum(o.get("est_cost") or 0 for o in orders)),
        "failed_guardrails": [f"{g['metric']}: {g['value']} (limit {g['limit']})"
                              for g in plan.get("guardrails", []) if not g.get("pass")],
        "flags_on_traded_stocks": {name(t): _short(v) for t, v in (plan.get("flags") or {}).items() if t in traded},
        "tax_ideas": (plan.get("tax_ideas") or [])[:3],
    }
    for label, os_ in (("buys", side[("BUY", "ADD")]), ("sells", side[("SELL", "TRIM")])):
        f[f"number_of_{label}"] = len(os_)
        f[f"total_{label}_value"] = inr(sum(val(o) for o in os_))
        f[f"largest_{label}"] = [{"stock": name(o["ticker"]), "action": o["action"], "shares": int(abs(o["qty"])),
                                  "order_value": inr(val(o))} for o in os_[:3]]
    return f


def brief(plan: dict) -> str | None:
    facts = brief_facts(plan)
    src = json.dumps(facts, default=str, ensure_ascii=False)
    text = chat(BRIEF_SYSTEM, src, max_tokens=400)
    if not text:
        return None
    bad = unsupported_numbers(text, src)
    if bad:                                    # a number that is not in the sheet: drop the brief
        _log(f"brief dropped: numbers not in the sheet {bad[:5]}")
        return None
    return text.strip()


# --------------------------------------------------------------------------- #
# 3. Contract notes
# --------------------------------------------------------------------------- #

NOTE_SYSTEM = (
    "Extract every equity delivery trade from this Indian broker contract note. Answer JSON: {\"trades\": "
    "[{\"date\": \"YYYY-MM-DD\", \"symbol\": NSE symbol, \"side\": \"BUY\"|\"SELL\", \"qty\": integer, "
    "\"price\": price per share before charges, \"fees\": total charges for that trade or null, \"trade_id\": "
    "trade or order number or null}]}. Skip derivatives, intraday (MIS) square-offs and totals rows. "
    "Do not guess: if a field is unreadable, leave the trade out.")


def note_text(path: str | Path, password: str | None = None) -> str:
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        rd = PdfReader(str(p))
        if rd.is_encrypted:
            rd.decrypt(password or os.environ.get("QUANTMODEL_NOTE_PASSWORD", ""))
        return "\n".join(pg.extract_text() or "" for pg in rd.pages)
    return p.read_text(errors="ignore")


def parse_contract_note(path: str | Path, password: str | None = None) -> pd.DataFrame:
    """Trades in the tradebook schema (date, symbol, side, qty, price, fees, trade_id); empty on failure."""
    cols = ["date", "symbol", "side", "qty", "price", "fees", "trade_id"]
    text = note_text(path, password)
    ans = _json(chat(NOTE_SYSTEM, text[:60000], json_out=True, max_tokens=4000, timeout=90))
    rows = [t for t in (ans or {}).get("trades", []) if isinstance(t, dict)]
    df = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    df["symbol"] = df["symbol"].astype(str).str.strip().str.upper().str.replace(r"-EQ$|\.NS$", "", regex=True)
    df["side"] = df["side"].astype(str).str.upper().map(lambda s: "BUY" if s.startswith("B") else "SELL")
    for c in ("qty", "price", "fees"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    ok = df["date"].notna() & (df["qty"] > 0) & (df["qty"] == df["qty"].round()) & (df["price"] > 0)
    # every extracted price must appear in the note's text (no invented numbers)
    flat = text.replace(",", "")
    ok &= df["price"].map(lambda x: any(f in flat for f in {f"{x:.2f}", f"{x:.4f}", f"{x:g}"}))
    if (~ok).any():
        _log(f"{int((~ok).sum())} extracted trades failed checks and were dropped")
    df = df[ok].copy()
    df["trade_id"] = df["trade_id"].where(df["trade_id"].notna(), None)
    return df.sort_values(["date", "side"]).reset_index(drop=True)


def cmd_check(args) -> None:
    cfg = config()
    if cfg is None:
        print("No QUANTMODEL_LLM_KEY: language-model helpers are off (everything still runs).")
        return
    t0 = time.time()
    out = chat("Answer with one word.", "Reply OK.", max_tokens=20)
    print(f"{cfg['provider']} / {cfg['model']}: {'answered ' + repr(out) if out else 'FAILED'} in {time.time() - t0:.1f}s")


def add_commands(sub) -> None:
    p = sub.add_parser("llm-check", help="test the optional language-model connection")
    p.set_defaults(func=cmd_check)


# --------------------------------------------------------------------------- #
# 4. Structured facts from order and results filings (forward-logged for the news-features test)
# --------------------------------------------------------------------------- #

EXTRACT_SYSTEM = (
    "From each Indian stock-exchange filing, extract facts stated in the text only. Answer JSON: {\"items\": [{\"id\": "
    "..., \"order_value_cr\": number in rupees crore or null (convert lakh / million / billion to crore only when the "
    "text states the unit; null if no value is stated), \"guidance_direction\": \"RAISED\" | \"MAINTAINED\" | \"CUT\" | "
    "\"NONE\" (explicit management guidance on revenue, margin or growth only), \"is_one_off\": true | false | null "
    "(the result or order is described as exceptional, one-time or non-recurring), \"evidence\": the words in the text "
    "that support the order value or guidance, at most 20 words}]}. Never guess.")


def _mcap_cr(ticker: str, price: float | None) -> float | None:
    """Market cap in crore from the latest filed share count (fundamentals cache) x price."""
    try:
        from .fundamentals_pit import DIR
        df = pd.read_csv(DIR / f"results_{ticker.removesuffix('.NS')}.csv").dropna(subset=["shares"])
        return float(df["shares"].iloc[-1]) * float(price) / 1e7 if len(df) and price else None
    except Exception:                                    # noqa: BLE001
        return None


def extract_facts(day: pd.Timestamp, limit: int = 40) -> pd.DataFrame:
    """Order value (and its share of market cap), guidance direction and one-off flags for the session's
    order, catalyst and results filings. Logged to output/news/llm_facts.csv; never a gate or model input."""
    from .news import OUT, ledger
    led = ledger()
    if led.empty or config() is None:
        return pd.DataFrame()
    t = led[pd.to_datetime(led["session"]) == day]
    t = t[t["event_class"].isin(["CATALYST_POS", "CATALYST_NEG", "EARNINGS", "MATERIAL"])]
    path = OUT / "llm_facts.csv"
    done = set(pd.read_csv(path, dtype={"id": str})["id"]) if path.exists() else set()
    t = t[~t["id"].astype(str).isin(done)]
    if t.empty:
        return pd.DataFrame()
    t = t.assign(_g=group_filings(t)).drop_duplicates("_g").head(limit)
    px = _last_prices(sorted(set(t["ticker"])))
    rows, cfg = [], config()
    for i in range(0, len(t), 10):
        part = t.iloc[i:i + 10]
        items = [{"id": str(r.id), "company": str(r.ticker).replace(".NS", ""), "class": r.event_class,
                  "text": str(r.text if isinstance(getattr(r, "text", None), str) else r.summary)[:1500]}
                 for r in part.itertuples()]
        ans = _json(chat(EXTRACT_SYSTEM, json.dumps({"filings": items}, ensure_ascii=False), json_out=True,
                         max_tokens=2000))
        got = {str(x.get("id")): x for x in (ans or {}).get("items", []) if isinstance(x, dict)}
        for r, it in zip(part.itertuples(), items):
            x = got.get(str(r.id))
            if not x:
                continue
            ov = x.get("order_value_cr")
            ov = float(ov) if isinstance(ov, (int, float)) and ov > 0 else None
            if ov is not None and not _value_in_text(ov, it["text"]):
                ov = None                                # a value the text does not contain is dropped
            g = x.get("guidance_direction") if x.get("guidance_direction") in ("RAISED", "MAINTAINED", "CUT", "NONE") else "NONE"
            mcap = _mcap_cr(r.ticker, px.get(r.ticker))
            rows.append({"id": str(r.id), "ticker": r.ticker, "session": str(day.date()), "class": r.event_class,
                         "order_value_cr": ov, "mcap_cr": round(mcap, 1) if mcap else None,
                         "order_to_mcap": round(ov / mcap, 5) if ov and mcap else None,
                         "guidance_direction": g, "is_one_off": x.get("is_one_off") if isinstance(x.get("is_one_off"), bool) else None,
                         "evidence": str(x.get("evidence", ""))[:200], "model": cfg["model"]})
    df = pd.DataFrame(rows)
    if len(df):
        df.to_csv(path, mode="a", header=not path.exists(), index=False)
    _log(f"facts: {len(t)} filings sent, {len(df)} logged")
    return df


def _value_in_text(v: float, text: str) -> bool:
    """The crore value, or the lakh / million / billion figure it came from, appears in the text."""
    flat = text.replace(",", "")
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", flat)]
    cands = [v, v * 100, v * 10, v / 100]                 # crore, lakh, million, billion
    return any(abs(n - c) <= max(0.01, 0.005 * c) for n in nums for c in cands)


def _last_prices(tickers: list[str]) -> dict:
    try:
        from .forecast_cli import load_daily
        data = load_daily("india_wide")[0]
        last = data.close.ffill().iloc[-1]
        return {t: float(last[t]) for t in tickers if t in last.index and np.isfinite(last[t])}
    except Exception:                                    # noqa: BLE001
        return {}
