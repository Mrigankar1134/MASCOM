"""v3 and the plan on a point-in-time universe built from NSE's bhavcopy (no survivorship).

    python -m quantmodel pit-backtest [--top 200]     # walk-forward v3 (3m) + the plan, all on the PIT panel

Universe on each date: the `top` stocks by 63-session average traded value among those that traded
that day (series EQ, company ISINs). Prices: returns are close / NSE's previous close (already adjusted
on the ex-date of splits and bonuses), chained into an adjusted price; open/high/low get the same
factor; volume is value / adjusted close, so price x volume is the rupee value traded.

Delistings and mergers: after a stock's last trade its price is held flat (so a holding is valued at
its last traded price and sold at the next rebalance); it leaves the universe the day it stops
trading. Its label over a horizon that crosses the delisting is therefore its return up to the last
trade, not missing.

Sectors: the hand-assigned map for the 183 current stocks, else NSE's industry (from the announcement
records' `smIndustry`, mapped to the same 11 sectors), else "Unclassified".
"""

from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd

from .data import CACHE_DIR

BHAV = CACHE_DIR / "nse" / "bhav"
INDUSTRY = CACHE_DIR / "nse" / "isin_industry.csv"
SECTOR_RULES = [
    ("Financials", r"bank|finance|financial|insurance|nbfc|housing finance|broking|asset management"),
    ("Tech", r"software|computers|it enabled|information technology|technology"),
    ("Health", r"pharma|health|hospital|diagnostic|medical|biotech"),
    ("Energy", r"oil|gas|petroleum|refiner|petrochem|coal"),
    ("Utilities", r"^power|power generation|power distribution|electric utilit"),
    ("Materials", r"steel|metal|mining|cement|chemical|fertili|pesticide|agrochem|paper|aluminium|alloys|minerals|glass|paint|dyes|pigment|casting|forging"),
    ("Comms", r"telecom|media|entertainment|broadcasting|printing|publishing"),
    ("RealEstate", r"realty|real estate|construction - real"),
    ("Staples", r"food|fmcg|personal care|beverage|tobacco|sugar|tea|coffee|edible|dairy|consumer food|brew|distiller|cigarette"),
    ("ConsDisc", r"auto|tyre|textile|hotel|retail|consumer durable|gems|jewel|leisure|apparel|footwear|"
                 r"travel|restaurant|household"),
    ("Industrials", r"construction|engineering|electrical|capital goods|infrastructure|transport|logistics|"
                    r"shipping|aviation|defence|machinery|industrial|packaging|plastic|ceramic|electronics|cable|bearing|"
                    r"diesel|compressor|pump|trading"),
]


def _log(m: str) -> None:
    print(f"[pit] {m}", file=sys.stderr, flush=True)


def _files(start: str):
    return [f for f in sorted(BHAV.glob("*.csv.gz")) if f.name[:8] >= start.replace("-", "")]


# Fallback on the company's name when NSE gives no industry (older and delisted companies). Only words that
# name a business; generic ones ("Industries", "Enterprises") are left Unclassified rather than guessed.
NAME_RULES = [
    ("Financials", r"\bbank\b|finance|financial|capital\b|housing fin|insurance|securities|\bwam\b|asset manag|invest"),
    ("Health", r"pharma|life ?science|bioscien|health|hospital|remed|drug|laborator|diagnost|medi"),
    ("Tech", r"technolog|software|infotech|infosys|\bsystems\b|digital|\bdata\b|computer|infoway|\bit\b"),
    ("Energy", r"\boil\b|petro|\bgas\b|refin|coal"),
    ("Utilities", r"\bpower\b|electricity|\benergy\b"),
    ("Materials", r"steel|metal|cement|alloy|chemical|rasayan|enzyme|fertili|paper|mining|minerals|alumin|glass|paint"),
    ("RealEstate", r"real ?estate|realty|propert|developers|proptech|housing\b(?! fin)"),
    ("Comms", r"media|telecom|entertainment|communication|broadcast|publication"),
    ("Staples", r"\bfoods?\b|feeds|agri|beverage|sugar|\btea\b|dairy|edible|consumer products"),
    ("ConsDisc", r"\bauto\b|motor|fashion|retail|jewel|textile|apparel|tyre|hotel|travel|leisure|footwear|appliance"),
    ("Industrials", r"infra|engineer|construction|logistics|shipyard|shipping|airline|aviation|defen|electrical|"
                    r"cable|machiner|equipment|projects|railway"),
]
# Well-known companies merged away before NSE's records carried an industry or a name
MANUAL = {"HDFC": "Financials", "INGVYSYABK": "Financials", "CRISIL": "Financials", "RANBAXY": "Health",
          "CADILAHC": "Health", "MINDTREE": "Tech", "AFFLE": "Tech", "TEJASNET": "Tech", "UPERGANGES": "Staples",
          "SWIGGY": "ConsDisc", "VMM": "ConsDisc", "COX&KINGS": "ConsDisc", "PRSMJOHNSN": "Materials"}
