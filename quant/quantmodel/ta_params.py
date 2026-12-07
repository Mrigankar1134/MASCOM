"""Frozen, pre-registered parameters for the technical-analysis layer.

Every number either comes from the NSE NCFM *Technical Analysis Module*
(page given) or is a default chosen *before* any study was run (marked
"pre-registered"). Nothing here may be tuned on results: change a value and
the parameter hash printed in every study report changes with it, so a tuned
result can always be told apart from a registered one.
See docs/TA_PREREG.md.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class TAParams:
    # --- Candles (Ch.2) -------------------------------------------------------
    shadow_body_ratio: float = 2.0      # p21-25: shadow >= 2x body
    small_shadow: float = 0.10          # pre-registered: shadow <= 10% of range
    small_body: float = 0.30            # pre-registered: body <= 30% of range
    long_body_mult: float = 1.5         # pre-registered: body >= 1.5x prior 20-day mean body
    long_body_window: int = 20          # pre-registered
    candle_trend_lag: int = 10          # pre-registered; book's minor trend is 6-15 days (p29)
    candle_ctx_z: float = 0.5           # pre-registered: trend = 10-day move beyond 0.5 sigma
    doji_body: float = 0.05             # pre-registered; book: open = close "within a few ticks" (p41)
    doji_rare_share: float = 0.10       # pre-registered; book: doji matter only where rare (p41)
    doji_rare_window: int = 60          # pre-registered

    # --- Support / resistance, patterns, gaps (Ch.3) ---------------------------
    swing_atr_k: float = 2.0            # pre-registered zigzag: theta = max(swing_min, k*ATR/C)
    swing_min: float = 0.05
    major_atr_k: float = 4.0            # pre-registered major-scale zigzag
    major_min: float = 0.10
    zone_halfwidth_atr: float = 0.5     # pre-registered; book: S/R are zones (p50)
    zone_halfwidth_min: float = 0.01
    zone_min_pivots: int = 2            # pre-registered: a zone needs at least two pivots
    zone_lookback: int = 252            # pre-registered; book: one-year memory (p52)
    breakout_channel: int = 63          # pre-registered
    breakout_wait: int = 10             # pre-registered: days allowed to validate a break
    refractory: int = 21                # pre-registered: repeat of a kind in a stock ignored within 21 days
    valid_break_pct: float = 0.03       # p66: 3% price filter
    valid_break_days: int = 3           # p66: 3-day time filter
    double_peak_tol: float = 0.03       # p64, 67: peaks within 3%
    double_min_depth: float = 0.10      # p64-65: trough at least 10% (norm 10-20%)
    double_min_sep: int = 21            # p64-65: at least a month apart
    hs_shoulder_tol: float = 0.10       # pre-registered: shoulders within 10% of the head's price
    pattern_break_window: int = 42      # pre-registered: neckline/trough break within 42 days
    pattern_trend_lookback: int = 126   # pre-registered: prior-trend check
    rounded_window: int = 126           # pre-registered proxy (book gives no rule)
    rounded_r2: float = 0.6             # pre-registered
    divergence_min_sep: int = 10        # pre-registered
    divergence_max_sep: int = 60        # pre-registered
    divergence_equal_tol: float = 0.01  # pre-registered "equal low"
    island_max_len: int = 10            # pre-registered
    gap_extended_atr: float = 3.0       # pre-registered: exhaustion needs C - SMA20 > 3 ATR
    gap_base_pctile: float = 0.20       # pre-registered: breakaway base = 20d range/ATR in own lowest 20% (1y)
    gap_runaway_sigma: float = 1.5      # pre-registered: runaway needs a 20d move beyond 1.5 sigma
    gap_strength_cap: float = 5.0       # pre-registered caps for the gap feature
    rel_volume_cap: float = 3.0
    gap_min_atr: float = 0.5            # pre-registered gap size floor
    exhaustion_vol_mult: float = 2.0    # p74: about 2x normal volume

    # --- Volume ----------------------------------------------------------------
    vol_baseline: int = 50              # pre-registered: median of prior 50 days
    vol_expansion: float = 1.5          # pre-registered "heavy volume"
    updown_window: int = 63             # pre-registered (Dow principle 5, p132)
    vol_trend_fast: int = 21            # pre-registered (wave 5 on lower volume, p136)
    vol_trend_slow: int = 126
    distribution_window: int = 25       # pre-registered (distribution days, p75)
    climax_vol_mult: float = 3.0        # pre-registered ("big volume kills moves", p163)
    climax_window: int = 63             # pre-registered volume and sigma window
    climax_sigma: float = 2.0           # pre-registered move size
    dip_atr: float = 2.0                # pre-registered first-dip size, in ATR at t-6
    dip_days: int = 5
    dip_streak: int = 63                # days above the 50-day average before the dip
    dip_gap: int = 63                   # only the first dip in 63 days
    elliott_window: int = 63            # pre-registered: days for a proxy to trigger
    feature_warmup: int = 252

    # --- Indicators (Ch.4) -----------------------------------------------------
    ma_lengths: tuple[int, ...] = (21, 50, 89, 150, 200)   # p85, 87
    rsi_n: int = 14                     # p89
    rsi_overbought: float = 70.0        # p90
    rsi_oversold: float = 30.0          # p90
    rsi_range_window: int = 126         # pre-registered (RSI range shift, p99-102)
    stoch_n: int = 14                   # p93
    stoch_d: int = 3                    # p93
    stoch_hi: float = 80.0              # p94
    stoch_lo: float = 20.0              # p94
    adx_n: int = 14                     # p102 names ADX; Wilder 14 is standard (not in book)
    adx_trend: float = 30.0             # p102: "above 30 and rising"
    macd_fast: int = 12                 # p103
    macd_slow: int = 26                 # p103
    macd_signal: int = 9                # p103
    mfi_n: int = 14                     # pre-registered; book gives zones only
    mfi_hi: float = 80.0                # p107
    mfi_lo: float = 20.0                # p107
    bb_n: int = 20                      # p109
    bb_k: float = 2.0                   # p109
    bb_pctile_window: int = 252         # pre-registered (squeeze percentile)
    atr_n: int = 14                     # pre-registered (Wilder)
    elder_ema: int = 13                 # Elder's value; book names the system only (p124)
    correction_pct: float = 0.10        # p116: correction is a decline of at least 10%

    # --- Dow / Elliott / Fibonacci (Ch.6) ------------------------------------
    fib_levels: tuple[float, ...] = (0.236, 0.382, 0.5, 0.618)          # p147
    fib_multiples: tuple[float, ...] = (1.618, 2.618, 4.23)              # p148
    placebo_levels: tuple[float, ...] = (0.30, 0.45, 0.55, 0.70)         # pre-registered placebo
    wave2_retr_range: tuple[float, float] = (0.382, 0.618)               # p148 Fibonacci levels
    pullback_retr_range: tuple[float, float] = (0.236, 0.618)            # p148, 150

    # --- Risk (Ch.7) -----------------------------------------------------------
    reward_risk_min: float = 1.5        # p150, 161
    max_loss_per_trade: float = 0.02    # p162: "2 to 5%"; 2% registered, 5% sensitivity
    sector_limit: float = 0.10          # p162: sensitivity only

    # --- Event encoding -------------------------------------------------------
    tau_fast: float = 5.0               # pre-registered decay: candles, oscillators
    tau_mid: float = 10.0               # breakouts, gaps, divergences, Elliott proxies
    tau_slow: float = 21.0              # chart patterns
    age_fast: int = 21
    age_mid: int = 42
    age_slow: int = 63

    def hash(self) -> str:
        blob = json.dumps(asdict(self), sort_keys=True, default=list)
        return hashlib.sha1(blob.encode()).hexdigest()[:12]


P = TAParams()
