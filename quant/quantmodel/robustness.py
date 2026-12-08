"""Is the edge real? Factor attribution and backtest-overfitting checks.

    python -m quantmodel robustness --variant v3

1. **Factor attribution** against the IIM Ahmedabad Indian Fama-French-momentum
   factors (Agarwalla, Jacob and Varma; survivorship-bias adjusted, daily):
   market (MF), size (SMB), value (HML) and momentum (WML). A return stream's
   alpha is what is left after those four, with Newey-West t-statistics.
   Data: https://faculty.iima.ac.in/iffm/Indian-Fama-French-Momentum/
2. **Probability of backtest overfitting** (Bailey, Borwein, Lopez de Prado and
   Zhu): combinatorially symmetric cross-validation (CSCV) over every strategy
   variant tried. The monthly returns are cut into 16 blocks; for each of the
   12,870 ways to pick 8 blocks as "in sample", the best in-sample variant is
   found and its rank out of sample recorded. PBO = the share of splits where
   that pick lands in the bottom half out of sample.
3. **Deflated Sharpe ratio** (Bailey and Lopez de Prado, 2014): the probability
   that the chosen strategy's true Sharpe ratio is above zero, after allowing
   for the number of trials run, the spread of their Sharpe ratios, and the
   skew and fat tails of its returns.
"""

from __future__ import annotations

import io
import itertools
import re
import sys

import numpy as np
import pandas as pd

from .data import CACHE_DIR
from .forecast_cli import load_daily
from .plan import LIQ_TOP, liquidity_rank
from .upgrades import OUT as UP_OUT, VARIANTS, _spec

IIMA = "https://faculty.iima.ac.in/iffm/Indian-Fama-French-Momentum/"
FACTORS = ["MF", "SMB", "HML", "WML"]

# Every 1-month / 3-month configuration tried in this project so far, for the deflated Sharpe ratio.
# (Forecast engines and audit experiments, the upgrade variants, decision layers, construction settings.)
TRIALS = (
    [f"forecast engine {e} x {h}" for e in ("gbdt", "ridge", "blend") for h in ("1m", "3m")]
    + [f"audit experiment {e}" for e in ("ridge", "depth3", "nopurge", "nosize", "ridge_nosize")]
    + [f"upgrade {v} x {h}" for v in VARIANTS for h in ("1m", "3m")]
    + [f"decision layer {s}" for s in ("S0", "S1", "S2", "S3", "S4", "S1L")]
    + [f"construction {c}" for c in ("S1L", "H", "OPT", "H20", "H45", "OPT g3", "OPT g30", "OPT lam0", "OPT lam3")]
    + [f"fine-tune {c}" for c in ("tax-aware", "crash gamma 30", "crash half", "tax-aware + crash half",
                                  "immediate crash trim", "OPT-15 stocks")]
    + [f"round 3 {c}" for c in ("v10 macro x 1m", "v10 macro x 3m", "6m target", "63/126 blend",
                                "quality-value blend x 1m", "quality-value blend x 3m")]
)