_NAMES: dict | None = None


def company_names() -> dict:
    """Symbol -> company name, from NSE's equity list and its delisted-companies file."""
    global _NAMES
    if _NAMES is None:
        _NAMES = {}
        try:
            dl = pd.read_excel(BHAV / "delisted.xlsx")
            _NAMES.update(zip(dl["Symbol"].astype(str).str.strip(), dl["Company Name"].astype(str)))
        except Exception:                                  # noqa: BLE001
            pass
        p = CACHE_DIR / "nse" / "EQUITY_L.csv"
        if p.exists():
            eq = pd.read_csv(p)
            eq.columns = [c.strip() for c in eq.columns]
            _NAMES.update(zip(eq["SYMBOL"].astype(str).str.strip(), eq["NAME OF COMPANY"].astype(str)))
    return _NAMES


def sector_for(symbol: str, industry: str | None, hand: dict, name: str | None = None) -> str:
    import re
    if f"{symbol}.NS" in hand:
        return hand[f"{symbol}.NS"]
    if symbol in MANUAL:
        return MANUAL[symbol]
    if isinstance(industry, str):
        s = industry.lower()
        for sec, pat in SECTOR_RULES:
            if re.search(pat, s):
                return sec
    if isinstance(name, str):
        s = name.lower()
        for sec, pat in NAME_RULES:
            if re.search(pat, s):
                return sec
    return "Unclassified"


def _long(start: str) -> pd.DataFrame:
    parts = []
    for f in _files(start):
        df = pd.read_csv(f, usecols=["isin", "symbol", "open", "high", "low", "close", "prevclose", "value"])
        parts.append(df.assign(date=pd.Timestamp(f.name[:8])))
    return pd.concat(parts, ignore_index=True)


def link_isins(x: pd.DataFrame) -> dict[str, str]:
    """ISIN -> the first ISIN of its chain. A split changes the ISIN (the face value changes) but not the
    symbol: an ISIN that starts within 3 sessions after another with the same symbol stopped continues it."""
    days = pd.Index(sorted(x["date"].unique()))
    pos = pd.Series(np.arange(len(days)), index=days)
    g = x.sort_values("date").groupby("isin")
    first, last = g.first(), g.last()                        # first/last row per ISIN (date, symbol)
    ends: dict[str, list[tuple[int, str]]] = {}
    for isin, r in last.iterrows():
        ends.setdefault(r["symbol"], []).append((int(pos[r["date"]]), isin))
    root = {}
    for isin, r in first.sort_values("date").iterrows():
        p0 = int(pos[r["date"]])
        prev = [i for pl, i in ends.get(r["symbol"], []) if 1 <= p0 - pl <= 3 and i != isin]
        root[isin] = root.get(prev[0], prev[0]) if prev else isin
    return root


# price multipliers of common bonus and split ratios: 1:1, 1:2, 2:1, 3:1, 1:3, 3:2, 2:3, 4:1 / 5:1 split,
# 9:1 / 10:1 split. Drops of 5-20% are left out: they are circuit limits and real falls (checked against
# Yahoo: a 1:5 bonus ratio, -16.7%, matched far more crash days than bonuses)
CA_RATIOS = np.array([1 / 2, 2 / 3, 1 / 3, 1 / 4, 3 / 4, 2 / 5, 3 / 5, 1 / 5, 1 / 10])


