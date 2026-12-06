#!/usr/bin/env python3
"""
ai_scenarios.py — debt/GDP 2024-2056 under three AI scenarios, on the Fiscal Explorer engine and
the PIIE "preferred baseline" recipe (scenario_charts.py). BY HAND: a Static chart, built for
Jason's 2026-12-04 Global Economics Lab talk ("AI and fiscal sustainability").

    ~/.venvs/chartbook/bin/python fiscal/ai_scenarios.py            # write the chart's data.csv
    ~/.venvs/chartbook/bin/python fiscal/ai_scenarios.py --check    # print the numbers only

THE SIZE OF THE SHOCK (Jason, 2026-11-30, after the post's outside fact check): "0.7 point" means productivity fast
enough to add 0.7 point a year to real GDP growth -- the same footing as the cross-country Global Fiscal Explorer, whose
growth change is GDP growth with labor supply fixed. CBO's productivity lever is total factor productivity, and 1 point of
it adds about 1.18 points to GDP growth here, so the lever is set to about 0.59 (AI_PP, computed by tfp_for_gdp). Until
2026-11-30 the lever itself was set to 0.7, i.e. about 0.83 point of GDP growth; the 2026-12-04 handout v1 used that.
Under CBO's rule the 0.59 shock also raises the 10-year rate about 0.7 point by 2036 (0.12 per 0.1 of TFP).
LATER THE SAME DAY (Jason, 2026-11-30): the scenarios use 0.5 point of extra real GDP growth, not 0.7 -- about 0.4 of
CBO's TFP and about 0.7 point faster nonfarm business labor productivity (to about 2.5 percent, slightly above the
current cycle and the postwar average); rates rise about 0.5 point by 2036.

EVERY LINE = CBO's February 2026 baseline + half of the four policy dials + the engine's debt
feedback (rates rise 2bp per pp that debt/GDP exceeds CBO's; symmetric). Market rates are NOT in
it (Jason's spec, 2026-11-27, named policy + endogenous rates only); `--market` adds them.

  No AI      that and nothing else.
  Good case  + productivity fast enough to add AI_GDP_PP (0.5) to real GDP growth, 2027-2056, with CBO's productivity->interest-rate
             link switched off; discretionary spending constant in real terms after CBO's window
             (CBO grows it with inflation through 2040 and with GDP after; here, inflation only).
  Base case  + the same productivity shock WITH CBO's link (rates rise with growth);
             discretionary held at its 2031 (year-6) share of GDP from 2031 on.
  Bad case   Base + unemployment rising in a straight line from CBO's path to 15% in 2036 and
             held there + the labor share of national income falling in a straight line from
             60.8% (BEA, 2025) to 50% in 2056.

HOW THE BAD CASE IS MODELED. GDP is the base case's: AI delivers the same output, and the bad case
is about who gets it. Two pieces from CBO's Budgetary Feedback Model levers in the engine:
  • unemployment — ONLY the lever's outlay rows (unemployment insurance, Medicaid, tax credits;
    CBO's model has no SNAP response). Its revenue rows assume output falls with Okun's rule,
    which would contradict holding GDP at the AI path; the lost wages enter through the labor share.
  • laborshare — wages and salaries lower by (60.8 - 50) x NI/GDP 0.837 x wages/compensation 0.82
    = 7.4pp of GDP by 2056, profits higher by the same dollars; revenue and wage-indexed programs
    (Social Security, Medicare, Medicaid) respond.
Both are superposed from the levers' one-time (level) responses, shifted to each year's increment.

FY2026 is closed (Treasury actuals), so the productivity response is moved one year later (it
starts in FY2027) and both bad-case ramps take their first step in FY2027.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import scenario_charts as SC   # noqa: E402  (injects half_dials + productivity_norate)
E = SC.E
# Replication package: CBO's February 2026 fiscal-year unemployment rate, frozen (was macrolib cbo_econ).
_UFILE = HERE.parent / "data" / "cbo_unemployment_rate_fy_feb2026.json"

SLUG = "debt-gdp-ai-scenarios"
AI_GDP_PP = 0.5      # the post's and the handout's shock: extra REAL GDP GROWTH a year from productivity
AI_PP = None         # the CBO productivity (TFP) shock that delivers it; set by tfp_for_gdp() below
U_END, U_FULL_FROM = 15.0, 2036
LS_NOW, LS_END = 60.8, 50.0          # compensation / national income: BEA NIPA T11200, 2025 -> 2056
NI_GDP, WS_COMP = 0.837, 0.82        # BEA 2025; CBO's 2026-2036 wages / compensation

B = E.bundle(); S = B["series"]; G = B["gdp"]; P = B["indexes"]["gdp_price"]
YRS = E._sim_years()
CBO_U = {int(y): v for y, v in json.loads(_UFILE.read_text()).items() if int(y) in YRS}


def _shift1(ec):
    out = dict(ec)
    for k in ("dRev", "dMand", "dDisc", "dNIdirect", "dGDP"):
        out[k] = {y: (ec[k][y - 1] / G[str(y - 1)] * G[str(y)] if y > YRS[0] else 0.0) for y in YRS}
    return out


def _superpose(lever, row, level):
    """%GDP response to a level path, from the lever's one-time response by lag."""
    b = E.econ_basis(lever, "one_time")[row]
    R = {y - YRS[0]: b[y] / G[str(y)] * 100 for y in YRS}
    prev, out, inc = 0.0, {}, {}
    for y in YRS:
        inc[y] = level[y] - prev; prev = level[y]
    for y in YRS:
        out[y] = sum(inc[s] * R[y - s] for s in YRS if s <= y)
    return out


