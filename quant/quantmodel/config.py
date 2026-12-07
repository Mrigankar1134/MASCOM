"""Run-time configuration. Every number here is a modelling choice, documented
in docs/METHODOLOGY.md, and can be overridden from the command line."""

from __future__ import annotations

from dataclasses import dataclass, asdict


TRADING_DAYS = 252


@dataclass
class Config:
    # Prediction target: forward return over `horizon` trading days (~1 month).
    horizon: int = 21

    # Portfolio construction (book: "diversification is the only free lunch").
    top_n: int = 12
    max_weight: float = 0.12
    sector_cap: float = 0.30

    # Frictions. 10 bps per unit of turnover is a reasonable large-cap figure.
    cost_bps: float = 10.0

    # Risk management (book: "be honest about drawdowns").
    vol_target: float | None = 0.15
    use_regime: bool = True
    min_exposure: float = 0.4

    # Walk-forward machine learning.
    train_years: float = 8.0
    min_train_years: float = 3.0
    retrain_every: int = 3          # months between refits
    sample_every: int = 5           # training rows every 5 trading days
    embargo: int = 5                # extra gap after the purge, in days

    # Blend of the ML forecast with the transparent book-rules score.
    ml_weight: float = 0.5
    gbm_max_iter: int = 150         # boosting rounds per model

    seed: int = 7

    def to_dict(self) -> dict:
        return asdict(self)