def _ca_adjusted_returns(close, prev, open_, tol: float = 0.025):
    """close / previous close - 1, except where NSE's previous close was not adjusted for a bonus or split:
    the day opens within `tol` of a standard ratio (e.g. -33.3% for a 1:2 bonus); that ratio is taken out.
    Moves of 50% or more that match no ratio are treated as bad prints (0)."""
    r = close / prev - 1
    gap = (open_ / prev).to_numpy()
    k = np.abs(gap[..., None] - CA_RATIOS).argmin(axis=-1)
    ratio = CA_RATIOS[k]
    hit = (np.abs(gap - ratio) < tol) & ((close / open_ - 1).abs().to_numpy() < 0.15)
    adj = close / (prev * pd.DataFrame(ratio, index=close.index, columns=close.columns)) - 1
    out = r.mask(pd.DataFrame(hit, index=r.index, columns=r.columns), adj)
    return out.where(out.abs() < 0.5), int(hit.sum())


def build(start: str = "2012-01-01", top: int = 200, keep: int = 260, total_return: bool = True):
    """(data, members, sectors, delisted): data has close/open/high/low/volume (adjusted); columns are
    tickers (latest symbol + .NS), one per company: ISINs that changed with a split are chained."""
    from .universes import get_universe
    x = _long(start)
    root = link_isins(x)
    x["key"] = x["isin"].map(root)
    n_linked = sum(1 for k, v in root.items() if k != v)
    sym = x.sort_values("date").groupby("key")["symbol"].last().to_dict()
    isins_of = x.groupby("key")["isin"].unique().to_dict()
    piv = lambda f: x.pivot_table(index="date", columns="key", values=f, aggfunc="last").sort_index().astype("float64")  # noqa: E731
    v = piv("value")
    tv = v.rolling(63, min_periods=40).mean()
    rank = tv.where(v.notna()).rank(axis=1, ascending=False)
    ever = rank.columns[(rank <= keep).any()]
    _log(f"{x['isin'].nunique()} ISINs traded ({n_linked} split re-issues chained); {len(ever)} companies "
         f"were ever in the top {keep}")
    x = x[x["key"].isin(set(ever))]
    num = {f: piv(f).reindex(columns=ever) for f in ("open", "high", "low", "close", "prevclose")}
    v = v[ever]
    close, prev = num["close"], num["prevclose"]
    r, n_ca = _ca_adjusted_returns(close, prev, num["open"])
    n_div = 0
    if total_return:                                 # dividends on the ex-date: (close + dividend) / previous close
        from .corpactions import dividends
        dv = dividends()
        if len(dv):
            dv = dv.assign(key=dv["isin"].map(root)).dropna(subset=["key"])
            dv = dv[dv["key"].isin(set(ever))]
            div = dv.pivot_table(index="ex_date", columns="key", values="dividend", aggfunc="sum")
            div = div.reindex(index=close.index, columns=close.columns)
            add = (div / prev).where(close.notna() & (div / prev < 0.3))
            r = r.add(add.fillna(0)).where(r.notna())
            n_div = int(add.notna().sum().sum())
    traded = close.notna()
    growth = (1 + r.fillna(0)).cumprod()
    # adjusted close: the return chain, scaled so the last traded price is the real one
    adj = growth * (close.ffill().iloc[-1] / growth.where(traded).ffill().iloc[-1])
    lastday = close.apply(lambda s_: s_.last_valid_index())
    adj = adj.where(traded)
    factor = adj / close
    data_close = adj.ffill(limit=300)                    # flat after the last trade (exit at the last price)
    hand = dict(get_universe("india_wide").sectors)
    ind = pd.read_csv(INDUSTRY).set_index("isin")["industry"].to_dict() if INDUSTRY.exists() else {}
    names, seen = {}, set()
    for k in ever:
        s_ = str(sym.get(k, k))
        name = f"{s_}.NS" if f"{s_}.NS" not in seen else f"{s_}~{k[-4:]}.NS"
        seen.add(name)
        names[k] = name
    ren = lambda df: df.rename(columns=names)  # noqa: E731
    data = SimpleNamespace(close=ren(data_close), open=ren(num["open"] * factor), high=ren(num["high"] * factor),
                           low=ren(num["low"] * factor), volume=ren(v / adj), repaired=None)
    members = ren((rank[ever] <= top) & traded)
    industry = {k: next((ind[i] for i in reversed(list(isins_of[k])) if i in ind), None) for k in ever}
    cn = company_names()
    sectors = {names[k]: sector_for(str(sym.get(k, "")), industry[k], hand, cn.get(str(sym.get(k, "")))) for k in ever}
    delisted = {names[k]: str(lastday[k].date()) for k in ever
                if pd.notna(lastday[k]) and lastday[k] < close.index[-5]}
    _log(f"{n_ca} bonus/split days where NSE's previous close was not adjusted, corrected; "
         f"{n_div} dividends added (total return: {total_return})")
    _log(f"panel {data.close.shape}; {len(delisted)} stopped trading before the end; "
         f"sectors: {pd.Series(sectors).value_counts().to_dict()}")
    return data, members, sectors, delisted


