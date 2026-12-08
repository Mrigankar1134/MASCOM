"""Event studies measured from the first trade the system could actually make.

`plan` runs at 20:15 IST on weekdays. An event published at time p is first seen by the first run
at or after p; the earliest trade is the next session's open. Returns are measured from that open
(open-to-close windows), against the equal-weight average of all other stocks over the same
window. The move between the last close before publication and that open is reported separately as
'already gone': no rule in `plan` could have avoided it.

Left tail as well as the mean: rare events (contract cancellations, regulatory hits) can leave a
noisy mean but still mark the blow-ups. Each event window is compared with the same windows of all
other stocks on those dates (a matched control): 10th percentile and share worse than -5%.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PLAN_TIME = 20 * 60 + 15


def action_day(pub: pd.Timestamp, sessions: pd.DatetimeIndex) -> pd.Timestamp | None:
    d = pub.normalize()
    run = d if (pub.hour * 60 + pub.minute <= PLAN_TIME and d.weekday() < 5) else d + pd.offsets.BDay(1)
    while run.weekday() >= 5:
        run += pd.offsets.BDay(1)
    later = sessions[sessions > run]
    return later[0] if len(later) else None


def study(events: pd.DataFrame, data, horizons=(1, 5, 15)) -> dict:
    """events: columns ticker, published (timestamp). Returns a dict of DataFrames."""
    c, o = data.close, data.open if data.open is not None else data.close.shift(1)
    idx = c.index
    pos = pd.Series(np.arange(len(idx)), index=idx)
    rows, ctrl = [], {h: [] for h in horizons}
    for t, pub in zip(events["ticker"], pd.to_datetime(events["published"])):
        if t not in c.columns:
            continue
        a = action_day(pub, idx)
        if a is None:
            continue
        ia = int(pos[a])
        mins = pub.hour * 60 + pub.minute
        d = pub.normalize()
        # last close before the news: the previous session if published by 15:30, else that day's
        prior = idx[idx < d] if (mins <= 15 * 60 + 30 and d.weekday() < 5) else idx[idx <= d]
        prev_close_day = prior[-1] if len(prior) else None
        rec = {"ticker": t, "published": pub, "action_day": a}
        if prev_close_day is not None:
            gone = o.at[a, t] / c.at[prev_close_day, t] - 1
            gone_ew = (o.loc[a] / c.loc[prev_close_day] - 1).drop(t).mean()
            rec["already_gone"] = gone - gone_ew
        for h in horizons:
            ie = ia + h - 1
            if ie >= len(idx):
                continue
            stock = c.iloc[ie][t] / o.iloc[ia][t] - 1
            allr = (c.iloc[ie] / o.iloc[ia] - 1)
            ew = allr.drop(t).mean()
            rec[f"r{h}"] = stock - ew
            ctrl[h].extend((allr.drop(t) - ew).dropna().tolist())
        rows.append(rec)
    ev = pd.DataFrame(rows)
    summ = []
    for h in horizons:
        col = f"r{h}"
        if col not in ev or ev[col].notna().sum() < 3:
            continue
        x = ev[col].dropna().to_numpy()
        cx = np.array(ctrl[h])
        summ.append({"days from first possible trade": h, "events": len(x), "mean vs others": x.mean(),
                     "t": x.mean() / x.std(ddof=1) * np.sqrt(len(x)), "10th pct": np.percentile(x, 10),
                     "control 10th pct": np.percentile(cx, 10) if len(cx) else np.nan,
                     "share < -5%": (x < -0.05).mean(), "control share < -5%": (cx < -0.05).mean() if len(cx) else np.nan})
    gone = ev["already_gone"].dropna() if "already_gone" in ev else pd.Series(dtype=float)
    return {"events": ev, "summary": pd.DataFrame(summ),
            "already_gone": (gone.mean(), gone.mean() / gone.std(ddof=1) * np.sqrt(len(gone)) if len(gone) > 2 else np.nan,
                             len(gone))}


def render(title: str, res: dict, sector_of: dict | None = None) -> list[str]:
    s = res["summary"]
    g = res["already_gone"]
    L = [f"## {title}", ""]
    if s.empty:
        return L + ["Too few events.", ""]
    L += [f"Already gone before the first possible trade: {g[0]:+.2%} (t {g[1]:.1f}, {g[2]} events).", "",
          s.to_markdown(index=False, floatfmt=".4f"), ""]
    if sector_of:
        ev = res["events"].assign(sector=lambda x: x["ticker"].map(sector_of).fillna("Other"))
        col = "r5" if "r5" in ev else s.columns[0]
        by = ev.groupby("sector")[col].agg(["count", "mean"]).sort_values("count", ascending=False)
        L += ["By sector (5 days from the first possible trade):", "", by.to_markdown(floatfmt=".4f"), ""]
    return L