def _log(m: str) -> None:
    print(f"[robust] {m}", file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- #
# IIMA factors
# --------------------------------------------------------------------------- #

def iima_factors(refresh: bool = False) -> pd.DataFrame:
    """Daily factor returns (decimals), survivorship-bias adjusted. Cached."""
    import requests
    root = CACHE_DIR / "iima"
    root.mkdir(parents=True, exist_ok=True)
    path = root / "four_factors_daily_sba.csv"
    if refresh or not path.exists():
        hdr = {"User-Agent": "Mozilla/5.0"}
        page = requests.get(IIMA, headers=hdr, timeout=60).text
        links = re.findall(r'href="(DATA/[^"]*FourFactors_and_Market_Returns_Daily_SurvivorshipBiasAdjusted\.csv)"', page)
        if not links:
            raise SystemExit("IIMA page changed: no daily survivorship-adjusted factor file found.")
        raw = requests.get(IIMA + sorted(links)[-1], headers=hdr, timeout=120).content
        path.write_bytes(raw)
    df = pd.read_csv(path, na_values=["NA"])
    df.columns = [c.strip() for c in df.columns]
    df["Date"] = pd.to_datetime(df["Date"])
    return df.set_index("Date")[FACTORS + ["RF"]].astype(float) / 100.0


def _hac(X: np.ndarray, y: np.ndarray, lag: int) -> tuple[np.ndarray, np.ndarray, float]:
    """OLS coefficients, Newey-West t-statistics, R squared."""
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    n = len(y)
    XtX_inv = np.linalg.inv(X.T @ X)
    Xe = X * e[:, None]
    S = Xe.T @ Xe
    for k in range(1, lag + 1):
        w = 1 - k / (lag + 1)
        G = Xe[k:].T @ Xe[:-k]
        S += w * (G + G.T)
    V = XtX_inv @ S @ XtX_inv
    t = beta / np.sqrt(np.diag(V))
    r2 = 1 - e.var() / y.var()
    return beta, t, float(r2)


def attribute(series: dict[str, pd.Series], fac: pd.DataFrame, excess_rf: dict[str, bool], lag: int = 10) -> pd.DataFrame:
    rows = []
    for name, r in series.items():
        d = pd.concat([r.rename("y"), fac], axis=1, join="inner").dropna()
        y = (d["y"] - d["RF"]).to_numpy() if excess_rf[name] else d["y"].to_numpy()
        X = np.column_stack([np.ones(len(d)), d[FACTORS].to_numpy()])
        b, t, r2 = _hac(X, y, lag)
        rows.append({"series": name, "from": d.index[0].date(), "to": d.index[-1].date(),
                     "alpha a year": b[0] * 252, "alpha t": t[0],
                     **{f"{f} beta": b[i + 1] for i, f in enumerate(FACTORS)},
                     **{f"{f} t": t[i + 1] for i, f in enumerate(FACTORS)}, "R2": r2})
    return pd.DataFrame(rows).set_index("series")


# --------------------------------------------------------------------------- #
# Strategy return streams
# --------------------------------------------------------------------------- #

def active_stream(oos: pd.DataFrame, data, every: int = 20, short: bool = False) -> pd.Series:
    """Daily returns of: top fifth of the liquid top 100 by score (equal weight), minus
    the equal-weighted liquid top 100 (or minus the bottom fifth, with short=True).
    Rebalanced every `every` trading days; no costs (a pure signal test)."""
    c = data.close
    rets = c.pct_change()
    liq = liquidity_rank(data)
    dates = sorted(set(oos.index.get_level_values(0)))
    rebal = [d for i, d in enumerate(dates) if i % max(1, every // 5) == 0]
    out = pd.Series(np.nan, index=c.index)
    for k, d in enumerate(rebal):
        end = rebal[k + 1] if k + 1 < len(rebal) else c.index[-1]
        s = oos.xs(d, level=0)["p_beat_raw"].dropna()
        s = s[liq.loc[d].reindex(s.index) <= LIQ_TOP]
        if len(s) < 20:
            continue
        q = s.rank(pct=True)
        top, bot = q.index[q > 0.8], q.index[q <= 0.2]
        period = c.index[(c.index > d) & (c.index <= end)]
        if len(period) == 0:
            continue
        g = (1 + rets.loc[period].fillna(0)).cumprod()
        long = g[top].mean(axis=1)
        other = g[bot].mean(axis=1) if short else g[s.index].mean(axis=1)
        # daily returns of buy-and-hold baskets over the period
        lr = long.pct_change().fillna(long.iloc[0] - 1)
        orr = other.pct_change().fillna(other.iloc[0] - 1)
        out.loc[period] = (lr - orr).to_numpy()
    return out.dropna()


def ew_liquid(data) -> pd.Series:
    liq_then = liquidity_rank(data).shift(1) <= LIQ_TOP
    return data.close.pct_change().where(liq_then).mean(axis=1)


# --------------------------------------------------------------------------- #
# CSCV / PBO and the deflated Sharpe ratio
# --------------------------------------------------------------------------- #

def _sharpe(M: np.ndarray) -> np.ndarray:
    sd = M.std(axis=0, ddof=1)
    return np.where(sd > 0, M.mean(axis=0) / sd, 0.0)


def pbo(M: pd.DataFrame, n_blocks: int = 16) -> dict:
    """CSCV over a (periods x strategies) matrix of returns."""
    M = M.dropna()
    T, N = M.shape
    T -= T % n_blocks
    A = M.iloc[-T:].to_numpy()
    blocks = np.array_split(np.arange(T), n_blocks)
    logits, degr, loss = [], [], []
    for comb in itertools.combinations(range(n_blocks), n_blocks // 2):
        is_idx = np.concatenate([blocks[i] for i in comb])
        oos_idx = np.concatenate([blocks[i] for i in range(n_blocks) if i not in comb])
        sr_is, sr_oos = _sharpe(A[is_idx]), _sharpe(A[oos_idx])
        best = int(np.argmax(sr_is))
        rank = (sr_oos < sr_oos[best]).sum() + 0.5 * ((sr_oos == sr_oos[best]).sum() - 1)
        w = (rank + 1) / (N + 1)
        logits.append(np.log(w / (1 - w)))
        degr.append((sr_is[best], sr_oos[best]))
        loss.append(sr_oos[best] < 0)
    logits = np.array(logits)
    d = np.array(degr)
    slope = np.polyfit(d[:, 0], d[:, 1], 1)[0]
    return {"strategies": N, "periods": T, "splits": len(logits), "PBO": float((logits <= 0).mean()),
            "median logit": float(np.median(logits)), "P(best in-sample loses out of sample)": float(np.mean(loss)),
            "IS->OOS Sharpe slope": float(slope)}


def deflated_sharpe(r: pd.Series, n_trials: int, sr_var: float) -> dict:
    """Bailey and Lopez de Prado (2014). Sharpe ratios per period (not annualised)."""
    from scipy.stats import kurtosis, norm, skew
    r = r.dropna()
    T = len(r)
    sr = r.mean() / r.std(ddof=1)
    g3, g4 = skew(r), kurtosis(r, fisher=False)
    emc = 0.5772156649
    sr0 = np.sqrt(sr_var) * ((1 - emc) * norm.ppf(1 - 1 / n_trials) + emc * norm.ppf(1 - 1 / (n_trials * np.e)))
    z = (sr - sr0) * np.sqrt(T - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    psr = (sr - 0) * np.sqrt(T - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    return {"periods": T, "Sharpe per period": sr, "annualised Sharpe": sr * np.sqrt(12),
            "trials": n_trials, "Sharpe needed to beat luck (annualised)": sr0 * np.sqrt(12),
            "probabilistic Sharpe (vs 0)": float(norm.cdf(psr)), "deflated Sharpe": float(norm.cdf(z)),
            "skew": float(g3), "kurtosis": float(g4)}


# --------------------------------------------------------------------------- #

def _monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def report(variant: str = "v3", key: str = "3m") -> str:
    fac = iima_factors()
    data, bc, _, uni = load_daily("india_wide")
    oos = pd.read_pickle(UP_OUT / f"oos_{key}_{variant}.pkl")
    cons = pd.read_pickle(UP_OUT / f"construct_{variant}_{key}_returns.pkl")
    ew = ew_liquid(data)
    nifty = bc.pct_change()
    act = active_stream(oos, data)
    ls = active_stream(oos, data, short=True)
    series = {
        f"{variant} top fifth minus liquid top 100 (no costs)": act,
        f"{variant} top fifth minus bottom fifth (no costs)": ls,
        "OPT portfolio, before tax, after costs": cons["OPT"]["pre"],
        "OPT portfolio minus equal-weight top 100": cons["OPT"]["pre"] - ew.reindex(cons["OPT"]["pre"].index),
        "S1L portfolio (current plan), before tax": cons["S1L"]["pre"],
        "Equal-weight top 100 then (the universe itself)": ew,
        "NIFTYBEES": nifty,
    }
    rf = {k: not ("minus" in k) for k in series}
    att = attribute(series, fac, rf)
    L = [f"# Is the edge real? ({variant}, {key})", "",
         "## 1. Alpha after the IIMA India factors (market, size, value, momentum)", "",
         "Daily returns regressed on the IIM Ahmedabad survivorship-adjusted factors; Newey-West t-statistics "
         "(10 lags). Long-only rows use returns over the risk-free rate; 'minus' rows are already active returns. "
         f"Overlap with the factor data: to {att['to'].max()}.", "",
         "| Return stream | Alpha a year (t) | Market | Size (SMB) | Value (HML) | Momentum (WML) | R² |",
         "|---|---|---|---|---|---|---|"]
    for k, r in att.iterrows():
        L.append(f"| {k} | {r['alpha a year']:+.1%} ({r['alpha t']:.1f}) | {r['MF beta']:+.2f} ({r['MF t']:.1f}) | "
                 f"{r['SMB beta']:+.2f} ({r['SMB t']:.1f}) | {r['HML beta']:+.2f} ({r['HML t']:.1f}) | "
                 f"{r['WML beta']:+.2f} ({r['WML t']:.1f}) | {r['R2']:.2f} |")

    # Strategy matrix for CSCV: every model variant as the same simple active strategy, plus every construction.
    cols = {}
    for h in ("3m", "1m"):
        for v in VARIANTS:
            p = UP_OUT / f"oos_{h}_{v}.pkl"
            if p.exists():
                o = pd.read_pickle(p)
                d, *_ = load_daily(_spec(v, h)["universe"])
                cols[f"{v} {h}"] = _monthly(active_stream(o, d))
                _log(f"stream {v} {h}")
    model_M = pd.DataFrame(cols)
    cons_M = pd.DataFrame({k: _monthly(v["pre"] - ew.reindex(v["pre"].index).fillna(0)) for k, v in cons.items()})
    L += ["", "## 2. Probability of backtest overfitting (CSCV, 16 blocks, 12,870 splits)", "",
          "| Set of strategies | Strategies | Months | PBO | P(best in-sample loses out of sample) | "
          "In-sample to out-of-sample Sharpe slope |", "|---|---|---|---|---|---|"]
    for name, M in (("Model variants (1m and 3m; top fifth minus liquid top 100)", model_M),
                    ("Portfolio constructions (minus equal-weight top 100)", cons_M)):
        r = pbo(M)
        L.append(f"| {name} | {r['strategies']} | {r['periods']} | {r['PBO']:.0%} | "
                 f"{r['P(best in-sample loses out of sample)']:.0%} | {r['IS->OOS Sharpe slope']:+.2f} |")
    L += ["", "PBO under 50% means picking the best in-sample variant tends to pick an above-median one out of "
          "sample. The slope is how much of an in-sample Sharpe advantage survives (1 = all; 0 or below = none).", ""]

    allM = pd.concat([model_M, cons_M], axis=1)
    sr_var = float(_sharpe(allM.dropna().to_numpy()).var(ddof=1))
    L += ["## 3. Deflated Sharpe ratio", "",
          f"Trials counted: {len(TRIALS)} configurations on the 1-month and 3-month path (listed in "
          "`robustness.TRIALS`), plus a harsher count of 200 for everything else tried in the project. "
          "The spread of Sharpe ratios across trials is measured on the strategies above. Monthly returns.", "",
          "| Strategy | Months | Sharpe (annualised) | Trials | Sharpe needed to beat luck | Probabilistic Sharpe | Deflated Sharpe |",
          "|---|---|---|---|---|---|---|"]
    for name, r in ((f"{variant} {key} active (top fifth minus liquid top 100)", _monthly(act)),
                    ("OPT minus equal-weight top 100", cons_M["OPT"]),
                    ("S1L minus equal-weight top 100", cons_M["S1L"])):
        for n in (len(TRIALS), 200):
            dsr = deflated_sharpe(r, n, sr_var)
            L.append(f"| {name} | {dsr['periods']} | {dsr['annualised Sharpe']:.2f} | {n} | "
                     f"{dsr['Sharpe needed to beat luck (annualised)']:.2f} | {dsr['probabilistic Sharpe (vs 0)']:.0%} | "
                     f"{dsr['deflated Sharpe']:.0%} |")
    L += ["", "Deflated Sharpe = the probability that the true Sharpe ratio is above what the best of that many "
          "useless trials would show by luck. Above 95% is the usual bar."]
    text = "\n".join(L)
    (UP_OUT / f"robustness_{variant}_{key}.md").write_text(text)
    return text


def cmd_report(args) -> None:
    print(report(args.variant, args.horizon))


def add_commands(sub) -> None:
    p = sub.add_parser("robustness", help="IIMA factor alpha, backtest-overfitting probability, deflated Sharpe")
    p.add_argument("--variant", default="v3")
    p.add_argument("--horizon", default="3m")
    p.set_defaults(func=cmd_report)
