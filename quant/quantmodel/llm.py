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
    amb = amb[~amb["id"].astype(str).isin(done)].head(limit)
    if amb.empty:
        return pd.DataFrame()
    cfg = config()
    rows = []
    for i in range(0, len(amb), 15):
        part = amb.iloc[i:i + 15]
        items = [{"id": str(r.id), "company": str(r.ticker).replace(".NS", ""),
                  "text": str(r.text if isinstance(getattr(r, "text", None), str) else r.summary)[:900]}
                 for r in part.itertuples()]
        ans = _json(chat(CLASSIFY_SYSTEM, json.dumps({"filings": items}, ensure_ascii=False), json_out=True,
                         max_tokens=1500))
        got = {str(x.get("id")): x for x in (ans or {}).get("items", []) if isinstance(x, dict)}
        for r in part.itertuples():
            x = got.get(str(r.id))
            if x and x.get("class") in LABELS:
                rows.append({"id": str(r.id), "ticker": r.ticker, "session": str(day.date()),
                             "rule_class": r.event_class, "llm_class": x["class"],
                             "reason": str(x.get("reason", ""))[:200], "model": cfg["model"],
                             "at": pd.Timestamp.now("Asia/Kolkata").strftime("%Y-%m-%d %H:%M")})
    df = pd.DataFrame(rows)
    if len(df):
        OUT.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, mode="a", header=not path.exists(), index=False)
    _log(f"{len(amb)} ambiguous filings sent, {len(df)} labelled")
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
    "You write a short brief (at most 150 words, plain English, no headings, no advice language) of a portfolio "
    "rebalance sheet for its owner. Use only facts and numbers present in the JSON; never invent or round "
    "differently; if something is missing, leave it out. Cover: the status and why, what changes (largest buys "
    "and sells), anything flagged (filings, tax, guardrails that failed), and when the next rebalance is. Use the "
    "rupee sign and Indian digit grouping as given.")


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


def brief(plan: dict) -> str | None:
    keep = {k: plan.get(k) for k in ("date", "status", "reasons", "rebalance_due", "crash_trim", "next_rebalance",
                                     "nav", "cash", "regime", "flags", "tax_ideas")}
    orders = [o for o in plan.get("orders", []) if o.get("qty")]
    keep["orders"] = sorted(orders, key=lambda o: -abs(o.get("qty", 0) * o.get("price", 0)))[:12]
    keep["guardrails_failed"] = [g for g in plan.get("guardrails", []) if not g.get("pass")]
    text = chat(BRIEF_SYSTEM, json.dumps(keep, default=str, ensure_ascii=False), max_tokens=400)
    if not text:
        return None
    bad = unsupported_numbers(text, json.dumps(keep, default=str))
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
