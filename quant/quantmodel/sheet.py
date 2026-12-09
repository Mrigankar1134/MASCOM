"""The rebalance sheet: one page that says GO / HOLD / PAUSE and lists the exact orders.

    python -m quantmodel plan                       # sheet for today (uses holdings.json if present)
    python -m quantmodel plan --capital 500000      # an empty account of Rs 5 lakh
    python -m quantmodel plan --force               # rebalance even if one is not due

Writes output/upgrades/plan_latest.md and plan_latest.json. Five blocks:

1. Status and market gate: data checks (missing closes, Yahoo vs NSE bhavcopy), surveillance and
   price-band exclusions, regime (crash-risk state), sleeve ACTIVE / HALF-SIZE / PAUSED, next date.
2. Action blotter against holdings.json: whole-share BUY / ADD / TRIM / SELL / HOLD, limit band,
   tax notes (days held, days to the 1-year mark, estimated tax on sales), estimated costs.
3. Position rationale: tier 1-10 and size-neutral z instead of a raw probability, the two biggest
   feature contributions, risk contribution, news and corporate-action flags.
4. Guardrail audit: largest stock and sector, beta, size tilt, turnover, friction and tax.
5. Live scorecard: the account's value over time against NIFTYBEES, the NIFTY 200 Momentum 30 ETF
   and an equal-weight basket of the 100 most traded stocks.

holdings.json (edit after you trade; path: output/upgrades/holdings.json):

    {"cash": 12450.0,
     "realized_this_fy": {"stcg": 0.0, "ltcg": 0.0},
     "positions": {"SONACOMS.NS": {"lots": [{"date": "2026-12-09", "qty": 25, "cost": 961.2},
                                            {"date": "2027-02-10", "qty": 15, "cost": 1003.5}]},
                   "OFSS.NS": {"qty": 2, "avg_price": 9650.0, "bought": "2026-12-09"}}}

Lots are sold first-in, first-out, each with its own holding period (`taxlots.py`).
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from . import construct as C
from . import forecast as F
from .forecast_cli import load_daily
from .plan import LIQ_TOP, breadth, liquidity_rank
from .upgrades import MODELS, OUT as UP_OUT, _panel, _spec

HOLDINGS = UP_OUT / "holdings.json"
STATE = UP_OUT / "sheet_state.json"
REBAL_EVERY = 20                # trading days
MISSING_MAX, DIFF_MAX = 0.02, 0.005
LIMIT_BAND = 0.003
# Trim to half size the day the crash-risk state starts, instead of at the next scheduled rebalance?
# Tested 2013-2026 (tax-aware optimiser): 19.3% a year after tax vs 20.0%, max drawdown -37.9% vs
# -37.1%, turnover 2.0x vs 1.8x: the state flickers, so trimming at once sells dips. Off.
IMMEDIATE_CRASH_TRIM = False
LABELS = {
    "mom_12_1": "12-1m momentum", "mom_6_1": "6-1m momentum", "mom_3_1": "3-1m momentum",
    "dist_52w_high": "near 52w high", "trend_200": "above 200d avg", "sma_50_200": "50d vs 200d avg",
    "ret_1m": "1m return", "ret_5d": "5d return", "ret_1d": "1d return", "rsi_14": "RSI(14)",
    "dist_20d_high": "near 20d high", "dist_20d_low": "above 20d low", "vol_63": "63d volatility",
    "vol_252": "1y volatility", "downside_vol_126": "downside volatility", "max_dd_252": "1y drawdown",
    "idio_vol_252": "idiosyncratic volatility", "skew_63": "return skew", "vol_21": "21d volatility",
    "amihud_63": "illiquidity", "gap_1d": "today's gap", "oc_1d": "today's open-to-close", "range_1d": "today's range",
    "clv_1d": "close location", "relvol_1d": "relative volume",
}


def _log(m: str) -> None:
    print(f"[sheet] {m}", file=sys.stderr, flush=True)


class _Holdings:
    """Shim with the `info` interface the tax-aware optimiser expects."""

    def __init__(self, pos: dict, px: pd.Series):
        self.pos, self.px = pos, px

    def info(self, d):
        """Per stock: the gain and age of the lot a sale would consume first (FIFO)."""
        from .taxlots import first_lot_state
        return {t: first_lot_state(p, float(self.px.get(t, np.nan)), d) for t, p in self.pos.items()}


def _load_holdings(capital: float | None) -> tuple[dict, float, bool, dict]:
    from .taxlots import qty
    if HOLDINGS.exists():
        h = json.loads(HOLDINGS.read_text())
        pos = {t: p for t, p in h.get("positions", {}).items() if qty(p) > 0}
        return pos, float(h.get("cash", 0.0)), True, h.get("realized_this_fy", {})
    return {}, float(capital or 500_000), False, {}


def _checks(day, data, eligible: list[str]) -> dict:
    """Missing closes and the Yahoo vs NSE bhavcopy cross-check (best effort)."""
    from .nsefeeds import cm_bhavcopy, price_bands, surveillance
    last = data.close.loc[day, eligible]
    missing = [t for t in eligible if not np.isfinite(last.get(t, np.nan))]
    out = {"missing": missing, "mismatch": [], "max_diff": None, "nse_checked": False,
           "bands": {}, "surveillance": None}
    bc = cm_bhavcopy(day)
    if bc is not None:
        off = bc.set_index("symbol")["close"]
        diffs = {}
        for t in eligible:
            s = t.removesuffix(".NS")
            if s in off.index and np.isfinite(last.get(t, np.nan)) and off[s] > 0:
                diffs[t] = abs(last[t] / off[s] - 1)
        if diffs:
            out["nse_checked"] = True
            out["max_diff"] = max(diffs.values())
            out["mismatch"] = sorted(t for t, v in diffs.items() if v > DIFF_MAX)
    pb = price_bands()
    if pb is not None:
        b = pb[pb["series"] == "EQ"].set_index("symbol")["band"]
        out["bands"] = {t: float(b[t.removesuffix(".NS")]) for t in eligible
                        if t.removesuffix(".NS") in b.index and b[t.removesuffix(".NS")] <= 5}
    sv = surveillance()
    if sv is not None:
        out["surveillance"] = {t: sv[t.removesuffix(".NS")] for t in eligible if t.removesuffix(".NS") in sv}
    return out


def _regime(bench: pd.Series, close: pd.DataFrame, day) -> dict:
    b = bench.loc[:day]
    vol = np.log(b).diff().rolling(20).std() * np.sqrt(252)
    pct = (vol.iloc[-756:] < vol.iloc[-1]).mean()
    return {"nifty_vs_200d": float(b.iloc[-1] / b.rolling(200).mean().iloc[-1] - 1),
            "vol_20d": float(vol.iloc[-1]), "vol_pctile_3y": float(pct),
            "breadth_50d": float(breadth(close).loc[day]),
            "crash_state": bool(C.crash_flag(bench).loc[day])}


def _due(day, steps) -> tuple[bool, pd.Timestamp | None, pd.Timestamp | None]:
    if not STATE.exists():
        return True, None, None
    last = pd.Timestamp(json.loads(STATE.read_text())["last_rebalance"])
    n = int(((steps > last) & (steps <= day)).sum())
    nxt = steps[steps > last]
    nxt_date = nxt[REBAL_EVERY - 1] if len(nxt) >= REBAL_EVERY else last + pd.offsets.BDay(REBAL_EVERY)
    return n >= REBAL_EVERY, last, pd.Timestamp(nxt_date)


def _coef_check(model, feats, day) -> dict:
    coef = pd.Series(getattr(getattr(model, "score", None), "coef_", np.zeros(len(feats))), index=feats)
    path = UP_OUT / "coef_history.csv"
    row = pd.DataFrame([coef.rename(str(day.date()))])
    prev = pd.read_csv(path, index_col=0) if path.exists() else None
    res = {"flips": None, "norm_ratio": None, "alert": False}
    if prev is not None and len(prev):
        p = prev.iloc[-1].reindex(feats).fillna(0)
        big = (coef.abs() > coef.abs().median()) | (p.abs() > p.abs().median())
        res["flips"] = float((np.sign(coef[big]) != np.sign(p[big])).mean()) if big.any() else 0.0
        res["norm_ratio"] = float(np.linalg.norm(coef) / max(np.linalg.norm(p), 1e-12))
        res["alert"] = res["flips"] > 0.25 or not (0.67 <= res["norm_ratio"] <= 1.5)
        row = pd.concat([prev[prev.index != str(day.date())], row])
    UP_OUT.mkdir(parents=True, exist_ok=True)
    row.to_csv(path)
    return res


def _regime_paper(bench: pd.Series, day) -> dict:
    """Round 7 candidate, paper only: hold the Momentum 30 fund, or a low-volatility 30 fund while NIFTY closes
    a month below its 200-day average. Logged at each month's last sheet (output/upgrades/regime_paper.csv) to
    build a forward record; it changes nothing on the sheet."""
    b = bench.loc[:day].dropna()
    sma = b.rolling(200, min_periods=180).mean()
    below = bool(b.iloc[-1] < sma.iloc[-1]) if len(sma.dropna()) else False
    out = {"nifty_vs_200d": float(b.iloc[-1] / sma.iloc[-1] - 1) if len(sma.dropna()) else None,
           "signal_today": "Low-volatility 30" if below else "Momentum 30"}
    nxt = pd.bdate_range(day, periods=2)[1]
    if nxt.month != pd.Timestamp(day).month:          # the month's last session: the decision that counts
        path = UP_OUT / "regime_paper.csv"
        row = pd.DataFrame([{"date": str(pd.Timestamp(day).date()), "nifty": round(float(b.iloc[-1]), 2),
                             "sma200": round(float(sma.iloc[-1]), 2), "below": below,
                             "hold_next_month": out["signal_today"]}])
        old = pd.read_csv(path) if path.exists() else pd.DataFrame()
        if old.empty or str(pd.Timestamp(day).date()) not in set(old["date"].astype(str)):
            row.to_csv(path, mode="a", header=not path.exists(), index=False)
    return out


def _scorecard(nav: float | None, day, data, bench, have_holdings: bool) -> list[str]:
    path = UP_OUT / "nav_history.csv"
    if have_holdings and nav:
        h = pd.read_csv(path, parse_dates=["date"]) if path.exists() else pd.DataFrame(columns=["date", "nav"])
        h = pd.concat([h[h["date"] != day], pd.DataFrame([{"date": day, "nav": nav}])]).sort_values("date")
        h.to_csv(path, index=False)
    if not path.exists():
        return ["No live record yet: create holdings.json after your first trades and the sheet will track "
                "the account's value from then on."]
    h = pd.read_csv(path, parse_dates=["date"]).set_index("date")["nav"]
    if len(h) < 2:
        return [f"Live record started {h.index[0].date()}; comparisons appear from the next run."]
    start = h.index[0]
    from .data import download_series
    rows = [("Account (cash flows into holdings.json distort this: record deposits separately)",
             h.iloc[-1] / h.iloc[0] - 1)]
    for name, s in (("NIFTYBEES", bench),):
        s = s.loc[start:day]
        rows.append((name, s.iloc[-1] / s.iloc[0] - 1))
    try:
        etf = download_series("MOMENTUM.NS", start=str(start.date())).loc[start:day]
        rows.append(("NIFTY 200 Momentum 30 ETF (MOMENTUM.NS)", etf.iloc[-1] / etf.iloc[0] - 1))
    except Exception:                               # noqa: BLE001
        pass
    liq_then = liquidity_rank(data).shift(1) <= LIQ_TOP
    ew = data.close.pct_change().where(liq_then).mean(axis=1).loc[start:day].iloc[1:]
    rows.append(("Equal-weight 100 most traded", float((1 + ew).prod() - 1)))
    L = [f"Since {start.date()} (before tax):", "", "| Portfolio / benchmark | Return |", "|---|---|"]
    L += [f"| {n} | {r:+.1%} |" for n, r in rows]
    return L


def build_sheet(capital: float | None = None, force: bool = False, variant: str = "v3", key: str = "3m") -> dict:
    from . import news
    sp = _spec(variant, key)
    panel, steps, names, data, uni = _panel(sp["universe"], key, sp["nse"], alphas=sp.get("alphas", False))
    feats = list(names)
    if sp["neutral"]:
        panel, feats = F.neutralize(panel, feats)
    hz = F.HORIZONS[key]
    model = F.fit_latest(panel, steps, hz, feats, model_factory=MODELS[sp["model"]])
    day = steps[-1]
    rows = panel.xs(day, level=0, drop_level=False)
    scores = model.predict(rows[feats])["p_beat_raw"].droplevel(0)
    bench = load_daily(sp["universe"])[1]
    sectors = dict(uni.sectors)
    c = data.close
    px = c.loc[day]
    liq = liquidity_rank(data).loc[day]
    eligible = [t for t in scores.dropna().index if liq.get(t, 1e9) <= LIQ_TOP]

    # 1. Status
    chk = _checks(day, data, eligible)
    reg = _regime(bench, c, day)
    reg["paper_allocation"] = _regime_paper(bench, day)
    from . import taxlots as TL
    positions, cash, have_h, realized = _load_holdings(capital)
    nav = cash + sum(TL.qty(p) * float(px.get(t, np.nan)) for t, p in positions.items() if np.isfinite(px.get(t, np.nan)))
    reasons = []
    if len(chk["missing"]) > MISSING_MAX * len(eligible):
        reasons.append(f"{len(chk['missing'])} eligible stocks have no close for {day.date()}")
    if chk["nse_checked"] and len(chk["mismatch"]) > MISSING_MAX * len(eligible):
        reasons.append(f"{len(chk['mismatch'])} closes differ from NSE's by more than {DIFF_MAX:.1%}")
    coef = _coef_check(model, feats, day)
    if coef["alert"]:
        reasons.append(f"model coefficients moved sharply (sign flips {coef['flips']:.0%}, size ratio "
                       f"{coef['norm_ratio']:.2f})")
    status = "PAUSED" if reasons else ("HALF-SIZE" if reg["crash_state"] else "ACTIVE")
    due, last_reb, next_reb = _due(day, steps)
    due = due or force or not positions

    # News and exclusions
    w_prev = {t: TL.qty(p) * float(px.get(t, 0)) / nav for t, p in positions.items()} if nav > 0 else {}
    caps, mult, flags = news.guardrails(set(eligible) | set(positions), w_prev, day)
    try:                                         # institutional block-sale overhang: no adding for 15 sessions
        from .deals import live_caps
        from .fundamentals_pit import raw_shares_panel, split_factor_panel
        tk = list(c.columns)
        dcaps, dflags = live_caps(set(eligible) | set(positions), w_prev, day, c, raw_shares_panel(tk, c.index),
                                  k=split_factor_panel(tk, c.index))
        # Event study (2016-2026, 38 events at this size): no weakness after the first possible trade
        # (+0.5% at 5 days, t 0.5); the 5-day tail was fatter (15.8% vs 8.3% fell over 5%) but not
        # clearly (p 0.09). So the overhang is a flag, not a cap.
        for t in dcaps:
            flags[t] = (flags.get(t, "") + " " + dflags[t] + " (flag only)").strip()
    except Exception as e:                       # noqa: BLE001 - no deal data yet: the check is skipped
        _log(f"deal overhang check skipped: {e}")
    exclude = set(chk["missing"]) | set(chk["mismatch"]) | set(chk["bands"]) | set((chk["surveillance"] or {}))
    for t in chk["bands"]:
        flags[t] = (flags.get(t, "") + f" {chk['bands'][t]:.0f}% price band").strip()
    for t, v in (chk["surveillance"] or {}).items():
        flags[t] = (flags.get(t, "") + f" {v}").strip()

    # 2. Target weights and blotter
    ctx = C._context(data, sectors)
    ctx["crash"] = C.crash_flag(bench).reindex(c.index).fillna(False)
    ctx["acct"] = _Holdings(positions, px)
    ctx["exclude"] = exclude
    ctx["price_cap"] = 0.05 * nav
    target = pd.Series(dtype=float)
    due_trim = False
    if status != "PAUSED" and due:
        target = C.target_opt(scores, day, ctx, w_prev, tax_aware=True, crash="half", caps=caps, alpha_mult=mult)
        target = target[target >= 0.005]
        target = target / target.sum() * (0.5 if status == "HALF-SIZE" else 1.0)
    elif not due:
        target = pd.Series(w_prev, dtype=float)
        invested = float(target.sum())
        if IMMEDIATE_CRASH_TRIM and status == "HALF-SIZE" and invested > 0.55:
            # Entering the crash-risk state acts at once, not at the next scheduled rebalance:
            # trim every position in proportion down to half the account (sales only).
            target = target * (0.5 / invested)
            due_trim = True
    vetoed = [t for t in positions if caps.get(t, 1) == 0.0]
    for t in vetoed:                                 # a veto acts even between rebalances
        target[t] = 0.0
    blotter, est_cost, est_tax, turnover = [], 0.0, 0.0, 0.0
    zall = _size_neutral_z(scores, data, day, eligible)
    tiers = np.ceil(scores.reindex(eligible).rank(pct=True) * 10).clip(1, 10)
    for t in sorted(set(target.index) | set(positions)):
        price = float(px.get(t, np.nan))
        if not np.isfinite(price) or price <= 0:
            continue
        p = positions.get(t, {})
        held = int(TL.qty(p))
        want = int(np.floor(float(target.get(t, 0.0)) * nav / price)) if (due or due_trim or t in vetoed) else held
        dq = want - held
        note = []
        ls = TL.lots(p)
        if ls:
            note.append(f"oldest lot {(day - ls[0]['date']).days}d" + (f", {len(ls)} lots" if len(ls) > 1 else ""))
            for left, g in TL.cliff_lots(p, price, day):
                note.append(f"**tax cliff: a lot with ₹{g:,.0f} gain is {left}d from the 12.5% rate**")
        tax = 0.0
        if dq < 0 and ls:
            tax, st_res, lt_res = TL.sale_tax(p, -dq, price, day, realized)
            parts = []
            if st_res:
                parts.append(f"short-term {'gain' if st_res > 0 else 'loss'} ₹{abs(st_res):,.0f}")
            if lt_res:
                parts.append(f"long-term {'gain' if lt_res > 0 else 'loss'} ₹{abs(lt_res):,.0f}")
            note.append(", ".join(parts) + f"; extra tax this year ₹{tax:,.0f} (FIFO, cess, exemption)")
        action = ("BUY" if held == 0 else "ADD") if dq > 0 else ("SELL" if want == 0 and held > 0 else "TRIM") if dq < 0 else "HOLD"
        if t in vetoed:
            action, note = "SELL", note + ["news veto"]
        elif due_trim and dq < 0:
            note = note + ["crash-risk trim to half size"]
        cost = abs(dq) * price * C.COST + (C.DP_CHARGE if dq < 0 else 0.0)
        est_cost += cost if dq else 0.0
        est_tax += tax
        turnover += abs(dq) * price / max(nav, 1) / 2
        blotter.append({"action": action, "ticker": t, "sector": sectors.get(t, "Other"), "qty": dq, "target_qty": want,
                        "price": price, "limit_low": price * (1 - LIMIT_BAND), "limit_high": price * (1 + LIMIT_BAND),
                        "target_weight": float(target.get(t, 0.0)), "tier": int(tiers.get(t, 0)) if t in tiers else None,
                        "z": float(zall.get(t, np.nan)), "note": "; ".join(note), "est_cost": cost if dq else 0.0,
                        "flag": flags.get(t, "")})
    blot = pd.DataFrame(blotter)

    # 3. Drivers and risk contribution
    Z = pd.DataFrame(model._prep(rows[feats]), index=rows.index.get_level_values(1), columns=feats) \
        if hasattr(model, "_prep") else None
    coefv = pd.Series(model.score.coef_, index=feats) if hasattr(model, "score") else None
    w_fin = blot.set_index("ticker")["target_qty"] * blot.set_index("ticker")["price"] / max(nav, 1) if len(blot) else pd.Series(dtype=float)
    w_fin = w_fin[w_fin > 0]
    rc = _risk_contrib(w_fin, ctx["rets"], day)
    drivers = {}
    if Z is not None and coefv is not None:
        from .audit import GROUPS
        grp = {f: g for g, fs in GROUPS.items() for f in fs}
        for t in w_fin.index:
            if t in Z.index:
                # by feature group: correlated features (1y and idiosyncratic volatility) get large
                # opposite coefficients in Ridge, so single features would mislead
                contrib = (Z.loc[t] * coefv).groupby(lambda f: grp.get(f, "Other")).sum()
                contrib = contrib.sort_values(key=np.abs, ascending=False).head(2)
                drivers[t] = [f"{k.lower()} ({'+' if v > 0 else '−'})" for k, v in contrib.items()]

    # 4. Guardrails
    sec_w = w_fin.groupby(lambda t: sectors.get(t, "Other")).sum() if len(w_fin) else pd.Series(dtype=float)
    beta = _beta(w_fin, ctx["rets"], bench, day)
    size_pos = (liq.reindex(w_fin.index).rank(pct=True) * w_fin).sum() / max(w_fin.sum(), 1e-9) if len(w_fin) else np.nan
    size_tilt = float(1 - (liq.reindex(w_fin.index) / LIQ_TOP * w_fin).sum() / max(w_fin.sum(), 1e-9)) if len(w_fin) else np.nan
    guard = [("Largest stock", f"{w_fin.max():.1%} ({w_fin.idxmax().replace('.NS', '')})" if len(w_fin) else "—", "≤ 10%",
              len(w_fin) == 0 or w_fin.max() <= C.OPT_MAX_NAME + 0.01),
             ("Largest sector", f"{sec_w.max():.1%} ({sec_w.idxmax()})" if len(sec_w) else "—", "≤ 35%",
              len(sec_w) == 0 or sec_w.max() <= C.MAX_SECTOR + 0.01),
             ("Beta to NIFTY (1 year)", f"{beta:.2f}" if np.isfinite(beta) else "—", "0.85-1.15",
              not np.isfinite(beta) or 0.85 <= beta <= 1.15),
             ("Size position (1 = most traded)", f"{size_tilt:.2f}" if np.isfinite(size_tilt) else "—", "0.35-0.65",
              not np.isfinite(size_tilt) or 0.35 <= size_tilt <= 0.65),
             ("One-way turnover this run", f"{turnover:.1%}", "≤ 25% (first build exempt)",
              turnover <= 0.25 or not positions),
             ("Estimated costs", f"₹{est_cost:,.0f} ({est_cost / max(nav, 1) * 1e4:.0f} bps)", "", True),
             ("Estimated tax on sales", f"₹{est_tax:,.0f}", "", True)]
    del size_pos

    # Write
    ideas = TL.harvest_ideas(positions, px, day, realized, C.COST, C.DP_CHARGE) if have_h else []
    stamp = {"date": str(day.date()), "status": status, "reasons": reasons, "rebalance_due": bool(due),
             "crash_trim": bool(due_trim), "tax_ideas": ideas, "realized_this_fy": realized,
             "last_rebalance": str(last_reb.date()) if last_reb is not None else None,
             "next_rebalance": str(next_reb.date()) if next_reb is not None else None,
             "nav": nav, "cash": cash, "holdings_file": have_h, "regime": reg,
             "checks": {"missing": chk["missing"], "nse_checked": chk["nse_checked"], "max_diff": chk["max_diff"],
                        "mismatch": chk["mismatch"], "bands": chk["bands"], "surveillance": chk["surveillance"]},
             "coefficients": coef, "orders": blot.to_dict("records") if len(blot) else [],
             "guardrails": [{"metric": a, "value": b, "limit": cc, "pass": bool(d)} for a, b, cc, d in guard],
             "drivers": drivers, "risk_contribution": rc.to_dict() if len(rc) else {}, "flags": flags}
    md = _markdown(stamp, blot, drivers, rc, guard, _scorecard(nav if have_h else None, day, data, bench, have_h))
    from .llm import brief
    text = brief(stamp)                        # optional plain-English summary; dropped if it adds any number
    if text:
        stamp["brief"] = text
        md = md.replace("\n", "\n\n> " + text.replace("\n", " ") + "\n", 1) if "\n" in md else md
    UP_OUT.mkdir(parents=True, exist_ok=True)
    (UP_OUT / "plan_latest.md").write_text(md)
    (UP_OUT / "plan_latest.json").write_text(json.dumps(stamp, indent=1, default=str))
    (UP_OUT / "plans").mkdir(exist_ok=True)              # archive: sync-trades measures fills against it
    (UP_OUT / "plans" / f"plan_{day.date()}.json").write_text(json.dumps(stamp, default=str))
    if have_h and due and status != "PAUSED" and len(blot) and (blot["qty"] != 0).any():
        STATE.write_text(json.dumps({"last_rebalance": str(day.date())}))
    return {"md": md, "json": stamp}


def _size_neutral_z(scores, data, day, eligible) -> pd.Series:
    from scipy.stats import norm
    s = scores.reindex(eligible).rank(pct=True)
    size = np.log((data.close * data.volume).rolling(63, min_periods=40).mean().loc[day]).reindex(eligible).rank(pct=True)
    ok = s.notna() & size.notna()
    b = np.polyfit(size[ok], s[ok], 1)
    resid = s - (b[0] * size + b[1])
    return pd.Series(norm.ppf(resid.rank(pct=True).clip(0.005, 0.995)), index=eligible)


def _risk_contrib(w: pd.Series, rets: pd.DataFrame, day) -> pd.Series:
    if len(w) < 2:
        return pd.Series(dtype=float)
    from sklearn.covariance import LedoitWolf
    hist = rets.loc[:day, w.index].tail(252).fillna(0.0)
    S = LedoitWolf().fit(hist.to_numpy()).covariance_
    x = w.to_numpy() / w.sum()
    m = S @ x
    return pd.Series(x * m / (x @ m), index=w.index)


def _beta(w: pd.Series, rets: pd.DataFrame, bench: pd.Series, day) -> float:
    if len(w) == 0:
        return np.nan
    r = rets.loc[:day, w.index].tail(252).fillna(0.0) @ (w / w.sum())
    b = bench.pct_change().reindex(r.index).fillna(0.0)
    return float(np.cov(r, b)[0, 1] / np.var(b, ddof=1))


def _markdown(s: dict, blot: pd.DataFrame, drivers: dict, rc: pd.Series, guard, score_lines) -> str:
    reg, chk = s["regime"], s["checks"]
    sleeve = {"ACTIVE": "100% of the sleeve",
              "HALF-SIZE": "50% at the next rebalance (crash-risk state: half waits in NIFTYBEES; trimming at once "
                           "tested worse)",
              "PAUSED": "no changes: fix the data problems first"}[s["status"]]
    nse = (f"Yahoo vs NSE bhavcopy max difference {chk['max_diff']:.2%}, {len(chk['mismatch'])} excluded"
           if chk["nse_checked"] else "NSE bhavcopy not available yet (cross-check not done)")
    surv = ("not reachable" if chk["surveillance"] is None else f"{len(chk['surveillance'])} under ASM/GSM")
    L = [f"# quantmodel: 3-month rebalance sheet ({s['date']})", "",
         f"## 1. Status: **{s['status']}** ({sleeve})", "",
         f"- **Data:** {len(chk['missing'])} eligible stocks missing a close; {nse}; surveillance lists {surv}; "
         f"{len(chk['bands'])} on a 2% or 5% price band.",
         f"- **Regime:** NIFTY {reg['nifty_vs_200d']:+.1%} vs its 200-day average | 20-day volatility "
         f"{reg['vol_20d']:.1%} ({reg['vol_pctile_3y']:.0%} percentile of 3 years) | {reg['breadth_50d']:.0%} of "
         f"stocks above their 50-day average | crash-risk state: {'ON' if reg['crash_state'] else 'off'}.",
         f"- **Account:** ₹{s['nav']:,.0f}" + (" (from holdings.json)" if s["holdings_file"] else
                                               " (no holdings.json: an empty account is assumed)")
         + f" | cash ₹{s['cash']:,.0f}.",
         f"- **Rebalance:** {'due today' if s['rebalance_due'] else 'not due'}"
         + (f" (last {s['last_rebalance']})" if s["last_rebalance"] else "")
         + (f"; next about {s['next_rebalance']}" if s["next_rebalance"] and not s["rebalance_due"] else "") + "."]
    if s["reasons"]:
        L += ["", "**Paused because:** " + "; ".join(s["reasons"]) + "."]
    co = s["coefficients"]
    if co.get("flips") is not None:
        L.append(f"- **Model stability:** {co['flips']:.0%} of the main coefficients changed sign since the last run; "
                 f"size ratio {co['norm_ratio']:.2f}.")
    L += ["", "## 2. Orders (whole shares, against holdings.json)", ""]
    act = blot[blot["qty"] != 0] if len(blot) else blot
    if len(act) == 0:
        L.append("No orders today." + ("" if s["rebalance_due"] else " Keep the current positions."))
    else:
        L += ["| Action | Stock | Sector | Qty | Ref price | Limit band | Target weight | Tier / z | Notes | Est. cost |",
              "|---|---|---|---:|---:|---|---:|---|---|---:|"]
        order = {"SELL": 0, "TRIM": 1, "BUY": 2, "ADD": 3}
        for r in act.sort_values(by="action", key=lambda x: x.map(order)).itertuples():
            tz = f"{r.tier} / {r.z:+.2f}" if r.tier else "—"
            L.append(f"| **{r.action}** | {r.ticker.replace('.NS', '')} | {r.sector} | {r.qty:+d} | ₹{r.price:,.2f} | "
                     f"₹{r.limit_low:,.1f}-{r.limit_high:,.1f} | {r.target_weight:.1%} | {tz} | "
                     f"{r.note or '—'}{(' | ' + r.flag) if r.flag else ''} | ₹{r.est_cost:,.0f} |")
        L.append("")
        L.append(f"Sell first, then buy. Limit band ±{LIMIT_BAND:.1%} around the last close; check the 09:46 tracker "
                 "snapshot before buying a stock that opens far from it.")
    if s.get("tax_ideas"):
        L += ["", "**Tax ideas** (optional; no wash-sale rule in India, but check with your tax adviser):"]
        L += [f"- {x}" for x in s["tax_ideas"]]
    held = blot[(blot["qty"] == 0) & (blot["target_qty"] > 0)] if len(blot) else blot
    if len(held):
        L += ["", f"Unchanged: {', '.join(t.replace('.NS', '') for t in held['ticker'])}."]
    L += ["", "## 3. Why these stocks", ""]
    show = blot[blot["target_qty"] > 0].sort_values("target_weight", ascending=False).head(20) if len(blot) else blot
    for r in show.itertuples():
        d = ", ".join(drivers.get(r.ticker, [])) or "—"
        L.append(f"- **{r.ticker.replace('.NS', '')}** ({r.target_weight:.1%}; tier {r.tier}, size-neutral z {r.z:+.2f}): "
                 f"{d}; risk share {rc.get(r.ticker, np.nan):.0%}"
                 + ("; held mainly to balance risk against the equal-weight basket" if (r.tier or 0) <= 6 else "")
                 + (f"; ⚑ {r.flag}" if r.flag else ""))
    flagged = {t: f for t, f in s["flags"].items() if t not in set(show["ticker"] if len(show) else [])}
    if flagged:
        L += ["", "Other flags: " + "; ".join(f"{t.replace('.NS', '')}: {f}" for t, f in list(flagged.items())[:12])]
    L += ["", "## 4. Guardrails", "", "| Check | Plan | Limit | Status |", "|---|---|---|---|"]
    L += [f"| {a} | {b} | {c} | {'PASS' if d else '**CHECK**'} |" for a, b, c, d in guard]
    L += ["", "## 5. Live scorecard", ""] + score_lines
    L += ["", "---", "Tiers are deciles of the model's score among the 100 most traded stocks (10 = best). "
          "The backtest did not show this plan clearly beating a NIFTY 200 Momentum 30 index fund after tax "
          "(docs/ROBUSTNESS.md); the scorecard is the test that matters. Research output, not advice; "
          "no orders are placed."]
    return "\n".join(L)


def cmd_plan(args) -> None:
    out = build_sheet(args.capital, args.force)
    print(out["md"])


def add_commands(sub) -> None:
    p = sub.add_parser("plan", help="the rebalance sheet: status, orders against holdings.json, rationale, "
                                    "guardrails, live scorecard")
    p.add_argument("--capital", type=float, default=None, help="account size if there is no holdings.json")
    p.add_argument("--force", action="store_true", help="rebalance even if one is not due")
    p.set_defaults(func=cmd_plan)