def walk_forward(top: int = 200, key: str = "3m"):
    from . import forecast as F
    from .forecast_cli import _with_labels, load_daily
    from .upgrades import MODELS, OUT
    data, members, sectors, delisted = build(top=top)
    _, bc, bo, _ = load_daily("india_wide")
    bc = bc.reindex(data.close.index).ffill()
    feats = F.daily_features(data, bc)
    names = list(F.DAILY_FEATURES)
    steps = data.close.index
    base = F.long_panel(feats, F.RAW_DAILY, steps)
    hz = F.HORIZONS[key]
    fwd, ex = F.daily_labels(data, bc, bo, hz)
    panel = _with_labels(base, fwd, ex)
    tgt = F.sector_resid_target(fwd, data.close, sectors, hz.h)
    sec = pd.Series({t: sectors.get(t, "Unclassified") for t in fwd.columns})
    secmed = fwd.T.groupby(sec).transform("median").T
    st = lambda df: df.stack(future_stack=True).reindex(panel.index).to_numpy()  # noqa: E731
    panel = panel.assign(target=st(tgt), secrel=st(fwd - secmed))
    m = members.stack(future_stack=True).reindex(panel.index).fillna(False).to_numpy()
    panel = panel[m]
    _log(f"PIT panel rows: {len(panel):,} (top {top} on each date)")
    panel, fl = F.neutralize(panel, names)
    oos = F.run_walk_forward(panel, steps, hz, fl, model_factory=MODELS["resid"],
                             checkpoint=OUT / f"ckpt_{key}_pit{top}.pkl")
    dv = np.log((data.close * data.volume).rolling(63, min_periods=40).mean())
    oos["log_tv"] = dv.stack(future_stack=True).reindex(oos.index).to_numpy()
    oos.to_pickle(OUT / f"oos_{key}_pit{top}.pkl")
    _log(f"{len(oos):,} predictions")
    return oos, data, members, sectors, delisted, bc


