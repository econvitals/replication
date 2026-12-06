#!/usr/bin/env python3
"""
scenario_charts.py — rebuild the data of the six Static/Fiscal "preferred baseline" charts from the
Fiscal Explorer's engine. BY HAND, when Jason asks for a new version: they are Static, and a Static
chart never updates on its own (Jason 2026-10-09, macro-decisions) — so nothing schedules this.

    ~/.venvs/chartbook/bin/python fiscal/scenario_charts.py            # write all six data.csv
    ~/.venvs/chartbook/bin/python fiscal/scenario_charts.py --check    # print what would change

THE SIX CHARTS (all in charts/<slug>/, category Static/Fiscal):
  debt-gdp-cbo-vs-preferred-baseline           debt/GDP 1930-2056, CBO vs preferred
  real-net-interest-cbo-vs-preferred-baseline  real net interest 2024-2036, CBO vs preferred
  debt-fiscal-gap-waterfall-preferred-baseline the four-step table (debt/GDP 2036, ten-year gap)
  debt-2036-rates-productivity-sensitivity     the 7x7 grid (rates x productivity), debt/GDP 2036
  fiscal-gap-rates-productivity-sensitivity    the same grid, ten-year fiscal gap (same data.csv)
  primary-deficit-productivity-scenarios       primary deficit 2026-2036, the grid's top row

WHY THIS EXISTS. All six were built on 2026-09-22/29 by the research scripts in Dropbox
`/Desk/Research/Stacked-Fiscal-Scenarios/` (stacked_scenarios.py, matrix.py,
primary_deficit_paths.py) and pasted in as frozen data.csv files. The engine underneath moved
twice after that — BEA's September 2026 GDP revision (applied 2026-10-09) and FY2026's Treasury
actuals (2026-11-01) — and nothing re-ran the scripts, so the published history and CBO lines
disagreed with the Fiscal Explorer (debt/GDP 2026: 100.6 on the chart, 100.0 in the Explorer).
Re-running meant downloading the Dropbox scripts and patching their paths, so the recipe is ported
here (first run 2026-11-15, on Jason's go) and the research copies stay as the record of how it
was first built. The nightly replication check (econvitals-replication `measures/fiscal-explorer`,
`measures/real-net-interest`) compares the debt and real-net-interest charts with a rebuild of the
Explorer, so the next Explorer rebuild that moves them shows up there as a failed comparison. The recipe is unchanged: same four steps, same market
rates (the 2026-09-21 close), same productivity and feedback settings. Moving the market-rate
date or any assumption is a decision for Jason, not a refresh.

The engine reads only the committed bundle (fiscal_data.json + fiscal_data_lr.json): no network,
about five seconds, and the numbers move only when the Explorer is rebuilt (fiscal/build.py).
Labels, styles and every config.yaml are left alone; only the numbers are rewritten. After a run:
render the six (`render_chart.py --only <slug>`), look at them, deliver, and let the slow lane
publish them to econvitals-data.
"""
from __future__ import annotations

import copy
import csv
import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import engine as E   # noqa: E402

# ---- the recipe, verbatim from Stacked-Fiscal-Scenarios/stacked_scenarios.py (2026-09-22) ---- #
POLICY_SHARE = 0.5
MARKET = {"date": "2026-09-21", "bill_3mo": 4.02, "note_10yr": 4.96}   # FRED DTB3, DGS10
RATES_FROM = 2027          # FY2026 ends 2026-09-30 and is essentially actual
PROD_PP = 0.5
ENDOG_BP = 2.0             # engine default: +2bp on rates per pp that debt/GDP exceeds CBO (symmetric)
NOTE_WEIGHT = 0.48         # fiscal-debt-service GEN_DEFAULTS: marginal debt = 52% bills / 48% notes
# CBO FY-average rates, 2026-2036 (Economic Projections 51135, as in fiscal-debt-service cbo_feb2026.json)
CBO_BILL = [3.432, 3.259, 3.223, 3.201, 3.186, 3.176, 3.152, 3.135, 3.125, 3.119, 3.116]
CBO_NOTE = [4.098, 4.234, 4.294, 4.324, 4.340, 4.349, 4.357, 4.365, 4.372, 4.380, 4.386]
# CBO LTBO 10-year note, CALENDAR year (57054 sheet 1 row 46), 2035-2056
LTBO_NOTE_CY = {2035: 4.381, 2036: 4.388, 2037: 4.394, 2038: 4.398, 2039: 4.402, 2040: 4.403,
    2041: 4.404, 2042: 4.402, 2043: 4.400, 2044: 4.397, 2045: 4.393, 2046: 4.390, 2047: 4.387,
    2048: 4.386, 2049: 4.386, 2050: 4.388, 2051: 4.392, 2052: 4.398, 2053: 4.405, 2054: 4.414,
    2055: 4.423, 2056: 4.432}
