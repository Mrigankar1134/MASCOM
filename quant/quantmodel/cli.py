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
import warnings
from pathlib import Path

import pandas as pd

from .config import Config
from .data import download_prices, download_series, fetch_fred_bundle, synthetic_prices
from .universes import MARKET_PROXIES, get_universe

OUT_DIR = Path(__file__).resolve().parent.parent / "output"


def _cfg(args) -> Config:
    cfg = Config()
    for k in ("top_n", "horizon", "cost_bps", "ml_weight", "max_weight", "sector_cap"):
        v = getattr(args, k, None)
        if v is not None:
            setattr(cfg, k, v)
    if getattr(args, "no_vol_target", False):
        cfg.vol_target = None
    if getattr(args, "no_regime", False):
        cfg.use_regime = False
    return cfg


def _load(args):
    if args.synthetic:
        data, bench, sectors = synthetic_prices(seed=args.seed)
        return data.close, data.volume, bench, sectors, {}
    uni = get_universe(args.universe)
    data = download_prices(uni.tickers, start=args.start)
    bench = download_series(uni.benchmark, start=args.start)
    fred = fetch_fred_bundle() if uni.currency == "USD" or args.universe == "asx" else {}
    return data.close, data.volume, bench, uni.sectors, fred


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


def backtest_report(res, title: str) -> str:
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
             "## Calendar-year returns", "", fmt_table(yearly, tuple(yearly.columns)), "",
             "## Latest holdings", ""]
    last = max(res.holdings)
    h = res.holdings[last].sort_values(ascending=False)
    lines.append(f"As of {last.date()}, exposure {h.sum():.0%}:")
    lines.append("")
    lines += [f"* {t}: {w:.1%}" for t, w in h.items()]
    lines += ["", "## Caveats", ""] + [f"* {n}" for n in res.notes]
    return "\n".join(lines)


def cmd_backtest(args) -> None:
    from .backtest import run_backtest

    cfg = _cfg(args)
    close, volume, bench, sectors, fred = _load(args)
    res = run_backtest(close, bench, cfg, volume, sectors, fred, use_ml=not args.no_ml)
    name = "synthetic" if args.synthetic else args.universe
    report = backtest_report(res, name)
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"backtest_{name}.md").write_text(report)
    res.returns.to_csv(OUT_DIR / f"backtest_{name}_daily.csv")
    res.predictions.to_csv(OUT_DIR / f"backtest_{name}_predictions.csv")
    print(report)


def cmd_ablation(args) -> None:
    """One walk-forward run, then every combination of signal and risk overlay."""
    import copy

    from .backtest import run_backtest

    cfg = _cfg(args)
    close, volume, bench, sectors, fred = _load(args)
    base = run_backtest(close, bench, cfg, volume, sectors, fred)
    rows = {}
    for mode in ("blend", "ml", "book"):
        for overlay in (True, False):
            c = copy.deepcopy(cfg)
            if not overlay:
                c.vol_target, c.use_regime = None, False
            res = base if (mode == "blend" and overlay) else run_backtest(
                close, bench, c, volume, sectors, fred, predictions=base.predictions, score_mode=mode)
            st = res.stats.loc["strategy"]
            ic_col = {"blend": "score", "ml": "ml_score", "book": "book_score"}[mode]
            rows[f"{mode} / {'risk overlay' if overlay else 'fully invested'}"] = {
                "CAGR": st["CAGR"], "Volatility": st["Volatility"], "Sharpe": st["Sharpe"],
                "MaxDrawdown": st["MaxDrawdown"], "AvgExposure": st["AvgExposure"],
                "mean_IC": base.ic_stats.loc[ic_col, "mean_IC"],
                "IC_tstat": base.ic_stats.loc[ic_col, "IC_tstat"],
            }
    for b in ("equal_weight", "benchmark"):
        st = base.stats.loc[b]
        rows[b] = {"CAGR": st["CAGR"], "Volatility": st["Volatility"], "Sharpe": st["Sharpe"],
                   "MaxDrawdown": st["MaxDrawdown"]}
    table = pd.DataFrame(rows).T
    name = "synthetic" if args.synthetic else args.universe
    text = (f"# Ablation: {name} ({base.returns.index[0].date()} to {base.returns.index[-1].date()})\n\n"
            + fmt_table(table, ("CAGR", "Volatility", "MaxDrawdown", "AvgExposure"), 3))
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"ablation_{name}.md").write_text(text)
    (OUT_DIR / f"backtest_{name}.md").write_text(backtest_report(base, name))
    base.predictions.to_csv(OUT_DIR / f"backtest_{name}_predictions.csv")
    print(text)


def cmd_rank(args) -> None:
    from .analyze import rank_universe

    cfg = _cfg(args)
    close, volume, bench, sectors, _ = _load(args)
    table = rank_universe(close, bench, cfg, sectors, volume,
                          with_fundamentals=not (args.no_fundamentals or args.synthetic))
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

    cfg = _cfg(args)
    uni = get_universe(args.universe)
    tickers = list(dict.fromkeys(uni.tickers + [args.ticker]))
    data = download_prices(tickers, start=args.start)
    bench = download_series(uni.benchmark, start=args.start)
    sectors = dict(uni.sectors)
    sectors.setdefault(args.ticker, "Other")
    table = rank_universe(data.close, bench, cfg, sectors, data.volume,
                          with_fundamentals=not args.no_fundamentals)
    reg = regime_summary(bench, fetch_fred_bundle())
    text = stock_report(args.ticker, table, reg, cfg.horizon)
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"analyze_{args.ticker}.md").write_text(text)
    print(text)


def cmd_regime(args) -> None:
    from .regime import regime_summary

    px = MARKET_PROXIES[args.market]
    s = {k: download_series(v, start=args.start) for k, v in px.items()}
    summary = regime_summary(s["equity"], fetch_fred_bundle(), s["small"], s["large"], s["commodity"])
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

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
