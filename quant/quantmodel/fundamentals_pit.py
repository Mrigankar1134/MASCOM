"""Point-in-time fundamentals from NSE's own filings: a slow quality-value score (docs/NEWS.md).

    python -m quantmodel fund-collect --start 2015-01-01    # server: results XBRL + shareholding (hours; resumable)
    python -m quantmodel fund-test                          # IC of the score; v3 blended 75/25 with it

Each quarterly result is used from the session after NSE broadcast it (after 15:30 -> next
session), never from the quarter's end date. One filing per quarter: consolidated if filed,
else standalone. Measures, all from the quarterly statements:

* earnings yield: trailing-four-quarter profit attributable to owners / market cap
  (shares = paid-up capital / face value);
* margin change: trailing-four-quarter net margin minus the same a year earlier;
* profit growth: trailing-four-quarter profit vs a year earlier (capped at +/-100%);
* promoter holding change over the last two shareholding filings (a rising or steady promoter
  stake is the better sign; pledges are current-only and shown as a live flag);
* ROE: trailing-four-quarter profit / equity attributable to owners (equity is reported in the
  September and March filings, and carried forward between them);
* cash backing (accruals): year-to-date operating cash flow / year-to-date profit, from the same
  half-year and year filings (not for financials, whose cash flow means something else).
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .data import CACHE_DIR, _atomic_csv

DIR = CACHE_DIR / "nse" / "fundamentals"


def _log(m: str) -> None:
    print(f"[fund] {m}", file=sys.stderr, flush=True)


def _facts(v: dict, bank: bool) -> dict:
    g = lambda *ks: next((v[k] for k in ks if k in v), np.nan)  # noqa: E731
    if bank:
        revenue = g("InterestEarned", "RevenueFromOperations")
        pat = g("ProfitLossAfterTaxesMinorityInterestAndShareOfProfitLossOfAssociates", "ProfitLossForThePeriod",
                "ProfitLossFromOrdinaryActivitiesAfterTax")
    else:
        revenue = g("RevenueFromOperations", "Revenue")
        pat_all = g("ProfitLossForPeriod", "ProfitLossForThePeriod")
        nci = g("ProfitOrLossAttributableToNonControllingInterests")
        pat = pat_all - (nci if np.isfinite(nci) else 0.0)
        own = g("ProfitOrLossAttributableToOwnersOfParent")
        pat = own if np.isfinite(own) else pat
    paid, face = g("PaidUpValueOfEquityShareCapital"), g("FaceValueOfEquityShareCapital")
    # Balance sheet and cash flow: only in the half-year (Sep) and year (Mar) filings
    equity = g("EquityAttributableToOwnersOfParent", "Equity", "EquityAttributableToEquityHoldersOfParent")
    cfo_ytd = np.nan if bank else g("CashFlowsFromUsedInOperatingActivities@ytd")
    pat_ytd = g("ProfitLossForPeriod@ytd", "ProfitLossForThePeriod@ytd")
    return {"revenue": revenue, "pat": pat, "shares": paid / face if face and face > 0 else np.nan,
            "equity": equity, "cfo_ytd": cfo_ytd, "pat_ytd": pat_ytd}


def collect(tickers: list[str], start: str = "2015-01-01", skip_existing: bool = False,
            months: set[int] | None = None) -> None:
    """`months`, e.g. {3, 9}: only quarters ending in those months (the filings that carry the balance
    sheet and the cash-flow statement, enough for annual ROE and cash backing)."""
    from .nseapi import Client, results_list, shareholding, xbrl_values
    c = Client()
    DIR.mkdir(parents=True, exist_ok=True)
    t0 = pd.Timestamp(start)
    for i, t in enumerate(tickers, 1):
        sym = t.removesuffix(".NS")
        out = DIR / f"results_{sym}.csv"
        if skip_existing and out.exists():
            continue
        try:
            lst = results_list(c, sym)
        except Exception as e:                       # noqa: BLE001 - a delisted symbol can fail; go on
            _log(f"{i}/{len(tickers)} {sym}: {e}")
            continue
        rows = []
        for x in lst:
            end = pd.to_datetime(x.get("toDate"), format="%d-%b-%Y", errors="coerce")
            if pd.isna(end) or end < t0 or not x.get("xbrl") or x.get("period") != "Quarterly":
                continue
            if months and end.month not in months:
                continue
            rows.append({"end": end, "cons": x.get("consolidated") == "Consolidated", "bank": x.get("bank") in ("B", "Y"),
                         "broadcast": pd.to_datetime(x.get("broadCastDate") or x.get("filingDate"),
                                                     format="mixed", dayfirst=True, errors="coerce"),
                         "xbrl": x["xbrl"], "cumulative": x.get("cumulative")})
        if not rows:
            _log(f"{i}/{len(tickers)} {sym}: no quarterly XBRL")
            continue
        df = pd.DataFrame(rows)
        df = df[df["cumulative"] != "Cumulative"] if "cumulative" in df else df
        df = df.sort_values(["end", "cons"], ascending=[True, False]).drop_duplicates("end")  # consolidated first
        facts = []
        for r in df.itertuples():
            text = c.get(r.xbrl, kind="xbrl")
            f = _facts(xbrl_values(text or ""), r.bank)
            facts.append({"end": r.end, "broadcast": r.broadcast, "consolidated": r.cons, **f})
        _atomic_csv(pd.DataFrame(facts), out)
        shp = shareholding(c, sym)
        if shp:
            s = pd.DataFrame([{"date": pd.to_datetime(x.get("date"), format="%d-%b-%Y", errors="coerce"),
                               "broadcast": pd.to_datetime(x.get("broadcastDate"), format="%d-%b-%Y %H:%M:%S",
                                                           errors="coerce"),
                               "promoter": pd.to_numeric(x.get("pr_and_prgrp"), errors="coerce")} for x in shp])
            _atomic_csv(s.dropna(subset=["date"]).sort_values("date"), DIR / f"shp_{sym}.csv")
        _log(f"{i}/{len(tickers)} {sym}: {len(facts)} quarters")


def _available(ts: pd.Series) -> pd.Series:
    """Session a filing can first be used: the broadcast day if before 15:30, else the next weekday."""
    ts = pd.to_datetime(ts)
    late = (ts.dt.hour * 60 + ts.dt.minute) > 15 * 60 + 30
    d = ts.dt.normalize()
    return (d + pd.offsets.BDay(1)).where(late | (d.dt.weekday >= 5), d)


def _load(sym: str) -> pd.DataFrame | None:
    p = DIR / f"results_{sym}.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p, parse_dates=["end", "broadcast"]).sort_values("end")
    if df.empty:
        return None
    df["avail"] = _available(df["broadcast"].fillna(df["end"] + pd.Timedelta(days=60)))
    # Yahoo prices are adjusted for later splits and bonuses; filings report the share count of
    # their day. Express shares on today's basis: a jump of 20% or more between filings is a split
    # or bonus, and every earlier count is scaled by it. `k` = adjusted / reported shares.
    sh = df["shares"].ffill()
    jump = (sh / sh.shift(1)).where(lambda r: (r >= 1.2) | (r <= 1 / 1.2), 1.0).fillna(1.0)   # 1:4 bonus = 1.25
    k = jump[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    df["k"] = k
    df["shares_adj"] = df["shares"] * k
    df["pat4"] = df["pat"].rolling(4, min_periods=4).sum()
    df["rev4"] = df["revenue"].rolling(4, min_periods=4).sum()
    df["margin4"] = df["pat4"] / df["rev4"]
    df["margin_chg"] = df["margin4"] - df["margin4"].shift(4)
    df["growth"] = (df["pat4"] / df["pat4"].shift(4).abs() - 1).clip(-1, 1)
    for c in ("equity", "cfo_ytd", "pat_ytd"):
        if c not in df:
            df[c] = np.nan
    eq = df["equity"].where(df["equity"] > 0).ffill(limit=2)          # half-yearly, carried forward
    df["roe"] = (df["pat4"] / eq).clip(-1, 1)
    df["cfo_pat"] = (df["cfo_ytd"] / df["pat_ytd"].where(df["pat_ytd"] > 0)).clip(-2, 3)  # accruals: high = cash-backed
    return df


def _asof(df: pd.DataFrame, col: str, dates: pd.DatetimeIndex) -> pd.Series:
    s = df.dropna(subset=[col]).sort_values("avail").drop_duplicates("avail", keep="last").set_index("avail")[col]
    return s.reindex(dates.union(s.index)).ffill().reindex(dates)


def shares_panel(tickers: list[str], dates: pd.DatetimeIndex) -> pd.DataFrame | None:
    cols = {}
    for t in tickers:
        df = _load(t.removesuffix(".NS"))
        if df is not None:
            cols[t] = _asof(df, "shares_adj", dates)
    return pd.DataFrame(cols) if cols else None


def raw_shares_panel(tickers: list[str], dates: pd.DatetimeIndex) -> pd.DataFrame | None:
    """Shares as reported on each date (no adjustment), for sizing deals in traded units."""
    cols = {}
    for t in tickers:
        df = _load(t.removesuffix(".NS"))
        if df is not None:
            cols[t] = _asof(df, "shares", dates)
    return pd.DataFrame(cols) if cols else None


def split_factor_panel(tickers: list[str], dates: pd.DatetimeIndex) -> pd.DataFrame | None:
    """k = raw price / Yahoo-adjusted price implied by later splits and bonuses (1 when none)."""
    cols = {}
    for t in tickers:
        df = _load(t.removesuffix(".NS"))
        if df is not None:
            cols[t] = _asof(df, "k", dates)
    return pd.DataFrame(cols).fillna(1.0) if cols else None


def panels(tickers: list[str], dates: pd.DatetimeIndex, close: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {k: {} for k in ("earnings_yield", "margin_chg", "growth", "promoter_chg", "roe", "cfo_pat")}
    for t in tickers:
        sym = t.removesuffix(".NS")
        df = _load(sym)
        if df is not None:
            pat4, sh = _asof(df, "pat4", dates), _asof(df, "shares_adj", dates)
            out["earnings_yield"][t] = pat4 / (sh * close[t].reindex(dates))
            out["margin_chg"][t] = _asof(df, "margin_chg", dates)
            out["growth"][t] = _asof(df, "growth", dates)
            out["roe"][t] = _asof(df, "roe", dates)
            out["cfo_pat"][t] = _asof(df, "cfo_pat", dates)
        p = DIR / f"shp_{sym}.csv"
        if p.exists():
            s = pd.read_csv(p, parse_dates=["date", "broadcast"]).sort_values("date")
            s["avail"] = _available(s["broadcast"].fillna(s["date"] + pd.Timedelta(days=21)))
            s["promoter_chg"] = s["promoter"].diff()
            out["promoter_chg"][t] = _asof(s, "promoter_chg", dates)
    return {k: pd.DataFrame(v).reindex(columns=tickers) for k, v in out.items()}


FINANCIALS = {"Financials"}


def _within_sector_z(df: pd.DataFrame, sector: pd.Series, min_n: int = 4) -> pd.DataFrame:
    """Rank within each sector on each date, mapped to a normal z. Sectors with fewer than
    `min_n` reporting stocks fall back to the all-stock rank, so tiny groups do not get extremes."""
    from scipy.stats import norm
    out = pd.DataFrame(np.nan, index=df.index, columns=df.columns)
    allz = (df.rank(axis=1) - 0.5).div(df.notna().sum(axis=1), axis=0)
    for g, cols in sector.groupby(sector).groups.items():
        cols = [c for c in cols if c in df.columns]
        sub = df[cols]
        n = sub.notna().sum(axis=1)
        pct = (sub.rank(axis=1) - 0.5).div(n, axis=0)
        big = pd.DataFrame(np.repeat((n >= min_n).to_numpy()[:, None], len(cols), axis=1), index=pct.index,
                           columns=cols)
        pct = pct.where(big, allz[cols])
        out[cols] = pct
    return pd.DataFrame(norm.ppf(out.clip(0.001, 0.999)), index=df.index, columns=df.columns).where(df.notna())


def quality_value(tickers, dates, close, sectors: dict | None = None) -> pd.DataFrame:
    """Equal-weight average of z-scores ranked WITHIN SECTOR (so banks are compared with banks);
    margin change and profit growth are not used for Financials, whose 'revenue' is interest
    income and whose margins mean something else. NaN-safe; needs at least two inputs."""
    if sectors is None:
        from .universes import get_universe
        sectors = dict(get_universe("india_wide").sectors)
    sec = pd.Series({t: sectors.get(t, "Other") for t in tickers})
    fin = [t for t in tickers if sec[t] in FINANCIALS]
    pn = panels(tickers, dates, close)
    zs = []
    for k, df in pn.items():
        if k in ("margin_chg", "growth", "cfo_pat"):
            df = df.copy()
            df[fin] = np.nan
        zs.append(_within_sector_z(df, sec))
    stack = np.stack([z.to_numpy() for z in zs])
    with np.errstate(invalid="ignore"):
        m = np.nanmean(stack, axis=0)
    cnt = np.sum(np.isfinite(stack), axis=0)
    return pd.DataFrame(np.where(cnt >= 2, m, np.nan), index=dates, columns=tickers)


def cmd_collect(args) -> None:
    from .universes import get_universe
    if args.symbols_file:                            # e.g. the point-in-time members (pit-backtest)
        syms = [x.strip() for x in open(args.symbols_file) if x.strip()]
        collect([f"{x}.NS" for x in syms], args.start, skip_existing=True,
                months={3, 9} if args.half_yearly else None)
    else:
        collect(list(get_universe("india_wide").tickers), args.start, skip_existing=args.resume)


def _sectors() -> dict:
    from .universes import get_universe
    return dict(get_universe("india_wide").sectors)


SECTORS: dict = {}


def cmd_test(args) -> None:
    SECTORS.update(_sectors())
    from scipy.stats import norm

    from . import forecast as F
    from .audit import selection
    from .forecast_cli import load_daily
    from .upgrades import OUT, _size_neutral
    data, _, _, _ = load_daily("india_wide")
    lines = ["# Point-in-time quality-value score: test against v3", ""]
    for key in ("3m", "1m"):
        hz = F.HORIZONS[key]
        oos = pd.read_pickle(OUT / f"oos_{key}_v3.pkl")
        dates = pd.DatetimeIndex(sorted(set(oos.index.get_level_values(0))))
        qv = quality_value(list(data.close.columns), dates, data.close)
        q = qv.stack().rename("qv")
        q.index = q.index.set_names(oos.index.names)
        o = oos.join(q, how="left")
        o = o[o.index.get_level_values(0) >= pd.Timestamp(args.start)]
        has = o["qv"].notna().groupby(level=0).mean()
        o = o[o.index.get_level_values(0).isin(has[has > 0.6].index)]
        zp = o.groupby(level=0)["p_beat_raw"].transform(lambda s: norm.ppf(s.rank(pct=True).clip(0.005, 0.995)))
        zq = o.groupby(level=0)["qv"].transform(lambda s: (s - s.mean()) / s.std())
        variants = {"v3 alone": zp, "quality-value alone": zq.fillna(0),
                    "0.75 v3 + 0.25 quality-value": 0.75 * zp + 0.25 * zq.fillna(0)}
        lines += [f"## {hz.label} ({o.index.get_level_values(0).min().date()} onward, "
                  f"{o.index.get_level_values(0).nunique()} dates)", "",
                  "| Score | IC (t) | Top fifth vs average (t) | Size-neutral (t) |", "|---|---|---|---|"]
        tops = {}
        for name, sc in variants.items():
            x = o.assign(p_beat_raw=sc)
            m = selection(x, hz, 0.004)
            sn = selection(_size_neutral(x), hz, 0.004)
            lines.append(f"| {name} | {m['ic']:+.3f} ({m['ic_t']:.1f}) | {m['top_vs_avg']:+.2%} ({m['top_vs_avg_t']:.1f}) | "
                         f"{sn['top_vs_avg']:+.2%} ({sn['top_vs_avg_t']:.1f}) |")
            q80 = sc.groupby(level=0).transform(lambda v: v.rank(pct=True)) > 0.8
            sec = pd.Series(o.index.get_level_values(1), index=o.index).map(lambda t: SECTORS.get(t, "Other"))
            tops[name] = sec[q80].groupby(level=0).value_counts(normalize=True).unstack(fill_value=0).mean()
        tilt = (pd.DataFrame(tops).fillna(0))
        tilt["blend minus v3"] = tilt["0.75 v3 + 0.25 quality-value"] - tilt["v3 alone"]
        lines += ["", "Sector shares of the top fifth (average over dates): does the blend add a sector tilt?", "",
                  tilt.sort_values("blend minus v3").to_markdown(floatfmt=".3f"), ""]
    text = "\n".join(lines)
    (OUT / "fund_test.md").write_text(text)
    print(text)


def add_commands(sub) -> None:
    c = sub.add_parser("fund-collect", help="NSE quarterly results (XBRL) and shareholding, point in time (server)")
    c.add_argument("--start", default="2015-01-01")
    c.add_argument("--symbols-file", default=None, help="one NSE symbol per line (skips symbols already collected)")
    c.add_argument("--resume", action="store_true", help="skip symbols already collected")
    c.add_argument("--half-yearly", action="store_true", help="only the March and September filings (faster)")
    c.set_defaults(func=cmd_collect)
    t = sub.add_parser("fund-test", help="test the quality-value score and the 75/25 blend with v3")
    t.add_argument("--start", default="2017-01-01")
    t.set_defaults(func=cmd_test)
