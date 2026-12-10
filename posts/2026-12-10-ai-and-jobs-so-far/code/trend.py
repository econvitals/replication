"""Trend gaps for the 542 detailed industries (port of gaps.py, group_placebo.py and cycle.py).

The trend: OLS of log employment (not seasonally adjusted) on a constant, a linear time trend and 11 calendar-month
dummies, fit to a 60-month window. An industry's gap is the average log gap over three months, and the gap
'relative to total private' is (1 + g) / (1 + g_total) - 1, with g_total from the same fit to total private jobs.
"""
import numpy as np
import pandas as pd

import frozen

F = frozen.load()
NSA = F["nsa"]
LEAF = F["leaf"]
AGG = frozen.AGG
LAST = frozen.LAST
LOG = np.log(NSA)
DATES = NSA.index
POS = {d: i for i, d in enumerate(DATES)}
IND = F["ind"]
TOK = IND.naics_code.map(frozen.tok).astype(str)
EXP = F["exp"]
PEAKS = [pd.Timestamp(d) for d in ("1990-07-01", "2001-03-01", "2007-12-01", "2020-02-01")]   # NBER business-cycle peaks


def design(idx):
    t = np.asarray(idx, dtype=float)
    months = DATES[list(idx)].month
    return np.column_stack([np.ones_like(t), t] + [(months == m).astype(float) for m in range(2, 13)])


def gap(fit_end, fit_len=60, horizon=82, avg=3, cols=None, ref_start=None):
    """Percent gap from trend for each industry, averaged (in logs) over the `avg` months ending fit_end + horizon.
    With ref_start, the change in the log gap from the window ending ref_start (still percent). Industries with a
    missing month in the fit or target windows are dropped."""
    cols = cols or LEAF
    e = POS[pd.Timestamp(fit_end)]
    s = e - fit_len + 1
    tgt = e + horizon
    if s < 0 or tgt >= len(DATES):
        return None
    Y = LOG[cols].iloc[s:e + 1]
    ok = Y.notna().all() & LOG[cols].iloc[tgt - avg + 1:tgt + 1].notna().all()
    if ref_start is not None:
        r = POS[pd.Timestamp(ref_start)]
        ok &= LOG[cols].iloc[r - avg + 1:r + 1].notna().all()
    c = [k for k in cols if ok[k]]
    B, *_ = np.linalg.lstsq(design(range(s, e + 1)), Y[c].values, rcond=None)

    def g_at(end):
        pred = design(range(end - avg + 1, end + 1)) @ B
        return (LOG[c].iloc[end - avg + 1:end + 1].values - pred).mean(axis=0)

    g = g_at(tgt)
    if ref_start is not None:
        g = g - g_at(POS[pd.Timestamp(ref_start)])
    return pd.Series(100 * (np.exp(g) - 1), index=c)


def relative(fit_end, fit_len, horizon, ref_start=None):
    """Each industry's gap relative to total private's, percent; and total private's own gap."""
    g = gap(fit_end, fit_len, horizon, ref_start=ref_start)
    a = gap(fit_end, fit_len, horizon, cols=[AGG], ref_start=ref_start).iloc[0]
    return 100 * ((1 + g / 100) / (1 + a / 100) - 1), a


def weights(at):
    """Employment (thousands, NSA, 12-month average ending `at`) for each leaf."""
    e = POS[pd.Timestamp(at)]
    return NSA[LEAF].iloc[e - 11:e + 1].mean()


def group_avg(rel_pct, members, w):
    """Employment-weighted average of log gaps, turned back to percent."""
    k = [c for c in members if c in rel_pct.index]
    return float(100 * np.expm1((np.log1p(rel_pct[k] / 100) * w[k]).sum() / w[k].sum()))


# ---- the exposure groups (group_placebo.GROUPS and r9_new_charts.py)
def _top(col, q):
    return EXP.index[EXP[col] >= EXP[col].quantile(q)].tolist()