YEARS = list(range(2026, 2057))
DIALS = ["extend_expiring_tax_cuts", "undo_low_income_cuts_and_extend_aca_credits",
         "tariffs_expire", "defense_constant_share_of_gdp"]
GRID_STEPS = [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5]


def cbo_rates():
    """CBO's FY 3-month and 10-year path 2026-2056. 2037+: 10-year = LTBO calendar path converted
    to FY (0.25*CY(t-1)+0.75*CY(t)); the 3-month bill keeps CBO's 2036 bill-note spread."""
    bill, note = {}, {}
    for i, y in enumerate(range(2026, 2037)):
        bill[y], note[y] = CBO_BILL[i], CBO_NOTE[i]
    spread = note[2036] - bill[2036]
    for y in range(2037, 2057):
        note[y] = 0.25 * LTBO_NOTE_CY[y - 1] + 0.75 * LTBO_NOTE_CY[y]
        bill[y] = note[y] - spread
    return bill, note


def market_rate_path():
    """Shift in the rate on new borrowing, bp by year: 52% bill gap + 48% note gap."""
    bill, note = cbo_rates()
    return {str(y): round(100 * ((1 - NOTE_WEIGHT) * (MARKET["bill_3mo"] - bill[y])
                                 + NOTE_WEIGHT * (MARKET["note_10yr"] - note[y])), 4)
            for y in YEARS if y >= RATES_FROM}


def _inject():
    """Add the two custom pieces to the engine's bundle, in memory only: half of each of the four
    policy dials, and productivity with CBO's coupled interest-rate response removed."""
    B = E.bundle()
    if "half_dials" not in B["scenarios"]:
        half = {"label": "50% of the four policy dials", "revenue": {}, "outlay": {}}
        for k in DIALS:
            for kind in ("revenue", "outlay"):
                for cat, m in B["scenarios"][k][kind].items():
                    tgt = half[kind].setdefault(cat, {})
                    for y, v in m.items():
                        tgt[y] = tgt.get(y, 0.0) + POLICY_SHARE * v
        B["scenarios"]["half_dials"] = half
    lev = B["econ"]["levers"]
    if "productivity_norate" not in lev:
        p = copy.deepcopy(lev["productivity"])
        for sh in p["shapes"].values():
            sh["d_ni_from_rates"] = [0.0] * len(sh["d_ni_from_rates"])
        lev["productivity_norate"] = p
    return B


B = _inject()
POL = {"type": "policy", "alts": ["half_dials"]}
FB = {"endog_rate_bp": ENDOG_BP}
RATE = {"path": market_rate_path()}
LINES = [
    ("CBO baseline", None),
    ("+ 50% policy dials", {"fiscal": POL, **FB}),
    ("+ market interest rates", {"fiscal": POL, "rate_scenario": RATE, **FB}),
    ("Preferred baseline", {"fiscal": POL, "rate_scenario": RATE, **FB,
                            "econ": [{"lever": "productivity_norate", "shape": "annual_full",
                                      "pp": PROD_PP}]}),
]
S, GDP = B["series"], B["gdp"]


def line_paths(line, extra_pct=0.0):
    """Levels ($bn) for a line, plus an optional permanent primary tightening of extra_pct of the
    line's own GDP from 2027 (used to solve the fiscal gap)."""
    L = ({"fiscal": None, "econ": [], "endog": 0.0, "rate": None} if line is None
         else E._norm_line(line))
    dr = E._rate_path(L["rate"])
    ec = E.econ_effect(L["econ"])
    yrs = E._sim_years()
    if L["fiscal"]:
        fe = E.effect_of(L["fiscal"])[0]
        fR, fO = fe["dRevTot"], fe["dOutTot"]
    else:
        fR, fO = E._z(), E._z()
    gm = {y: GDP[str(y)] + ec["dGDP"][y] for y in yrs}
    tight = {y: (extra_pct / 100.0 * gm[y] if y >= E.GAP_START else 0.0) for y in yrs}
    dRevTot = {y: fR[y] + ec["dRev"][y] for y in yrs}
    dOutTot = {y: fO[y] + ec["dMand"][y] + ec["dDisc"][y] - tight[y] for y in yrs}
    eff = E._close_combined({}, {}, dRevTot, dOutTot, ec["dNIdirect"], ec["dGDP"], L["endog"], dr)
    return {y: dict(gdp=gm[y],
                    debt=S["debt_held_public"][str(y)] + eff["dDebt"][y],
                    primary_deficit=S["primary_deficit"][str(y)] + eff["dPrim"][y])
            for y in YEARS}


def pct(r, k):
    return r[k] / r["gdp"] * 100


TARGET = E.base_debt_pct(E._proj() - 1)     # debt/GDP at end-FY2025, as the Explorer uses


