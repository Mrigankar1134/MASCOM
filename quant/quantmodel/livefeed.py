"""Today's 5-minute bars from Upstox and Fyers combined.

Both brokers are asked at the same time. Upstox is the primary source (no daily
login; read-only analytics token). Fyers fills any bar Upstox is missing, and
every bar both report is cross-checked: a close that differs by more than 0.2%
is counted as a mismatch and the stock is named in the log. If either broker
fails (for example, no Fyers login today), the other is used alone and the
snapshot says so.

The check for each snapshot is appended to ``output/tracker/sources_YYYY-MM-DD.csv``.
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

TOL = 0.002


def _log(m: str) -> None:
    print(f"[feed] {m}", file=sys.stderr, flush=True)


def merge_sources(up: dict | None, fy: dict | None, tol: float = TOL) -> tuple[dict, dict]:
    """Upstox first, Fyers for the gaps; returns (bars, data-quality stats)."""
    have = lambda b: b is not None and not b["close"].empty  # noqa: E731
    if not have(up) and not have(fy):
        raise SystemExit("No bars today from Upstox or Fyers: the market is closed, or both feeds failed.")
    if not have(fy):
        return up, {"sources": "upstox only", "bars_upstox": int(up["close"].notna().sum().sum())}
    if not have(up):
        return fy, {"sources": "fyers only", "bars_fyers": int(fy["close"].notna().sum().sum())}
    idx = up["close"].index.union(fy["close"].index)
    cols = up["close"].columns.union(fy["close"].columns)
    U = {f: up[f].reindex(index=idx, columns=cols) for f in up}
    Fy = {f: fy[f].reindex(index=idx, columns=cols) for f in fy}
    gap = U["close"].isna() & Fy["close"].notna()
    out = {f: U[f].where(~gap, Fy[f]) for f in U}
    both = U["close"].notna() & Fy["close"].notna()
    diff = ((U["close"] - Fy["close"]).abs() / U["close"]).where(both)
    bad = diff > tol
    vr = (Fy["volume"] / U["volume"].replace(0, np.nan)).where(both)
    worst = bad.sum().sort_values(ascending=False)
    stats = {
        "sources": "upstox + fyers",
        "bars_upstox": int(U["close"].notna().sum().sum()),
        "bars_fyers": int(Fy["close"].notna().sum().sum()),
        "bars_both": int(both.sum().sum()),
        "filled_from_fyers": int(gap.sum().sum()),
        "close_mismatch": int(bad.sum().sum()),
        "median_close_diff": float(np.nanmedian(diff.to_numpy())) if both.any().any() else np.nan,
        "volume_ratio_fyers_to_upstox": float(np.nanmedian(vr.to_numpy())) if both.any().any() else np.nan,
        "mismatch_stocks": ",".join(t.replace(".NS", "") for t in worst[worst > 0].index[:10]),
    }
    return out, stats


def today_bars_auto(tickers: list[str], min_cover: float = 0.9) -> tuple[dict, dict]:
    """Live snapshots: Upstox alone (seconds), so the prediction is not delayed by Fyers'
    slow pacing. Fyers is asked only if Upstox fails or covers under 90% of the stocks.
    The full Upstox-vs-Fyers reconciliation runs after the close (`track-report --source combined`)."""
    from .upstox import today_bars as up_bars
    try:
        up = up_bars(tickers)
        cover = up["close"].notna().any().sum() / max(len(tickers), 1) if not up["close"].empty else 0.0
    except (Exception, SystemExit) as e:          # noqa: BLE001
        up, cover = None, 0.0
        _log(f"Upstox failed: {e}")
    if up is not None and cover >= min_cover:
        return up, {"sources": "upstox only", "bars_upstox": int(up["close"].notna().sum().sum()),
                    "notes": f"Upstox covered {cover:.0%} of stocks; Fyers cross-check runs after the close"}
    bars, stats = today_bars(tickers)
    stats["notes"] = (stats.get("notes", "") + f" | Upstox covered only {cover:.0%}: Fyers used live").strip(" |")
    return bars, stats


def today_bars(tickers: list[str]) -> tuple[dict, dict]:
    def upstox():
        from .upstox import today_bars as f
        return f(tickers)

    def fyers():
        from .fyers import today_bars as f
        return f(tickers)

    res, notes = {}, []
    with ThreadPoolExecutor(2) as ex:
        futs = {"upstox": ex.submit(upstox), "fyers": ex.submit(fyers)}
        for name, fu in futs.items():
            try:
                res[name] = fu.result()
            except (Exception, SystemExit) as e:      # noqa: BLE001 - a feed failing is reported, not fatal
                res[name] = None
                notes.append(f"{name} not used: {str(e).strip()[:160]}")
    bars, stats = merge_sources(res["upstox"], res["fyers"])
    stats["notes"] = " | ".join(notes)
    return bars, stats


def describe(stats: dict) -> str:
    if stats.get("sources") != "upstox + fyers":
        return f"Data: {stats.get('sources')}. {stats.get('notes', '')}".strip()
    return (f"Data: Upstox + Fyers. {stats['bars_both']:,} bars cross-checked, {stats['close_mismatch']} closes differ "
            f"by more than {TOL:.1%} (median difference {stats['median_close_diff']:.3%}); "
            f"{stats['filled_from_fyers']} bars missing from Upstox filled from Fyers."
            + (f" Mismatches in: {stats['mismatch_stocks']}." if stats["mismatch_stocks"] else ""))
