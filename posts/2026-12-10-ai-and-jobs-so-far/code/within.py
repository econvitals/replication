"""More versus less AI exposed industries within the same sector (port of within_sector.py).

More / less exposed = the top / bottom 10 (or 25) percent of the 542 industries on the GPT measure. Sectors = the 14 BLS
private supersectors. Outcome: the change in each industry's gap from the pk5 trend (fit to the five years before the
latest business-cycle peak), relative to total private, from November 2022 to August-October 2026 (three-month averages).
The within-sector gap is the sector-employment-weighted mean of (more exposed - less exposed) over sectors that have
both groups. 'As usual' compares it with the same gap, over a window of the same length, at every date before 2020.
"""
import numpy as np
import pandas as pd

import trend as T

SECTORS = ["10", "20", "31", "32", "41", "42", "43", "44", "50", "55", "60", "65", "70", "80"]


def classify(q):
    W = T.weights(T.LAST)[T.LEAF]
    x = T.EXP["gpt_beta"] + 1e-9 * W / W.max()                 # break ties by employment
    rk = x.rank(pct=True, ascending=False)
    return pd.Series(np.where(rk <= q, "high", np.where(rk > 1 - q, "low", None)), index=x.index)


def pooled(v, cls, W, ss):
    rows = []
    for s in SECTORS:
        k = [c for c in T.LEAF if ss[c] == s]
        hi = [c for c in k if cls[c] == "high" and pd.notna(v.get(c))]
        lo = [c for c in k if cls[c] == "low" and pd.notna(v.get(c))]
        if hi and lo:
            wm = lambda m: float(100 * np.expm1((np.log1p(v[m] / 100) * W[m]).sum() / W[m].sum()))
            rows.append((wm(hi) - wm(lo), float(W[k].sum())))
    if not rows:
        return np.nan
    d = np.array(rows)
    return float((d[:, 0] * d[:, 1]).sum() / d[:, 1].sum())


def numbers(lag):
    W = T.weights(T.LAST)[T.LEAF]
    ss = pd.Series({c: c[:2] for c in T.LEAF})
    Cg = T.pk5chg_matrix(lag)
    out = {"within_window_months": lag}
    for q, key in ((0.10, "10"), (0.25, "25")):
        cls = classify(q)
        ser = pd.Series({d: pooled(Cg.loc[d], cls, W, ss) for d in Cg.index if Cg.loc[d].notna().sum() > 500})
        pre = ser[ser.index < "2020-01-01"].dropna()
        out[f"within{key}_gap_now"] = round(float(ser.iloc[-1]), 4)
        out[f"within{key}_pre2020_share_as_low"] = round(float(100 * (pre <= ser.iloc[-1]).mean()), 4)
        out[f"within{key}_pre2020_median"] = round(float(pre.median()), 4)
    return out
