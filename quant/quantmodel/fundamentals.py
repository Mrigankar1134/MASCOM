"""Fundamental analysis from annual financial statements.

Implements the guide's stock-level tests:
  * valuation discipline          (p2, p7, p17, p21, p42)   -> value metrics
  * earnings growth is critical   (p7, p13)                 -> growth metrics
  * quality: durable cash flow,
    strong balance sheet          (p15, p26, p36)           -> quality metrics, F-score
  * "improvers"                   (p18 ClearBridge)         -> improver score
  * dividend traps                (p11 Plato)               -> dividend_trap, dividend_cut_risk
  * concept stocks                (p15 Yarra)               -> concept_stock

Yahoo provides only about four annual periods, so these metrics are a
*current snapshot* screen. They are not used in the historical backtest,
which would need point-in-time fundamentals to avoid look-ahead bias.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

ALIASES: dict[str, list[str]] = {
    "revenue": ["Total Revenue", "Operating Revenue"],
    "gross_profit": ["Gross Profit"],
    "net_income": ["Net Income Common Stockholders", "Net Income",
                   "Net Income From Continuing Operation Net Minority Interest"],
    "ebitda": ["EBITDA", "Normalized EBITDA"],
    "eps": ["Diluted EPS", "Basic EPS"],
    "total_assets": ["Total Assets"],
    "equity": ["Common Stock Equity", "Stockholders Equity"],
    "total_debt": ["Total Debt"],
    "cash": ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"],
    "current_assets": ["Current Assets"],
    "current_liabilities": ["Current Liabilities"],
    "long_term_debt": ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"],
    "shares": ["Ordinary Shares Number", "Share Issued"],
    "cfo": ["Operating Cash Flow"],
    "fcf": ["Free Cash Flow"],
    "capex": ["Capital Expenditure"],
    "dividends_paid": ["Cash Dividends Paid", "Common Stock Dividend Paid"],
}


def _get(df: pd.DataFrame | None, key: str, col: int = 0) -> float:
    """Value of the first alias found in `df` for period `col` (0 = latest)."""
    if df is None or df.empty or col >= df.shape[1]:
        return math.nan
    for name in ALIASES[key]:
        if name in df.index:
            v = df.loc[name].iloc[col]
            if isinstance(v, pd.Series):
                v = v.iloc[0]
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if not math.isnan(v):
                return v
    return math.nan


def _div(a: float, b: float) -> float:
    if b is None or a is None or math.isnan(a) or math.isnan(b) or b == 0:
        return math.nan
    return a / b


def _prior(df: pd.DataFrame | None, key: str) -> tuple[float, int]:
    """Most recent earlier-period value and how many periods back it is.

    Yahoo statements sometimes have a blank year (for example Westpac's
    FY2024 net income); skipping it beats reporting no growth at all.
    """
    if df is None or df.empty:
        return math.nan, 1
    for col in range(1, df.shape[1]):
        v = _get(df, key, col)
        if not math.isnan(v):
            return v, col
    return math.nan, 1


def _growth(cur: float, prev: float, years: int = 1) -> float:
    """Annual growth rate; compounded when both values are positive."""
    if math.isnan(cur) or math.isnan(prev) or prev == 0:
        return math.nan
    if years > 1 and cur > 0 and prev > 0:
        return (cur / prev) ** (1.0 / years) - 1
    return (cur - prev) / abs(prev) / years


@dataclass
class Statements:
    income: pd.DataFrame | None
    balance: pd.DataFrame | None
    cashflow: pd.DataFrame | None
    dividends: pd.Series | None = None    # per-share cash dividends, dated


def piotroski_fscore(st: Statements) -> tuple[int, int, dict[str, int]]:
    """Piotroski (2000) F-score: nine binary signals of financial strength.

    Returns (score, signals_available, detail). Signals that cannot be computed
    (for example current ratio for a bank) are left out rather than scored 0,
    so compare `score / signals_available` across sectors.
    """
    inc, bal, cf = st.income, st.balance, st.cashflow
    ni0, ni1 = _get(inc, "net_income", 0), _get(inc, "net_income", 1)
    ta0, ta1, ta2 = (_get(bal, "total_assets", i) for i in (0, 1, 2))
    avg_ta0 = np.nanmean([ta0, ta1]) if not math.isnan(ta0) else math.nan
    avg_ta1 = np.nanmean([ta1, ta2]) if not math.isnan(ta1) else math.nan
    roa0, roa1 = _div(ni0, avg_ta0), _div(ni1, avg_ta1)
    cfo0 = _get(cf, "cfo", 0)
    lev0 = _div(_get(bal, "long_term_debt", 0), ta0)
    lev1 = _div(_get(bal, "long_term_debt", 1), ta1)
    cr0 = _div(_get(bal, "current_assets", 0), _get(bal, "current_liabilities", 0))
    cr1 = _div(_get(bal, "current_assets", 1), _get(bal, "current_liabilities", 1))
    sh0, sh1 = _get(bal, "shares", 0), _get(bal, "shares", 1)
    gm0 = _div(_get(inc, "gross_profit", 0), _get(inc, "revenue", 0))
    gm1 = _div(_get(inc, "gross_profit", 1), _get(inc, "revenue", 1))
    at0 = _div(_get(inc, "revenue", 0), avg_ta0)
    at1 = _div(_get(inc, "revenue", 1), avg_ta1)

    tests: dict[str, float | bool] = {
        "roa_positive": roa0 > 0 if not math.isnan(roa0) else math.nan,
        "cfo_positive": cfo0 > 0 if not math.isnan(cfo0) else math.nan,
        "roa_improving": roa0 > roa1 if not (math.isnan(roa0) or math.isnan(roa1)) else math.nan,
        "cfo_exceeds_ni": cfo0 > ni0 if not (math.isnan(cfo0) or math.isnan(ni0)) else math.nan,
        "leverage_falling": lev0 <= lev1 if not (math.isnan(lev0) or math.isnan(lev1)) else math.nan,
        "liquidity_improving": cr0 > cr1 if not (math.isnan(cr0) or math.isnan(cr1)) else math.nan,
        "no_dilution": sh0 <= sh1 * 1.005 if not (math.isnan(sh0) or math.isnan(sh1)) else math.nan,
        "margin_improving": gm0 > gm1 if not (math.isnan(gm0) or math.isnan(gm1)) else math.nan,
        "turnover_improving": at0 > at1 if not (math.isnan(at0) or math.isnan(at1)) else math.nan,
    }
    detail = {k: int(v) for k, v in tests.items() if not (isinstance(v, float) and math.isnan(v))}
    return sum(detail.values()), len(detail), detail


def ttm_dividend_per_share(dividends: pd.Series | None, asof: pd.Timestamp | None = None) -> float:
    if dividends is None or len(dividends) == 0:
        return 0.0
    idx = pd.DatetimeIndex(dividends.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    s = pd.Series(dividends.to_numpy(float), index=idx).sort_index()
    asof = asof or s.index.max()
    s = s[s.index <= asof]
    if s.empty:
        return 0.0
    # Ex-dates drift by a few days from year to year, so a plain 365-day window
    # can catch last year's payment of the same season (three semi-annual
    # payments, five quarterly ones). Shorten the window by half the usual gap
    # between payments: monthly payers keep 12, quarterly 4, semi-annual 2.
    gaps = s.index.to_series().diff().dt.days.dropna()
    gaps = gaps[gaps > 7]                      # ignore specials paid with a regular dividend
    gap = float(gaps.tail(8).median()) if len(gaps) else 365.0
    window = 365.0 - min(gap, 365.0) / 2
    return float(s[s.index > asof - pd.Timedelta(days=window)].sum())


def compute_metrics(st: Statements, price: float, is_financial: bool = False,
                    price_drawdown: float = math.nan, fx: float = 1.0) -> dict[str, float]:
    """Valuation, quality, growth, income and risk-flag metrics for one stock.

    `fx` is units of the trading (price) currency per unit of the reporting
    currency, so market cap is expressed in the reporting currency and every
    valuation ratio compares like with like.
    """
    inc, bal, cf = st.income, st.balance, st.cashflow
    shares = _get(bal, "shares", 0)
    mcap = shares * price / fx if not math.isnan(shares) else math.nan
    ni, (ni1, ni_k) = _get(inc, "net_income", 0), _prior(inc, "net_income")
    rev, (rev1, rev_k) = _get(inc, "revenue", 0), _prior(inc, "revenue")
    eps, (eps1, eps_k) = _get(inc, "eps", 0), _prior(inc, "eps")
    equity, equity1 = _get(bal, "equity", 0), _prior(bal, "equity")[0]
    assets = _get(bal, "total_assets", 0)
    debt, cash = _get(bal, "total_debt", 0), _get(bal, "cash", 0)
    cfo = _get(cf, "cfo", 0)
    fcf, (fcf1, fcf_k) = _get(cf, "fcf", 0), _prior(cf, "fcf")
    gp = _get(inc, "gross_profit", 0)
    ebitda = _get(inc, "ebitda", 0)
    div_paid = abs(_get(cf, "dividends_paid", 0)) if not math.isnan(_get(cf, "dividends_paid", 0)) else 0.0

    dps = ttm_dividend_per_share(st.dividends)
    dividend_yield = _div(dps, price) if dps > 0 else (_div(div_paid, mcap) if div_paid else 0.0)
    ev = mcap + (0 if math.isnan(debt) else debt) - (0 if math.isnan(cash) else cash)

    m: dict[str, float] = {
        "market_cap": mcap,
        # value
        "earnings_yield": _div(ni, mcap),
        "fcf_yield": math.nan if is_financial else _div(fcf, mcap),
        "book_to_market": _div(equity, mcap),
        "ebitda_ev": math.nan if is_financial else _div(ebitda, ev),
        "pe": _div(mcap, ni) if ni and ni > 0 else math.nan,
        # quality
        "roe": _div(ni, np.nanmean([equity, equity1])),
        "roa": _div(ni, assets),
        "gross_profitability": _div(gp, assets),
        "accruals": math.nan if is_financial else _div(ni - cfo, assets),
        "leverage": math.nan if is_financial else _div(debt, assets),
        "fcf_margin": math.nan if is_financial else _div(fcf, rev),
        # growth
        "revenue_growth": _growth(rev, rev1, rev_k),
        "eps_growth": (_growth(eps, eps1, eps_k) if not (math.isnan(eps) or math.isnan(eps1))
                       else _growth(ni, ni1, ni_k)),
        "fcf_growth": math.nan if is_financial else _growth(fcf, fcf1, fcf_k),
        # income
        "dividend_yield": dividend_yield,
        "payout_ratio": _div(div_paid, ni) if div_paid else 0.0,
        "fcf_payout": math.nan if is_financial else (_div(div_paid, fcf) if div_paid else 0.0),
    }
    score, n, _ = piotroski_fscore(st)
    m["fscore"] = float(score)
    m["fscore_n"] = float(n)
    m["fscore_pct"] = _div(score, n)

    # "Improvers" (ClearBridge p18): margin expansion, rising ROA, accelerating cash flow.
    # Compare margins within the same year: gross profit and revenue from the
    # revenue's prior period, net income only when it is from that period too.
    gm0, gm1 = _div(gp, rev), _div(_get(inc, "gross_profit", rev_k), rev1)
    nm0 = _div(ni, rev)
    nm1 = _div(ni1, rev1) if ni_k == rev_k else _div(_get(inc, "net_income", rev_k), rev1)
    improv = [
        (gm0 > gm1) if not (math.isnan(gm0) or math.isnan(gm1)) else None,
        (nm0 > nm1) if not (math.isnan(nm0) or math.isnan(nm1)) else None,
        (fcf > fcf1) if not (is_financial or math.isnan(fcf) or math.isnan(fcf1)) else None,
    ]
    improv = [x for x in improv if x is not None]
    m["improver_score"] = float(np.mean(improv)) if improv else math.nan

    m.update(risk_flags(m, is_financial, price_drawdown))
    return m


def dividend_cut_risk(m: dict[str, float], is_financial: bool,
                      price_drawdown: float = math.nan) -> float:
    """Heuristic probability-like score (0-1) that the dividend gets cut.

    Inspired by the idea behind Plato's dividend-cut model (p10), built from
    signals documented to precede cuts: payout above earnings or free cash
    flow, falling earnings, high leverage, a yield far above normal and a
    sharp share-price fall. It is a ranking device, not a calibrated
    probability.
    """
    if not m.get("dividend_yield"):
        return 0.0
    z = -2.0
    payout = m.get("payout_ratio", math.nan)
    if not math.isnan(payout):
        z += 1.5 * (payout > 1.0) + 0.7 * (0.8 < payout <= 1.0)
    fcfp = m.get("fcf_payout", math.nan)
    if not is_financial and not math.isnan(fcfp):
        z += 1.2 * (fcfp > 1.0 or fcfp < 0)
    epsg = m.get("eps_growth", math.nan)
    if not math.isnan(epsg):
        z += 1.0 * (epsg < -0.10) + 0.5 * (epsg < -0.30)
    lev = m.get("leverage", math.nan)
    if not math.isnan(lev):
        z += 0.6 * (lev > 0.45)
    dy = m.get("dividend_yield", 0.0)
    z += 0.8 * (dy > 0.08) + 0.4 * (dy > 0.12)
    if not math.isnan(price_drawdown):
        z += 0.7 * (price_drawdown < -0.30)
    return float(1 / (1 + math.exp(-z)))


def risk_flags(m: dict[str, float], is_financial: bool,
               price_drawdown: float = math.nan) -> dict[str, float]:
    cut = dividend_cut_risk(m, is_financial, price_drawdown)
    dy = m.get("dividend_yield", 0.0) or 0.0
    epsg = m.get("eps_growth", math.nan)
    payout = m.get("payout_ratio", math.nan)
    # Book p11: an unusually generous yield "almost certainly reflects a
    # company with impaired growth prospects".
    trap = dy > 0.07 and (cut > 0.5 or (not math.isnan(epsg) and epsg < 0)
                          or (not math.isnan(payout) and payout > 1.0))
    # Book p15: concept stocks fail "to generate sustainable free cash flow".
    ni_neg = m.get("earnings_yield", math.nan) <= 0 if not math.isnan(m.get("earnings_yield", math.nan)) else False
    fcf_neg = m.get("fcf_yield", math.nan) <= 0 if not math.isnan(m.get("fcf_yield", math.nan)) else False
    concept = bool(ni_neg and (fcf_neg or is_financial))
    return {"dividend_cut_risk": cut, "dividend_trap": float(trap),
            "concept_stock": float(concept)}


def fetch_statements(ticker: str) -> Statements:
    import yfinance as yf

    t = yf.Ticker(ticker)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            inc, bal, cf = t.income_stmt, t.balance_sheet, t.cashflow
        except Exception:  # noqa: BLE001 - provider errors vary widely
            inc = bal = cf = None
        try:
            div = t.dividends
        except Exception:  # noqa: BLE001
            div = None
    return Statements(inc, bal, cf, div)


# Reporting currency for companies whose accounts are not in their trading
# currency (used when Yahoo's profile endpoint is unavailable).
REPORTING_CCY = {
    "BHP.AX": "USD", "RIO.AX": "USD", "S32.AX": "USD", "WDS.AX": "USD",
    "STO.AX": "USD", "CSL.AX": "USD", "FMG.AX": "USD", "QBE.AX": "USD",
    "BXB.AX": "USD", "CPU.AX": "USD", "CSC.AX": "USD", "XRO.AX": "NZD",
    "AIA.AX": "NZD", "CNU.AX": "NZD", "0700.HK": "CNY", "3606.HK": "CNY",
    "2259.HK": "USD", "FOM.TO": "CAD", "SSE.L": "GBP",
    # Yahoo carries Infosys's statements in USD (its SEC filings).
    "INFY.NS": "USD",
}


def trading_currency(ticker: str) -> str:
    suffix = ticker.rsplit(".", 1)[-1] if "." in ticker else ""
    return {"AX": "AUD", "L": "GBp", "HK": "HKD", "TO": "CAD", "V": "CAD",
            "NS": "INR", "BO": "INR",
            "NZ": "NZD"}.get(suffix, "USD")


_FX_CACHE: dict[str, float] = {}


def fx_rate(reporting: str, trading: str) -> float:
    """Units of `trading` currency per unit of `reporting` currency."""
    pence = trading == "GBp"
    trading = "GBP" if pence else trading
    if reporting == trading:
        rate = 1.0
    else:
        pair = f"{reporting}{trading}=X"
        if pair not in _FX_CACHE:
            import yfinance as yf
            hist = yf.download(pair, period="10d", progress=False, auto_adjust=True)
            close = hist["Close"]
            close = close.iloc[:, 0] if isinstance(close, pd.DataFrame) else close
            _FX_CACHE[pair] = float(close.dropna().iloc[-1])
        rate = _FX_CACHE[pair]
    return rate * (100.0 if pence else 1.0)


_PROFILE_BLOCKED = False


def reporting_currency(ticker: str) -> str:
    """Currency of the company's accounts.

    Tries Yahoo's profile endpoint once; if it is refused (it often is, with
    HTTP 401), stops asking for the rest of the run and assumes accounts are
    in the trading currency unless `REPORTING_CCY` says otherwise.
    """
    global _PROFILE_BLOCKED
    if ticker in REPORTING_CCY:
        return REPORTING_CCY[ticker]
    if not _PROFILE_BLOCKED:
        import logging
        import yfinance as yf
        log = logging.getLogger("yfinance")
        level = log.level
        log.setLevel(logging.CRITICAL)
        try:
            ccy = yf.Ticker(ticker).info.get("financialCurrency")
            if ccy:
                return ccy
            _PROFILE_BLOCKED = True
        except Exception:  # noqa: BLE001 - profile endpoint is often refused
            _PROFILE_BLOCKED = True
        finally:
            log.setLevel(level)
    tc = trading_currency(ticker)
    return "GBP" if tc == "GBp" else tc


FUNDAMENTAL_SCORES = {
    # composite: {metric: sign}; +1 means higher is better
    "value": {"earnings_yield": 1, "fcf_yield": 1, "book_to_market": 1, "ebitda_ev": 1},
    "quality": {"roe": 1, "gross_profitability": 1, "accruals": -1, "leverage": -1,
                "fscore_pct": 1, "fcf_margin": 1},
    "growth": {"revenue_growth": 1, "eps_growth": 1, "improver_score": 1},
}


def fundamental_table(tickers: list[str], prices: pd.Series, sectors: dict[str, str],
                      drawdowns: pd.Series | None = None) -> pd.DataFrame:
    """Fetch statements for each ticker and score value, quality and growth.

    Composite scores are cross-sectional percentile ranks (0-1) averaged over
    whichever metrics exist for that company, so banks are scored on the
    metrics that make sense for banks.
    """
    rows = {}
    for tk in tickers:
        try:
            st = fetch_statements(tk)
            dd = float(drawdowns.get(tk, math.nan)) if drawdowns is not None else math.nan
            fx = fx_rate(reporting_currency(tk), trading_currency(tk))
            rows[tk] = compute_metrics(st, float(prices[tk]),
                                       is_financial=sectors.get(tk) == "Financials",
                                       price_drawdown=dd, fx=fx)
        except Exception as exc:  # noqa: BLE001
            warnings.warn(f"fundamentals for {tk} failed: {exc}")
    df = pd.DataFrame(rows).T
    if df.empty:
        return df
    return add_composite_scores(df)


def add_composite_scores(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for name, spec in FUNDAMENTAL_SCORES.items():
        parts = []
        for col, sign in spec.items():
            if col in df:
                parts.append((df[col].astype(float) * sign).rank(pct=True))
        df[f"{name}_score"] = pd.concat(parts, axis=1).mean(axis=1) if parts else np.nan
    return df
