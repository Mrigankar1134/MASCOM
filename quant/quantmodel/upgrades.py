"""Model upgrades, tested one at a time (docs/UPGRADES.md).

    python -m quantmodel upgrade-run --horizon 3m      # walk-forward for every variant (slow; run on the server)
    python -m quantmodel upgrade-report                # compare the variants

Variants (each adds one change to the one before, except v4 and v5, which branch from v3):

    v0  74 large caps, Ridge, target = beat NIFTY            (the current 3-month engine)
    v1  183 liquid stocks (breadth)
    v2  + target = sector-neutral, volatility-scaled residual return
    v3  + features neutralised for size and beta (size and beta removed)
    v4  v3 with one feature group pruned (3m: momentum; 1m: volatility), as requested;
        judged on 2014-2019, which did not inform that choice
    v5  v3 + NSE delivery % and futures positioning (data from 2016)
    v6  v3 + 12 formulaic price-volume alphas (Kakushadze 2016; `alphas.py`)
    v7  v3 features, LightGBM with a Huber loss on the same target
    v8  v3 features, LightGBM LambdaRank (rank stocks within each date)
    v9  rank blend of v3 (Ridge) and v7 (LightGBM): two loosely correlated model families
    v10 v3 + stock-specific macro tailwinds (copper, crude, gold, USD/INR, US 10y; `macro.py`)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import forecast as F
from .audit import GROUPS, selection
from .forecast_cli import OUT as FC_OUT, VERSION, _hash, _with_labels, load_daily
from .universes import get_universe

OUT = FC_OUT.parent / "upgrades"
PRUNE = {"3m": "Momentum and trend", "1m": "Volatility and risk"}
VARIANTS = ["v0", "v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10"]
MODELS = {
    "ridge": lambda: F.LinearHorizonModel(),
    "resid": lambda: F.ResidualRidgeModel(),
    "lgbm_huber": lambda: F.LGBMResidModel("huber"),
    "lgbm_rank": lambda: F.LGBMResidModel("lambdarank"),
    "blend": lambda: F.RankBlendModel([F.ResidualRidgeModel, lambda: F.LGBMResidModel("huber")]),
}


def _log(m: str) -> None:
    print(f"[upgrades] {m}", file=sys.stderr, flush=True)


def _spec(v: str, key: str) -> dict:
    model = {"v0": "ridge", "v1": "ridge", "v7": "lgbm_huber", "v8": "lgbm_rank", "v9": "blend"}.get(v, "resid")
    s = {"universe": "india" if v == "v0" else "india_wide", "model": model,
         "neutral": v not in ("v0", "v1", "v2"), "prune": PRUNE.get(key) if v == "v4" else None,
         "nse": v == "v5", "alphas": v == "v6", "macro": v == "v10"}
    return s


def _panel(universe: str, key: str, nse: bool, start: str = "2006-01-01", alphas: bool = False,
           macro: bool = False):
    data, bc, bo, uni = load_daily(universe, start)
    feats = F.daily_features(data, bc)
    names = list(F.DAILY_FEATURES)
    if macro:
        from .macro import MACRO_FEATURES, tailwinds
        feats.update(tailwinds(data.close, dict(uni.sectors)))
        names += MACRO_FEATURES
    if alphas:
        from .alphas import ALPHA_FEATURES, formulaic_alphas
        feats.update(formulaic_alphas(data))
        names += ALPHA_FEATURES
    if nse:
        from .nsedata import NSE_FEATURES, nse_features, panels
        feats.update(nse_features(data.close, panels(list(data.close.columns))))
        names += NSE_FEATURES
    steps = data.close.index
    base = F.long_panel(feats, F.RAW_DAILY, steps)
    hz = F.HORIZONS[key]
    fwd, ex = F.daily_labels(data, bc, bo, hz)
    panel = _with_labels(base, fwd, ex)
    tgt = F.sector_resid_target(fwd, data.close, dict(uni.sectors), hz.h)
    sec = pd.Series({t: uni.sectors.get(t, "Other") for t in fwd.columns})
    secmed = fwd.T.groupby(sec).transform("median").T
    st = lambda df: df.stack(future_stack=True).reindex(panel.index).to_numpy()  # noqa: E731
    panel = panel.assign(target=st(tgt), secrel=st(fwd - secmed))
    return panel, steps, names, data, uni


def run(key: str, variants: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    hz = F.HORIZONS[key]
    cache = {}
    for v in variants:
        sp = _spec(v, key)
        ck = (sp["universe"], sp["nse"], sp["alphas"], sp["macro"])
        if ck not in cache:
            cache = {ck: _panel(sp["universe"], key, sp["nse"], alphas=sp["alphas"], macro=sp["macro"])}
        panel, steps, names, data, uni = cache[ck]
        feats = list(names)
        p = panel
        if sp["neutral"]:
            p, feats = F.neutralize(panel, feats)
        if sp["prune"]:
            feats = [f for f in feats if f not in GROUPS[sp["prune"]]]
        factory = MODELS[sp["model"]]
        snap = _hash(data.close.tail(500))
        _log(f"{key} {v}: {sp} ({len(feats)} features)")
        oos = F.run_walk_forward(p, steps, hz, feats, model_factory=factory,
                                 checkpoint=OUT / f"ckpt_{key}_{v}_{VERSION}_{snap}.pkl")
        dv = np.log((data.close * data.volume).rolling(63, min_periods=40).mean())
        oos["log_tv"] = dv.stack(future_stack=True).reindex(oos.index).to_numpy()
        oos.to_pickle(OUT / f"oos_{key}_{v}.pkl")
        _log(f"{key} {v}: {len(oos):,} predictions")


def _size_neutral(o: pd.DataFrame) -> pd.DataFrame:
    def f(g):
        r = g["p_beat_raw"].rank(pct=True).to_numpy()
        z = g["log_tv"].rank(pct=True).to_numpy()
        ok = np.isfinite(r) & np.isfinite(z)
        if ok.sum() > 10:
            b = np.polyfit(z[ok], r[ok], 1)
            r = r - (b[0] * np.nan_to_num(z, nan=0.5) + b[1])
        return pd.Series(r, index=g.index)
    return o.assign(p_beat_raw=o.groupby(level=0, group_keys=False).apply(f))


def _row(o: pd.DataFrame, hz, cost: float) -> dict:
    m = selection(o, hz, cost)
    if not m:
        return {}
    tgt = selection(o.dropna(subset=["target"]), hz, cost, excess="target") if "target" in o else {}
    sec = selection(o.dropna(subset=["secrel"]), hz, cost, excess="secrel") if "secrel" in o else {}
    sn = selection(_size_neutral(o), hz, cost)
    size = o.groupby(level=0).apply(lambda g: g["p_beat_raw"].rank().corr(g["log_tv"].rank())).mean()
    return {"dates": m["dates"], "IC vs NIFTY excess": m["ic"], "IC t": m["ic_t"],
            "IC vs target": tgt.get("ic", np.nan),
            "top fifth vs avg": m["top_vs_avg"], "t": m["top_vs_avg_t"], "net of costs": m["top_vs_avg"] - cost,
            "top fifth vs own sector": sec.get("top_vs_avg", np.nan),
            "size exposure": size, "size-neutral vs avg": sn["top_vs_avg"], "size-neutral t": sn["top_vs_avg_t"]}


def report(keys=("3m", "1m")) -> str:
    L = ["# Model upgrades, tested one at a time", "",
         "Every number is out of sample (walk-forward, purged). 'Top fifth vs avg' = the top fifth of stocks by "
         "the model's score minus the average stock, per horizon; 'net' subtracts a 0.40% round trip. "
         "'Size exposure' = rank correlation of the score with traded value (negative = favours smaller stocks). "
         "'Size-neutral' removes that exposure from the score first.", ""]
    for key in keys:
        hz = F.HORIZONS[key]
        cost = 0.004
        oos = {v: pd.read_pickle(OUT / f"oos_{key}_{v}.pkl") for v in VARIANTS if (OUT / f"oos_{key}_{v}.pkl").exists()}
        if not oos:
            continue
        for win, a, b in (("All out-of-sample dates", "1900", "2100"), ("2014-2019 (before the pruning evidence)", "2014", "2019-12-31"),
                          ("2017 onward (the NSE data period: compare v5 with v3 here)", "2017", "2100"),
                          ("2020 onward", "2020", "2100"), ("2023 onward (the weak recent years)", "2023", "2100")):
            rows = []
            for v, o in oos.items():
                d = o.index.get_level_values(0)
                w = o[(d >= pd.Timestamp(a)) & (d <= pd.Timestamp(b))]
                if len(w) == 0:
                    continue
                r = _row(w, hz, cost)
                if r:
                    rows.append({"variant": v, **r})
            if not rows:
                continue
            L += [f"## {hz.label}: {win}", "",
                  "| Variant | Dates | IC vs NIFTY excess (t) | IC vs target | Top fifth vs avg (t) | Net of costs | "
                  "vs own sector | Size exposure | Size-neutral vs avg (t) |", "|---|---|---|---|---|---|---|---|---|"]
            for r in rows:
                L.append(f"| {r['variant']} | {r['dates']} | {r['IC vs NIFTY excess']:+.3f} ({r['IC t']:.1f}) | "
                         f"{r['IC vs target']:+.3f} | {r['top fifth vs avg']:+.2%} ({r['t']:.1f}) | "
                         f"{r['net of costs']:+.2%} | {r['top fifth vs own sector']:+.2%} | {r['size exposure']:+.2f} | "
                         f"{r['size-neutral vs avg']:+.2%} ({r['size-neutral t']:.1f}) |")
            L.append("")
    L += ["v0: 74 stocks, Ridge (current). v1: 183 stocks. v2: + sector-neutral volatility-scaled target. "
          "v3: + size/beta-neutral features. v4: v3 with one group pruned (3m momentum, 1m volatility). "
          "v5: v3 + NSE delivery and F&O features (available from 2016). v6: v3 + 12 formulaic alphas. "
          "v7: LightGBM (Huber). v8: LightGBM LambdaRank. v9: rank blend of v3 Ridge and v7 LightGBM. "
          "v10: v3 + macro tailwinds."]
    return "\n".join(L)


def cmd_run(args) -> None:
    run(args.horizon, args.variants.split(",") if args.variants else VARIANTS)


def cmd_report(args) -> None:
    text = report()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.md").write_text(text)
    print(text)


def add_commands(sub) -> None:
    r = sub.add_parser("upgrade-run", help="walk-forward for each model-upgrade variant (slow)")
    r.add_argument("--horizon", default="3m", choices=["1m", "3m", "6m"])
    r.add_argument("--variants", default=None)
    r.set_defaults(func=cmd_run)
    p = sub.add_parser("upgrade-report", help="compare the model-upgrade variants")
    p.set_defaults(func=cmd_report)


del Path, get_universe
