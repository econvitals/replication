"""The older (SIC-based) CES industries, 1972-2003: rolling booms and busts, the 1988 and 1997 cycle counts, and the
SIC half of the dispersion series (ports of sic_placebo.py, sic_cycle.py and dispersion.py)."""
import numpy as np
import pandas as pd

import frozen

F = frozen.load()
S = F["sic"][F["sic_codes"]]                          # 277 private SIC industries with data from January 1972, NSA
AGG = F["sic"][frozen.SIC_AGG].rename("AGG")          # SIC total private, NSA (EEU00500001)


def _design(dates, idx):
    t = np.asarray(idx, float)
    m = dates[list(idx)].month
    return np.column_stack([np.ones_like(t), t] + [(m == k).astype(float) for k in range(2, 13)])


def _rel_at(L, dates, e, tg):
    """Relative gaps (percent) at target position tg against the trend fit to the 60 months ending at position e."""
    s = e - 59
    Y = L.iloc[s:e + 1]
    ok = Y.notna().all() & L.iloc[tg - 2:tg + 1].notna().all()
    c = list(ok.index[ok])
    B = np.linalg.lstsq(_design(dates, range(s, e + 1)), Y[c].values, rcond=None)[0]
    g = pd.Series((L[c].iloc[tg - 2:tg + 1].values - _design(dates, range(tg - 2, tg + 1)) @ B).mean(axis=0), index=c)
    return 100 * (np.exp(g.drop("AGG") - g["AGG"]) - 1), float(100 * np.expm1(g["AGG"]))


def rolling_shares(th=25):
    """Share of the SIC industries at least `th` percent above / below a trend fit to the five years ending 81
    months earlier, relative to SIC total private; targets 1983-2003 (the last full SIC month is March 2003)."""
    L = np.log(S.join(AGG))
    dates = L.index
    rows = []
    for e in range(59, len(dates) - 81):
        rel, _ = _rel_at(L, dates, e, e + 81)
        rows.append({"target": dates[e + 81], "n": len(rel), "below": 100 * (rel <= -th).mean(), "above": 100 * (rel >= th).mean()})
    df = pd.DataFrame(rows).set_index("target")
    return df[df.index < "2003-04-01"]


def scaled_rolling(nai_rel, th=25):
    """Scale the SIC shares to the 542 NAICS industries using the two classifications' overlap (2001-03):
    NAICS-equivalent share = SIC share x mean NAICS share / mean SIC share over the overlapping months."""
    sic = rolling_shares(th)
    out = pd.DataFrame(index=sic.index)
    ratio = {}
    for side, op in (("below", lambda x: x <= -th), ("above", lambda x: x >= th)):
        nai = 100 * op(nai_rel).sum(1) / nai_rel.notna().sum(1)
        ovl = sic[side].to_frame("sic").join(nai.rename("nai"), how="inner")
        ratio[side] = float(ovl.nai.mean() / ovl.sic.mean())
        out[side] = sic[side] * ratio[side] * frozen.N_LEAF / 100            # NAICS-equivalent count out of 542
        out[f"{side}_share_sic"] = sic[side]
    return out, ratio, len(ovl), ovl.index.min(), ovl.index.max()


def cycle_counts(ratio, th=25):
    """Booms and busts 80 months after the July 1981 and July 1990 peaks (March 1988, March 1997), trend fit to the 60
    months ending at the peak, scaled to the 542 with the overlap ratios."""
    L = np.log(S.join(AGG)).loc["1972-01-01":"2003-03-01"]
    dates = L.index
    pos = {d: i for i, d in enumerate(dates)}
    out = {}
    for peak, tgt in (("1981-07-01", "1988-03-01"), ("1990-07-01", "1997-03-01")):
        rel, agg = _rel_at(L, dates, pos[pd.Timestamp(peak)], pos[pd.Timestamp(tgt)])
        sb, sa = 100 * (rel <= -th).mean(), 100 * (rel >= th).mean()
        out[tgt] = {"n": len(rel), "agg_gap": agg, "busts_raw": int((rel <= -th).sum()), "booms_raw": int((rel >= th).sum()),
                    "busts": round(sb * ratio["below"] * frozen.N_LEAF / 100), "booms": round(sa * ratio["above"] * frozen.N_LEAF / 100),
                    "months_after_peak": pos[pd.Timestamp(tgt)] - pos[pd.Timestamp(peak)]}
    return out


def sigma(E, h=12):
    """Employment-weighted standard deviation of h-month log growth across industries, percentage points (weights =
    employment h months earlier)."""
    E = E.astype(float)
    El = E.shift(h)
    g = np.log(E) - np.log(El)
    ok = g.notna() & El.notna()
    w = El.where(ok)
    w = w.div(w.sum(axis=1), axis=0)
    g = g.where(ok)
    gbar = (w * g).sum(axis=1)
    s = np.sqrt((w * g.sub(gbar, axis=0) ** 2).sum(axis=1)) * 100
    n = ok.sum(axis=1)
    return s.where(n > 0), n


def dispersion(nsa_leaf):
    """Figure 4: the 542-industry series (dates with at least 500 industries) and the SIC series scaled to match it over
    1991-2002."""
    nai, n = sigma(nsa_leaf)
    nai = nai.where(n >= 500)
    sic, _ = sigma(S.loc["1972-01-01":])
    sic = sic.loc[:"2003-03-01"]                      # April 2003 is the last, partial SIC month
    nai, sic = nai[nai.index >= "1959-01-01"].dropna(), sic[sic.index >= "1959-01-01"].dropna()
    ov = pd.concat([nai.rename("nai"), sic.rename("sic")], axis=1).loc["1991":"2002"].dropna()
    k = ov.nai.mean() / ov.sic.mean()
    return nai, sic * k, k
