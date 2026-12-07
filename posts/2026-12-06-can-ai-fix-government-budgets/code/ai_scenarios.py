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

THE ARITHMETIC IS THE ENGINE'S (2026-12-04): engine.py `ai_case` (twin: engine.js `aiCase`), which the
Explorer's Productivity scenarios tab runs live; the fixed inputs (the four dials, the labor-share
and unemployment assumptions, CBO's unemployment path) are the bundle's `ai` block
(build_lr_data.attach_ai). This file is the chart's recipe: which cases, which shock, where the
numbers are written. `run()` keeps its old arguments because the Global Fiscal Explorer's
build/build_us_ai_cases.py calls it.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import scenario_charts as SC   # noqa: E402  (the market-rate path, for --market)
E = SC.E

SLUG = "debt-gdp-ai-scenarios"
AI_GDP_PP = 0.5      # the post's and the handout's shock: extra REAL GDP GROWTH a year from productivity
AI_PP = None         # the CBO productivity (TFP) shock that delivers it; set by tfp_for_gdp() below

B = E.bundle(); S = B["series"]; G = B["gdp"]; P = B["indexes"]["gdp_price"]
YRS = E._sim_years()
_AI = B["ai"]
U_END, U_FULL_FROM = _AI["u_end"], _AI["u_full_from"]
LS_NOW, LS_END = _AI["labor_share_now"], _AI["labor_share_end"]
NI_GDP, WS_COMP = _AI["ni_gdp"], _AI["ws_comp"]
CBO_U = {int(y): v for y, v in _AI["cbo_unemployment"].items()}
DISC = {"cbo": "cbo", "real": "real", "share2031": _AI["base_disc_from"]}


def run(ai_pp=0.0, rates_coupled=True, disc="cbo", bad=False, market=False):
    """One line, on the engine: `ai_pp` is CBO's TFP shock; `rates_coupled` keeps CBO's
    productivity-to-interest-rate link; `disc` is "cbo" | "real" | "share2031"; `bad` adds the
    labor-market shock; `market` adds market interest rates (scenario_charts' path)."""
    r = E.ai_case({"start": "realistic", "endog_bp": SC.ENDOG_BP, "tfp": ai_pp,
                   "rate_pct": 100.0 if rates_coupled else 0.0, "disc": DISC[disc],
                   "labor": 1.0 if bad else 0.0,
                   "rate_scenario": {"path": SC.market_rate_path()} if market else None})
    return dict(debt=r["debt"], gdp=r["gdp"], disc=r["disc"], parts=r["parts"])


def gdp_gain(tfp):
    """Average extra real GDP growth a year, FY2026-2056 (pp), from a TFP shock of `tfp`."""
    return E.ai_gdp_gain(tfp)


def tfp_for_gdp(g):
    """The TFP shock that adds `g` points a year to real GDP growth, FY2026-2056."""
    return E.ai_tfp_for_gdp(g)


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
