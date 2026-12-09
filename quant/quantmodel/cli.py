"""Command-line interface.

    python -m quantmodel backtest --universe us_large
    python -m quantmodel backtest --synthetic
    python -m quantmodel rank --universe asx
    python -m quantmodel analyze WBC.AX --universe asx
    python -m quantmodel regime --market us
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import pandas as pd

from .config import Config
from .metrics import india_after_tax
from .data import (clean_prices, download_prices, download_series, fetch_fred_bundle,
                   synthetic_prices)
from .universes import MARKET_PROXIES, REGIME_EXTRAS, Universe, get_universe

OUT_DIR = Path(__file__).resolve().parent.parent / "output"


def _cfg(args, uni: Universe | None = None) -> Config:
    cfg = Config()
    if uni is not None and uni.cost_bps is not None:
        cfg.cost_bps = uni.cost_bps            # market default; --cost-bps overrides
    for k in ("top_n", "horizon", "cost_bps", "ml_weight", "max_weight", "sector_cap"):
        v = getattr(args, k, None)
        if v is not None:
            setattr(cfg, k, v)
    if getattr(args, "no_vol_target", False):
        cfg.vol_target = None
    if getattr(args, "no_regime", False):
        cfg.use_regime = False
    return cfg


def _fred_for(market: str) -> dict[str, pd.Series]:
    """FRED inputs per market. The US yield curve says little about India, but
    US high-yield spreads track the global risk appetite that drives foreign
    flows into Indian equities, so India keeps that one."""
    bundle = fetch_fred_bundle()
    if market == "india":
        return {k: v for k, v in bundle.items() if k == "BAMLH0A0HYM2"}
    return bundle


def _regime_extras(market: str, start: str) -> dict[str, pd.Series]:
    px = MARKET_PROXIES.get(market, {})
    return {k: download_series(px[k], start=start) for k in REGIME_EXTRAS if k in px}


class Loaded:
    def __init__(self, close, volume, bench, sectors, fred, extras=None, uni=None, log=()):
        self.close, self.volume, self.bench, self.sectors = close, volume, bench, sectors
        self.fred, self.extras, self.uni, self.log = fred, extras or {}, uni, list(log)


def _load(args, extra_tickers: list[str] | None = None) -> Loaded:
    if getattr(args, "synthetic", False):
        data, bench, sectors = synthetic_prices(seed=args.seed)
        return Loaded(data.close, data.volume, bench, sectors, {})
    uni = get_universe(args.universe)
    tickers = list(dict.fromkeys(uni.tickers + (extra_tickers or [])))
    data = download_prices(tickers, start=args.start)
    bench = download_series(uni.benchmark, start=args.start)
    close, log = data.close, []
    if uni.clean_prices:
        close, log = clean_prices(close)
        bench, blog = clean_prices(bench)
        log += blog
        for line in log:
            print(f"[data] {line}", file=sys.stderr)
    if uni.market == "india":
        fred = _fred_for("india")
    elif uni.currency == "USD" or uni.market == "asx":
        fred = fetch_fred_bundle()
    else:
        fred = {}
    extras = _regime_extras(uni.market, args.start)
    sectors = dict(uni.sectors)
    for t in extra_tickers or []:
        sectors.setdefault(t, "Other")
    return Loaded(close, data.volume, bench, sectors, fred, extras, uni, log)


def fmt_table(df: pd.DataFrame, pct_cols=(), digits=2) -> str:
    cols = list(df.columns)
    pct_cols = {str(c) for c in pct_cols}
    lines = ["| | " + " | ".join(str(c) for c in cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for idx, row in df.iterrows():
        cells = []
        for c in cols:
            v = row[c]
            if isinstance(v, (int, float)) and not pd.isna(v):
                cells.append(f"{v:.1%}" if str(c) in pct_cols else f"{v:.{digits}f}")
            else:
                cells.append("" if pd.isna(v) else str(v))
        lines.append(f"| {idx} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _india_tax_section(res) -> list[str]:
    r = res.returns
    rows = {
        "strategy (monthly rebalance, STCG 20%)": (res.stats.loc["strategy", "CAGR"],
                                                    india_after_tax(r["strategy"])),
        "equal weight (monthly rebalance, STCG 20%)": (res.stats.loc["equal_weight", "CAGR"],
                                                        india_after_tax(r["equal_weight"])),
        "NIFTY ETF buy and hold (LTCG 12.5% at the end)": (
            res.stats.loc["benchmark", "CAGR"], india_after_tax(r["benchmark"], realised=False)),
    }
    t = pd.DataFrame(rows, index=["PreTaxCAGR", "AfterTaxCAGR"]).T
    return ["## Indian tax drag (approximate)", "",
            "Monthly rebalancing realises almost every gain within 12 months, so it is "
            "short-term capital gain at 20%; a held ETF pays 12.5% long-term gains tax "
            "once, on sale (rates after the July 2024 Budget, unchanged in Budget 2026). "
            "Losses are carried forward. Ignores the Rs 1.25 lakh exemption, surcharge "
            "and cess. Not tax advice.", "", fmt_table(t, ("PreTaxCAGR", "AfterTaxCAGR")), ""]


def backtest_report(res, title: str, india: bool = False) -> str:
    pct = ("CAGR", "Volatility", "MaxDrawdown", "MonthlyHitRate", "WorstMonth",
           "BestMonth", "AvgTurnover", "AvgExposure")
    stats = res.stats.copy()
    order = ["CAGR", "Volatility", "Sharpe", "Sortino", "MaxDrawdown", "Calmar",
             "MonthlyHitRate", "WorstMonth", "BestMonth", "AvgTurnover", "AvgExposure",
             "InfoRatio_vs_bench", "Years"]
    stats = stats[[c for c in order if c in stats]]
    r = res.returns
    yearly = (1 + r).groupby(r.index.year).prod() - 1
    lines = [f"# Backtest: {title}", "",
             f"Period: {r.index[0].date()} to {r.index[-1].date()}", "",
             "## Performance", "", fmt_table(stats, pct), "",
             "## Forecast quality (out-of-sample rank IC per month)", "",
             "IC is the rank correlation between the forecast and the next month's "
             "realised returns. In equity research a mean IC of 0.02-0.05 is "
             "considered useful; above ~0.10 usually signals a bug or leakage.", "",
             fmt_table(res.ic_stats, ("IC_positive_share",), 3), "",
             "## Realised next-month return by forecast quintile (Q5 = best)", "",
             fmt_table(res.quintiles.rename(lambda q: f"Q{int(q)}").to_frame("mean_fwd_return").T,
                       [f"Q{int(q)}" for q in res.quintiles.index]), "",
             "## Calendar-year returns", "", fmt_table(yearly, tuple(yearly.columns)), ""]
    if india:
        lines += _india_tax_section(res)
    lines += ["## Latest holdings", ""]
    last = max(res.holdings)
    h = res.holdings[last].sort_values(ascending=False)
    lines.append(f"As of {last.date()}, exposure {h.sum():.0%}:")
    lines.append("")
    lines += [f"* {t}: {w:.1%}" for t, w in h.items()]
    lines += ["", "## Caveats", ""] + [f"* {n}" for n in res.notes]
    return "\n".join(lines)


def cmd_backtest(args) -> None:
    from .backtest import run_backtest

    d = _load(args)
    cfg = _cfg(args, d.uni)
    res = run_backtest(d.close, d.bench, cfg, d.volume, d.sectors, d.fred,
                       use_ml=not args.no_ml, regime_extras=d.extras)
    res.notes += [f"Data repair: {line}" for line in d.log]
    name = "synthetic" if args.synthetic else args.universe
    report = backtest_report(res, name, india=d.uni is not None and d.uni.market == "india")
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"backtest_{name}.md").write_text(report)
    res.returns.to_csv(OUT_DIR / f"backtest_{name}_daily.csv")
    res.predictions.to_csv(OUT_DIR / f"backtest_{name}_predictions.csv")
    print(report)


def cmd_ablation(args) -> None:
    """One walk-forward run, then every combination of signal and risk overlay."""
    import copy

    from .backtest import run_backtest

    d = _load(args)
    cfg = _cfg(args, d.uni)
    close, volume, bench, sectors, fred = d.close, d.volume, d.bench, d.sectors, d.fred
    base = run_backtest(close, bench, cfg, volume, sectors, fred, regime_extras=d.extras)
    base.notes += [f"Data repair: {line}" for line in d.log]
    india = d.uni is not None and d.uni.market == "india"
    rows = {}
    for mode in ("blend", "ml", "book"):
        for overlay in (True, False):
            c = copy.deepcopy(cfg)
            if not overlay:
                c.vol_target, c.use_regime = None, False
            res = base if (mode == "blend" and overlay) else run_backtest(
                close, bench, c, volume, sectors, fred, predictions=base.predictions,
                score_mode=mode, regime_extras=d.extras)
            st = res.stats.loc["strategy"]
            ic_col = {"blend": "score", "ml": "ml_score", "book": "book_score"}[mode]
            rows[f"{mode} / {'risk overlay' if overlay else 'fully invested'}"] = {
                "CAGR": st["CAGR"], "Volatility": st["Volatility"], "Sharpe": st["Sharpe"],
                "MaxDrawdown": st["MaxDrawdown"], "AvgExposure": st["AvgExposure"],
                "mean_IC": base.ic_stats.loc[ic_col, "mean_IC"],
                "IC_tstat": base.ic_stats.loc[ic_col, "IC_tstat"],
            }
            if india:
                rows[f"{mode} / {'risk overlay' if overlay else 'fully invested'}"][
                    "AfterTaxCAGR"] = india_after_tax(res.returns["strategy"])
    for b in ("equal_weight", "benchmark"):
        st = base.stats.loc[b]
        rows[b] = {"CAGR": st["CAGR"], "Volatility": st["Volatility"], "Sharpe": st["Sharpe"],
                   "MaxDrawdown": st["MaxDrawdown"]}
        if india:
            rows[b]["AfterTaxCAGR"] = india_after_tax(base.returns[b], realised=(b != "benchmark"))
    table = pd.DataFrame(rows).T
    name = "synthetic" if args.synthetic else args.universe
    text = (f"# Ablation: {name} ({base.returns.index[0].date()} to {base.returns.index[-1].date()})\n\n"
            + fmt_table(table, ("CAGR", "Volatility", "MaxDrawdown", "AvgExposure",
                                "AfterTaxCAGR"), 3))
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"ablation_{name}.md").write_text(text)
    (OUT_DIR / f"backtest_{name}.md").write_text(backtest_report(base, name, india=india))
    base.predictions.to_csv(OUT_DIR / f"backtest_{name}_predictions.csv")
    print(text)


def cmd_rank(args) -> None:
    from .analyze import rank_universe

    d = _load(args)
    cfg = _cfg(args, d.uni)
    close = d.close
    table = rank_universe(close, d.bench, cfg, d.sectors, d.volume,
                          with_fundamentals=not (args.no_fundamentals or args.synthetic),
                          final_weights=d.uni.final_weights if d.uni else None)
    cols = [c for c in ["sector", "final_score", "price_score", "p_up", "q10", "q50", "q90",
                        "quality_score", "value_score", "growth_score", "dividend_yield",
                        "flags", "suggested_weight"] if c in table]
    OUT_DIR.mkdir(exist_ok=True)
    name = "synthetic" if args.synthetic else args.universe
    table.to_csv(OUT_DIR / f"rank_{name}.csv")
    show = table[cols].head(args.show)
    pct = ("q10", "q50", "q90", "dividend_yield", "suggested_weight", "p_up")
    text = f"# Ranking: {name} as of {close.index[-1].date()}\n\n" + fmt_table(show, pct)
    (OUT_DIR / f"rank_{name}.md").write_text(text)
    print(text)


def cmd_analyze(args) -> None:
    from .analyze import rank_universe, stock_report
    from .regime import regime_summary

    d = _load(args, extra_tickers=[args.ticker])
    cfg = _cfg(args, d.uni)
    table = rank_universe(d.close, d.bench, cfg, d.sectors, d.volume,
                          with_fundamentals=not args.no_fundamentals,
                          final_weights=d.uni.final_weights if d.uni else None)
    reg = regime_summary(d.bench, d.fred, extras=d.extras)
    ta_lines = None
    try:
        from .data import clean_ohlcv, sanitize_ohlc
        from .technical import snapshot_checklist, ta_snapshot
        px = download_prices([args.ticker], start=args.start, ohlc=True)
        if d.uni is not None and d.uni.clean_prices:
            px, _ = clean_ohlcv(px)
        px, _ = sanitize_ohlc(px)
        ta_lines = snapshot_checklist(ta_snapshot(px, args.ticker))
    except Exception as e:  # the TA section is optional; never fail the report over it
        print(f"[ta] technical checklist skipped: {e}", file=sys.stderr)
    text = stock_report(args.ticker, table, reg, cfg.horizon, ta_lines)
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"analyze_{args.ticker}.md").write_text(text)
    print(text)


def cmd_regime(args) -> None:
    from .regime import regime_summary

    px = MARKET_PROXIES[args.market]
    s = {k: download_series(v, start=args.start) for k, v in px.items()}
    if args.market == "india":
        s["equity"], _ = clean_prices(s["equity"])
    extras = {k: s[k] for k in REGIME_EXTRAS if k in s}
    summary = regime_summary(s["equity"], _fred_for(args.market), s["small"], s["large"],
                             s["commodity"], extras=extras)
    print(json.dumps(summary, indent=2))


def main(argv: list[str] | None = None) -> None:
    warnings.filterwarnings("ignore", category=FutureWarning)
    p = argparse.ArgumentParser(prog="quantmodel", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, universe=True):
        if universe:
            sp.add_argument("--universe", default="us_large")
            sp.add_argument("--synthetic", action="store_true", help="offline simulated market")
        sp.add_argument("--start", default="2006-01-01")
        sp.add_argument("--seed", type=int, default=0)
        sp.add_argument("--top-n", dest="top_n", type=int)
        sp.add_argument("--horizon", type=int)
        sp.add_argument("--cost-bps", dest="cost_bps", type=float)
        sp.add_argument("--ml-weight", dest="ml_weight", type=float)
        sp.add_argument("--max-weight", dest="max_weight", type=float)
        sp.add_argument("--sector-cap", dest="sector_cap", type=float)
        sp.add_argument("--no-vol-target", action="store_true")
        sp.add_argument("--no-regime", action="store_true")

    b = sub.add_parser("backtest", help="walk-forward backtest")
    common(b)
    b.add_argument("--no-ml", action="store_true", help="book score only")
    b.set_defaults(func=cmd_backtest)

    ab = sub.add_parser("ablation", help="compare signals with and without the risk overlay")
    common(ab)
    ab.set_defaults(func=cmd_ablation)

    r = sub.add_parser("rank", help="rank a universe today")
    common(r)
    r.add_argument("--no-fundamentals", action="store_true")
    r.add_argument("--show", type=int, default=25)
    r.set_defaults(func=cmd_rank)

    a = sub.add_parser("analyze", help="full report on one stock")
    a.add_argument("ticker")
    common(a)
    a.add_argument("--no-fundamentals", action="store_true")
    a.set_defaults(func=cmd_analyze)

    g = sub.add_parser("regime", help="market regime dashboard")
    g.add_argument("--market", choices=list(MARKET_PROXIES), default="us")
    g.add_argument("--start", default="2006-01-01")
    g.set_defaults(func=cmd_regime)

    from .audit import add_commands as add_audit
    from .forecast_cli import add_commands
    add_commands(sub)
    add_audit(sub)
    from .intraday import add_commands as add_intraday
    add_intraday(sub)
    from .fyers import add_commands as add_fyers
    add_fyers(sub)
    from .tracker import add_commands as add_tracker
    add_tracker(sub)
    from .nsedata import add_commands as add_nse
    add_nse(sub)
    from .upgrades import add_commands as add_upgrades
    add_upgrades(sub)
    from .plan import add_commands as add_plan
    add_plan(sub)
    from .construct import add_commands as add_construct
    add_construct(sub)
    from .robustness import add_commands as add_robust
    add_robust(sub)
    from .sheet import add_commands as add_sheet
    add_sheet(sub)
    from .news import add_commands as add_news
    add_news(sub)
    from .deals import add_commands as add_deals
    add_deals(sub)
    from .fundamentals_pit import add_commands as add_fund
    add_fund(sub)
    from .pituniverse import add_commands as add_pit
    add_pit(sub)
    from .pitpanel import add_commands as add_pitbt
    from .corpactions import add_commands as add_ca
    add_ca(sub)
    from .pitexp import add_commands as add_pitexp
    add_pitexp(sub)
    from .llm import add_commands as add_llm
    add_llm(sub)
    add_pitbt(sub)
    from .webexport import add_commands as add_web
    add_web(sub)
    from .trades import add_commands as add_trades
    add_trades(sub)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