def u_gap():
    return {y: min(1.0, max(0.0, (y - 2026) / (U_FULL_FROM - 2026))) * (U_END - CBO_U.get(y, CBO_U[2036]))
            for y in YRS}


def ws_gap():
    drop = (LS_NOW - LS_END) * NI_GDP * WS_COMP
    return {y: -drop * max(0, y - 2026) / (2056 - 2026) for y in YRS}


def run(ai_pp=0.0, rates_coupled=True, disc="cbo", bad=False, market=False):
    lev = ([{"lever": "productivity" if rates_coupled else "productivity_norate",
             "shape": "annual_full", "pp": ai_pp}] if ai_pp else [])
    ec = _shift1(E.econ_effect(lev))
    fe = E.effect_of(SC.POL)[0]
    gm = {y: G[str(y)] + ec["dGDP"][y] for y in YRS}
    D = {y: S["discretionary"][str(y)] for y in YRS}
    if disc == "cbo":
        T = {y: D[y] + ec["dDisc"][y] for y in YRS}
    elif disc == "real":
        T = {y: (D[y] if y <= 2040 else D[2040] * P[str(y)] / P["2040"]) for y in YRS}
    elif disc == "share2031":
        T = {y: (D[y] if y < 2031 else D[2031] / gm[2031] * gm[y]) for y in YRS}
    else:
        raise ValueError(disc)
    dRev = {y: fe["dRevTot"][y] + ec["dRev"][y] for y in YRS}
    dOut = {y: fe["dOutTot"][y] + ec["dMand"][y] + (T[y] - D[y]) for y in YRS}
    parts = {}
    if bad:
        parts = dict(unemp_outlays=_superpose("unemployment", "d_mandatory", u_gap()),
                     ls_revenue=_superpose("laborshare", "d_revenues", ws_gap()),
                     ls_outlays=_superpose("laborshare", "d_mandatory", ws_gap()))
        for y in YRS:
            dOut[y] += (parts["unemp_outlays"][y] + parts["ls_outlays"][y]) / 100 * gm[y]
            dRev[y] += parts["ls_revenue"][y] / 100 * gm[y]
    dr = E._rate_path({"path": SC.market_rate_path()}) if market else None
    eff = E._close_combined({}, {}, dRev, dOut, ec["dNIdirect"], ec["dGDP"], SC.ENDOG_BP, dr)
    debt = {y: (S["debt_held_public"][str(y)] + eff["dDebt"][y]) / gm[y] * 100 for y in YRS}
    for y in (2024, 2025):
        debt[y] = S["debt_held_public"][str(y)] / G[str(y)] * 100
    return dict(debt=debt, gdp=gm, disc={y: T[y] / gm[y] * 100 for y in YRS}, parts=parts)


def gdp_gain(tfp):
    """Average extra real GDP growth a year, FY2026-2056 (pp), from a TFP shock of `tfp` (the base-case run)."""
    n, b = run(), run(tfp, rates_coupled=True, disc="share2031")
    return ((b["gdp"][2056] / n["gdp"][2056]) ** (1 / 30) - 1) * 100


def tfp_for_gdp(g):
    """The TFP shock that adds `g` points a year to real GDP growth, FY2026-2056 (bisection; the response is close
    to, but not exactly, proportional to the shock)."""
    lo, hi = 0.0, 3.0
    for _ in range(40):
        m = (lo + hi) / 2
        if gdp_gain(m) < g: lo = m
        else: hi = m
    return round((lo + hi) / 2, 4)


AI_PP = tfp_for_gdp(AI_GDP_PP)


def lines(market=False):
    return {
        "no_ai": run(market=market),
        "good": run(AI_PP, rates_coupled=False, disc="real", market=market),
        "base": run(AI_PP, rates_coupled=True, disc="share2031", market=market),
        "bad": run(AI_PP, rates_coupled=True, disc="share2031", bad=True, market=market),
    }


def data_csv(L):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["date"] + list(L))
    for y in range(2024, 2057):
        w.writerow([f"{y}-12-31"] + [f"{L[k]['debt'][y]:.3f}" for k in L])
    return buf.getvalue()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    market = "--market" in argv
    L = lines(market)
    cbo = {y: S["debt_held_public"][str(y)] / G[str(y)] * 100 for y in YRS}
    print(f"{'CBO baseline':12s}", " ".join(f"{y}:{cbo[y]:6.1f}" for y in (2030, 2036, 2046, 2056)))
    for k, v in L.items():
        print(f"{k:12s}", " ".join(f"{y}:{v['debt'][y]:6.1f}" for y in (2030, 2036, 2046, 2056)))
    if "--check" in argv or market:
        return
    path = ROOT / "charts" / SLUG / "data.csv"
    path.write_text(data_csv(L))
    cfg = ROOT / "charts" / SLUG / "config.yaml"
    text = cfg.read_text()
    for k, v in L.items():           # the 2056 value printed in each line's end label
        text = re.sub(rf'(col: {k}, [^}}]*label: "[A-Za-z ]+ )[0-9]+%', rf"\g<1>{v['debt'][2056]:.0f}%", text)
    cfg.write_text(text)
    print("wrote", path.relative_to(ROOT), "+ labels in config.yaml")


if __name__ == "__main__":
    main()