def report(top: int = 200) -> str:
    from . import construct as C
    from . import forecast as F
    from .audit import selection
    from .metrics import perf_stats
    from .upgrades import OUT, _size_neutral
    oos, data, members, sectors, delisted, bc = walk_forward(top)
    hz = F.HORIZONS["3m"]
    L = [f"# v3 and the plan on a point-in-time universe (top {top} by traded value on each date)", "",
         f"Panel: {data.close.shape[1]} stocks ever in the universe, {len(delisted)} of them stopped trading before "
         f"the end (delisted, merged or suspended), held at their last price after that.", "",
         "## Stock selection (3 months, out of sample)", "",
         "| Window | Dates | IC (t) | Top fifth vs average (t) | Size-neutral (t) |", "|---|---|---|---|---|"]
    for name, a, b in (("All", "1900", "2100"), ("2014-2019", "2014", "2019-12-31"), ("2020 onward", "2020", "2100")):
        d = oos.index.get_level_values(0)
        w = oos[(d >= pd.Timestamp(a)) & (d <= pd.Timestamp(b))]
        m = selection(w, hz, 0.004)
        sn = selection(_size_neutral(w), hz, 0.004)
        L.append(f"| {name} | {m['dates']} | {m['ic']:+.3f} ({m['ic_t']:.1f}) | {m['top_vs_avg']:+.2%} "
                 f"({m['top_vs_avg_t']:.1f}) | {sn['top_vs_avg']:+.2%} ({sn['top_vs_avg_t']:.1f}) |")
    # portfolio
    runs = {"The plan (tax-aware optimiser + crash guard)": (C.target_opt, {"tax_aware": True, "crash": "half"}),
            "Equal-weight 100 most traded (same costs and tax)": (C.target_ew, {})}
    rows, series = [], {}
    for name, (fn, kw) in runs.items():
        pre = C.run(oos, data, bc, sectors, fn, tax=False, **kw)
        post = C.run(oos, data, bc, sectors, fn, tax=True, **kw)
        series[name] = (pre["returns"], post["returns"], pre["turnover"])
        _log(f"{name} done")
    idx = series[next(iter(series))][0].index
    mom = momentum30_pit(data, members).reindex(idx).fillna(0)
    nb = bc.pct_change().reindex(idx).fillna(0)
    L += ["", f"## The plan on this universe ({idx[0].date()} to {idx[-1].date()}; 0.20% a side; taxed, sold at the end)",
          "", "| Strategy | Before tax | After tax | Sharpe | Max drawdown | Turnover |", "|---|---|---|---|---|---|"]
    for name, (pre, post, to) in series.items():
        s = perf_stats(pre)
        L.append(f"| {name} | {C._cagr(pre):+.1%} | {C._cagr(post):+.1%} | {s['Sharpe']:.2f} | {s['MaxDrawdown']:.1%} | {to:.1f}x |")
    for name, r in (("Momentum 30 replica on this universe (fund: TER, tax at the end)", mom), ("NIFTYBEES", nb)):
        s = perf_stats(r)
        L.append(f"| {name} | {C._cagr(r):+.1%} | {C._cagr(C.after_tax_hold(r)):+.1%} | {s['Sharpe']:.2f} | "
                 f"{s['MaxDrawdown']:.1%} | |")
    # survivorship check against IIMA factors
    try:
        from .robustness import attribute, iima_factors
        fac = iima_factors()
        liq = C.liquidity_rank(data)
        ew = data.close.pct_change().where((liq.shift(1) <= 100) & members.shift(1, fill_value=False)).mean(axis=1)
        ew = ew[ew.index >= idx[0]]
        att = attribute({"ew": ew}, fac, {"ew": True})
        r = att.loc["ew"]
        L += ["", "## Survivorship check", "",
              f"Equal-weight 100 most traded on this universe, against the IIMA survivorship-free factors: alpha "
              f"{r['alpha a year']:+.1%} a year (t {r['alpha t']:.1f}). On today's 183-stock list the same basket "
              "showed +6.8% (t 4.5)."]
    except Exception as e:                                  # noqa: BLE001
        L += ["", f"(Factor check skipped: {e})"]
    text = "\n".join(L)
    (OUT / f"pit_backtest_{top}.md").write_text(text)
    pd.to_pickle({k: v for k, v in series.items()}, OUT / f"pit_returns_{top}.pkl")
    return text


def momentum30_pit(data, members, n: int = 30, cap: float = 0.05, ter: float = 0.004, cost: float = 0.001):
    """The Momentum 30 replica restricted to stocks in the point-in-time universe on each rebalance date."""
    from .construct import momentum30_replica
    return momentum30_replica(data, n=n, cap=cap, ter=ter, cost=cost, eligible=members)


def add_commands(sub) -> None:
    p = sub.add_parser("pit-backtest", help="v3 and the plan on the point-in-time bhavcopy universe")
    p.add_argument("--top", type=int, default=200)
    p.set_defaults(func=lambda a: print(report(a.top)))