def fiscal_gap(line, end):
    """Permanent primary tightening (% of the line's GDP) from 2027 that brings debt/GDP in `end`
    back to its end-FY2025 level; bisected, because the debt feedback makes it nonlinear."""
    lo, hi = -10.0, 15.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if pct(line_paths(line, mid)[end], "debt") > TARGET:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def grid_line(rate_pp, prod_pp):
    """matrix.py's line: CBO + half the dials + feedback, rates +X from FY2027, productivity +Y."""
    L = {"fiscal": POL, **FB}
    if rate_pp:
        L["rate_scenario"] = {"bp": rate_pp * 100, "from": 2027}
    if prod_pp:
        L["econ"] = [{"lever": "productivity_norate", "shape": "annual_full", "pp": prod_pp}]
    return L


# ---------------------------------------------------------------- the six data.csv files -- #
def _num(v):
    """Three decimals, written as a float — the frozen files' own format (16.3, 22.0, 100.11)."""
    x = float(f"{v:.3f}")
    return str(x + 0.0)          # + 0.0 turns -0.0 into 0.0


def _engine_pair(variable, start, end):
    """CBO and preferred lines, % of GDP, as make_desk.py drew them: the preferred line starts at
    the last pre-projection year, where it joins CBO's."""
    pref = dict(LINES[3][1])
    pref["label"] = "Preferred baseline"
    spec = {"proj_start": 2026, "transform": "pct_gdp", "aspect": "wide", "baseline": None,
            "baseline_label": "CBO baseline", "scenarios": [pref], "delta": False,
            "show_diff": False, "fiscal_gap": {"draw": False}, "start": start, "end": end,
            "variables": [variable]}
    lines = E.build_lines(spec)
    vals = [{yy: v for (yy, v, _) in L["pts"]} for L in lines]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["date", "cbo", "preferred"])
    join = spec["proj_start"] - 1
    for y in range(start, end + 1):
        c, p = vals[0].get(y), vals[1].get(y)
        w.writerow([f"{y}-12-31", "" if c is None else _num(c),
                    "" if (p is None or y < join) else _num(p)])
    return buf.getvalue()


def _waterfall(old_csv):
    rows = list(csv.DictReader(io.StringIO(old_csv)))
    if len(rows) != len(LINES):
        raise SystemExit(f"waterfall: {len(rows)} rows in data.csv, {len(LINES)} steps in the recipe")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    for r, (_name, line) in zip(rows, LINES):
        r["Debt/GDP, 2036"] = f"{round(pct(line_paths(line)[2036], 'debt'))}%"
        r["10-year fiscal gap"] = f"{fiscal_gap(line, 2036):.1f}%"
        w.writerow(r)
    return buf.getvalue()


def _grid():
    def slope(P, y):
        return (pct(P[y + 1], "debt") - pct(P[y - 1], "debt")) / 2
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["rate_pp", "prod_pp", "debt_2036", "gap_10yr", "debt_slope_2036",
                "debt_slope_2045", "debt_slope_2055"])
    for r in GRID_STEPS:
        for p in GRID_STEPS:
            L = grid_line(r, p)
            P = line_paths(L)
            w.writerow([r, p] + [round(x, 3) for x in (pct(P[2036], "debt"), fiscal_gap(L, 2036),
                                                        slope(P, 2036), slope(P, 2045),
                                                        slope(P, 2055))])
    return buf.getvalue()


def _primary_paths():
    paths = {p: line_paths(grid_line(0.0, p)) for p in GRID_STEPS}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["date", "base"] + [f"p{int(s * 100):03d}" for s in GRID_STEPS[1:]])
    for y in range(2026, 2037):
        w.writerow([f"{y}-12-31"] + [f"{pct(paths[p][y], 'primary_deficit'):.3f}" for p in GRID_STEPS])
    return buf.getvalue()


def build():
    """{slug: new data.csv text}."""
    charts = ROOT / "charts"
    grid = _grid()
    return {
        "debt-gdp-cbo-vs-preferred-baseline": _engine_pair("debt_held_public", 1930, 2056),
        "real-net-interest-cbo-vs-preferred-baseline": _engine_pair("real_net_interest", 2024, 2036),
        "debt-fiscal-gap-waterfall-preferred-baseline":
            _waterfall((charts / "debt-fiscal-gap-waterfall-preferred-baseline" / "data.csv").read_text()),
        "debt-2036-rates-productivity-sensitivity": grid,
        "fiscal-gap-rates-productivity-sensitivity": grid,
        "primary-deficit-productivity-scenarios": _primary_paths(),
    }


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    check = "--check" in argv
    changed = []
    for slug, text in build().items():
        path = ROOT / "charts" / slug / "data.csv"
        if path.read_text() != text:
            changed.append(slug)
            if not check:
                path.write_text(text)
    verb = "would change" if check else "rewrote"
    print(f"scenario charts ({E.bundle()['meta'].get('built', '?')} engine build, "
          f"end-FY{E._proj() - 1} debt {TARGET:.2f}%): {verb} {len(changed)} of 6"
          + (f" — {', '.join(changed)}" if changed else ""))


if __name__ == "__main__":
    main()