GPT55 = _top("gpt_beta", 0.9)                                            # heavily AI exposed: top 10 percent, GPT measure
FELTEN = _top("lm_aiie", 0.9)                                            # top 10 percent, Felten-Raj-Seamans LM AIIE
GOLDMAN = [c for c in LEAF if TOK[c].startswith(("56142", "5132", "54161", "5418"))]
TOP5 = list(EXP["gpt_beta"].sort_values(ascending=False).index[:5])     # extremely AI exposed
TECH = [c for c in GPT55 if TOK[c].startswith(frozen.TECH_PREFIX)]       # computers and software (9)
REST = [c for c in GPT55 if c not in TECH]                               # all other heavily exposed (46)
GROUPS = [("Heavily AI exposed (55)", "g55", GPT55), ("Extremely AI exposed (top 5)", "top5", TOP5),
          ("Heavily AI exposed, Felten (58)", "felten", FELTEN), ("Goldman Sachs’s 14 industries", "goldman", GOLDMAN),
          ("Heavily AI exposed: computers, software (9)", "tech", TECH), ("Heavily AI exposed: all other (46)", "rest", REST)]


def sector(t):
    """Figure 2's sectors for the heavily AI exposed industries."""
    for pre, lab in ((frozen.TECH_PREFIX, "Computer and software"), (("521", "522", "523"), "Banking, credit and investment"),
                     (("524",), "Insurance"), (("5412",), "Accounting, tax and payroll"),
                     (("561",), "Office support and call centers"), (("5131", "5161", "5162"), "Publishing and media")):
        if t.startswith(pre):
            return lab
    return "Other"


# ---- trend fit to the 60 months ending at a business-cycle peak (cycle.py, method pk5)
def anchor(t, min_lag=24):
    past = [p for p in PEAKS if p <= t]
    if not past:
        return None
    p = past[-1]
    return p if POS[t] - POS[p] >= min_lag else None


def pk5(t, ref_start=None):
    """Relative gaps at date t against the trend fit to the 60 months ending at the latest peak."""
    p = anchor(pd.Timestamp(t))
    return relative(p, 60, POS[pd.Timestamp(t)] - POS[p], ref_start=ref_start)


def paths_2015_19(members_all):
    """Figure 1: monthly paths of the relative log gap (3-month average) against the March 2015-February 2020 trend."""
    s, e, last = POS[pd.Timestamp("2015-03-01")], POS[pd.Timestamp("2020-02-01")], POS[LAST]
    cols = sorted(set(members_all) | {AGG})
    B = np.linalg.lstsq(design(range(s, e + 1)), LOG[cols].iloc[s:e + 1].values, rcond=None)[0]
    g = pd.DataFrame(LOG[cols].iloc[s:last + 1].values - design(range(s, last + 1)) @ B,
                     index=DATES[s:last + 1], columns=cols).rolling(3).mean()
    return g.drop(columns=AGG).sub(g[AGG], axis=0)                       # log gaps relative to total private


# ---- rolling trend: the five years ending 81 months before each date (group_placebo.matrices, spec A)
def rolling_matrix(fit_len=60, horizon=81):
    rel, agg = {}, {}
    for e in range(POS[pd.Timestamp("1990-01-01")] + fit_len - 1, POS[LAST] - horizon + 1):
        r, a = relative(DATES[e], fit_len, horizon)
        rel[DATES[e + horizon]], agg[DATES[e + horizon]] = r, a
    return pd.DataFrame(rel).T, pd.Series(agg)


# ---- change against the pk5 trend over a window of fixed length (cycle.py, method pk5chg)
def pk5chg_matrix(lag):
    out = {}
    for t in DATES[(DATES >= "2001-01-01") & (DATES <= LAST)]:
        p = anchor(t)
        if p is None or POS[p] - 59 < POS[pd.Timestamp("1990-01-01")]:
            continue
        ref = DATES[POS[t] - lag]
        if ref < p:
            continue
        out[t] = pk5(t, ref_start=ref)[0]
    return pd.DataFrame(out).T
