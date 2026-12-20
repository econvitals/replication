"""U.S. Fiscal Explorer — rebuilds the baseline budget the Explorer starts from
(econvitals.org/tools/fiscal-explorer/), plus four worked examples of the arithmetic on top:
the fiscal gap, the interest-rate dial, the Productivity scenarios tab's four lines, a plan
put together on the Budget options tab, and the comparison with an earlier CBO forecast.

    python replicate.py      # needs FRED_API_KEY; writes output/baseline.csv, fiscal_gap.csv,
                             # rate_scenario.csv, productivity_scenarios.csv,
                             # productivity_summary.csv, budget_options_plan.csv,
                             # budget_options_summary.csv and forecast_comparison.csv
    python replicate.py --page FILE   # also hold section 7 to a built page on disk (its
                                      # fingerprint.json beside it), before that page is live

The baseline is federal revenues, outlays, net interest, the deficit and debt held by the public,
fiscal years 1901-2056, in billions of dollars and as a percent of GDP:

    1901-1961   OMB Historical Tables
    1962-2024   CBO's historical budget data
    2025-2036   CBO's February 2026 ten-year baseline, with fiscal 2026 (a year Treasury has
                now closed) replaced by Treasury's final Monthly Treasury Statement
    2037-2056   CBO's February 2026 extended baseline (the Long-Term Budget Outlook)

    GDP         BEA for completed fiscal years from 1991, OMB for 1930-1990, CBO for projected
                years, and before 1930 a reconstruction from Census's historical GNP series.

The CBO, OMB and Census numbers are in inputs/ (CBO's website refuses scripted downloads);
GDP comes from FRED and the 2026 actuals from Treasury's Fiscal Data API, which needs no key.
"""
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.cbo import fiscal_year_gdp, fred_as_of, read_input, treasury_year_end  # noqa: E402
from common.econdata import get, save  # noqa: E402

# The day the Explorer's data were built. BEA revises GDP, so the GDP denominators are taken as
# FRED published them that day; move this date when the Explorer is rebuilt.
VINTAGE = "2026-11-01"
YEARS = range(1901, 2057)

omb = read_input(HERE, "omb_historical_tables_fy2027.csv")          # $ millions; GDP $ billions
hist = read_input(HERE, "cbo_historical_budget_data_2026-02.csv")   # $ billions, 1962-2024
cbo10 = read_input(HERE, "cbo_budget_projections_2026-02.csv")      # $ billions, 2025-2036
ltbo = read_input(HERE, "cbo_ltbo_extended_baseline_2026-02.csv")   # percent of GDP, 2026-2056
rates = read_input(HERE, "cbo_ltbo_interest_and_growth_2026-02.csv") / 100
f1 = read_input(HERE, "census_hsus_series_f1_gnp.csv")["gnp_billions"]

# ---------------------------------------------------------------- 1. fiscal-year GDP, $ billions
gdp = pd.Series(index=pd.Index(YEARS), dtype=float)
# Before 1930 nobody published a fiscal-year GDP. Census's GNP (Historical Statistics, Series F 1)
# is scaled to BEA's GDP at 1929 and put on the July-June fiscal year then in force.
bea_1929 = fred_as_of("GDPA", VINTAGE)[pd.Timestamp("1929-01-01")]
for y in range(1901, 1930):
    gdp.loc[y] = 0.5 * (f1.loc[y - 1] + f1.loc[y]) * bea_1929 / f1.loc[1929]
gdp.loc[1930:1990] = omb.loc[1930:1990, "gdp"]                          # OMB Table 1.2
bea = fiscal_year_gdp(VINTAGE)                                        # Oct-Sep, FY1991 on
gdp.loc[bea.index] = bea
for y in range(2025, 2037):                                           # CBO where BEA has no year yet
    if y not in bea.index:
        gdp.loc[y] = cbo10.loc[y, "gdp"]
gdp.loc[2037:2056] = ltbo.loc[2037:2056, "gdp_trillions"] * 1000

# ---------------------------------------------------------------- 2. the budget, $ billions
b = pd.DataFrame(index=pd.Index(YEARS, name="fiscal_year"),
                 columns=["revenues", "outlays", "net_interest", "deficit", "debt"], dtype=float)
b["source"] = ""
# OMB, 1901-1961 (millions -> billions). OMB prints FY1913 and FY1914 balances as "less than
# half a million dollars"; for those two the deficit is outlays minus receipts.
early = omb.loc[1901:1961]
b.loc[1901:1961, "revenues"] = early["receipts"] / 1000
b.loc[1901:1961, "outlays"] = early["outlays"] / 1000
b.loc[1901:1961, "net_interest"] = early["net_interest"] / 1000      # OMB starts it in 1940
b.loc[1901:1961, "deficit"] = (-early["surplus"]).fillna(early["outlays"] - early["receipts"]) / 1000
# Debt held by the public: OMB publishes it as a percent of GDP (Table 7.1, from 1940).
b.loc[1940:1961, "debt"] = early.loc[1940:1961, "debt_pct_gdp"] / 100 * gdp.loc[1940:1961]
b.loc[1901:1961, "source"] = "OMB"
# CBO's historical budget data, 1962-2024.
b.loc[1962:2024, ["revenues", "outlays", "net_interest", "debt"]] = \
    hist.loc[1962:2024, ["revenues", "outlays", "net_interest", "debt_held_public"]].values
b.loc[1962:2024, "deficit"] = -hist.loc[1962:2024, "surplus"]
b.loc[1962:2024, "source"] = "CBO history"
# CBO's ten-year baseline, 2025-2036 (CBO prints deficits as negatives).
b.loc[2025:2036, ["revenues", "outlays", "net_interest", "debt"]] = \
    cbo10.loc[2025:2036, ["revenues", "outlays", "net_interest", "debt_held_public"]].values
b.loc[2025:2036, "deficit"] = -cbo10.loc[2025:2036, "deficit_neg"]
b.loc[2025:2036, "source"] = "CBO baseline"
# Fiscal years Treasury has closed that CBO still projects: Treasury's final figures.
for y in range(2026, 2037):
    actual = treasury_year_end(y, as_of=VINTAGE)
    if actual is None:
        break
    b.loc[y, ["revenues", "outlays", "deficit", "net_interest", "debt"]] = [
        actual["revenues"], actual["outlays"], actual["deficit"], actual["net_interest"],
        actual["debt_held_public"]]
    b.loc[y, "source"] = "Treasury"
# CBO's extended baseline, 2037-2056: its percent-of-GDP figures times its GDP.
lt = ltbo.loc[2037:2056]
for col, pct in [("revenues", lt["revenues_pct"]), ("outlays", lt["outlays_pct"]),
                 ("net_interest", lt["net_interest_pct"]), ("deficit", -lt["deficit_neg_pct"]),
                 ("debt", lt["debt_pct"])]:
    b.loc[2037:2056, col] = pct / 100 * gdp.loc[2037:2056]
b.loc[2037:2056, "source"] = "CBO long term"

b["primary_deficit"] = b["deficit"] - b["net_interest"]
b["gdp"] = gdp
for col in ["revenues", "outlays", "net_interest", "primary_deficit", "deficit", "debt"]:
    b[col + "_pct"] = 100 * b[col] / b["gdp"]

out = b.copy()
out.index = pd.to_datetime([f"{y}-01-01" for y in out.index])
out.index.name = "date"
out.insert(0, "date_dec31", [f"{y}-12-31" for y in b.index])   # the debt chart's dating convention
save(out, HERE, "baseline")

# ---------------------------------------------------------------- 3. worked example: the fiscal gap
# The permanent cut in the primary deficit, starting in 2027, that leaves debt in 2056 at its
# 2025 share of GDP. With d the debt ratio, r CBO's average interest rate on the debt and g
# nominal GDP growth, debt dynamics give
#     gap = (d[2056] - d[2025]) / sum over t=2027..2056 of prod over s=t+1..2056 of (1+r_s)/(1+g_s)
d = b["debt_pct"]
annuity = sum(
    pd.Series([(1 + rates.loc[s, "interest_rate_pct"]) / (1 + rates.loc[s, "nominal_gdp_growth_pct"])
               for s in range(t + 1, 2057)], dtype=float).prod()
    for t in range(2027, 2057))
gap = (d.loc[2056] - d.loc[2025]) / annuity
save(pd.DataFrame({"value": [gap, d.loc[2025], d.loc[2056], annuity]},
                  index=pd.Index(["fiscal_gap_pct_gdp", "debt_2025_pct", "debt_2056_pct",
                                  "annuity_factor"], name="item")), HERE, "fiscal_gap")

# ---------------------------------------------------------------- 4. worked example: rates +1 point
# The Explorer's interest-rate dial: Treasury rates 100 basis points higher from 2027, the economy
# unchanged. Two stocks pay it differently. CBO's existing debt is termed out, so the average rate
# on it reprices as it rolls over: 1/6 of the gap closes each year (an average maturity of about
# six years). The extra debt the shock itself creates is new borrowing and pays the full higher
# rate at once, r + 1 point, where r is CBO's average rate on the debt.
SHOCK, FROM, MATURITY = 0.01, 2027, 6.0
extra_debt, repriced, rows = 0.0, 0.0, []
for y in range(2026, 2057):
    dr = SHOCK if y >= FROM else 0.0
    repriced = dr / MATURITY + (1 - 1 / MATURITY) * repriced
    extra_interest = repriced * b.loc[y - 1, "debt"] + (rates.loc[y, "interest_rate_pct"] + dr) * extra_debt
    extra_debt += extra_interest                  # no policy change, so the deficit rises by the interest
    rows.append({"date": pd.Timestamp(f"{y}-01-01"),
                 "debt_pct": d.loc[y],
                 "debt_pct_rates_plus_1pt": 100 * (b.loc[y, "debt"] + extra_debt) / gdp.loc[y],
                 "net_interest_pct": b.loc[y, "net_interest_pct"],
                 "net_interest_pct_rates_plus_1pt": 100 * (b.loc[y, "net_interest"] + extra_interest) / gdp.loc[y]})
scen = pd.DataFrame(rows).set_index("date")
save(scen, HERE, "rate_scenario")

show = b.loc[[1946, 2000, 2025, 2026, 2036, 2056],
             ["source", "revenues_pct", "outlays_pct", "deficit_pct", "debt_pct"]]
print(show.round(2).to_string())
print(f"\nFiscal gap, 2027-2056: {gap:.2f}% of GDP a year (debt held at {d.loc[2025]:.1f}% of GDP)")
print("Debt in 2056 with rates 1 point higher from 2027: "
      f"{scen['debt_pct_rates_plus_1pt'].iloc[-1]:.1f}% of GDP, against {d.loc[2056]:.1f}%")


# ---------------------------------------------------------------- 5. worked example: productivity scenarios
# The Explorer's "Productivity scenarios" tab: what faster productivity growth from AI would do to
# debt, under three sets of assumptions about what comes with it (the cases of the Occasional Post
# "Can AI Fix Government Budgets?"). Here at the tab's default: 0.5 point a year of extra real GDP
# growth from 2027.
#
#   No AI      the starting point: the baseline above plus half of each of four current-policy
#              alternatives (about 1.0 percent of GDP a year of extra primary deficit).
#   Good case  + faster productivity, with no rise in interest rates from the faster growth, and
#              discretionary spending growing only with inflation.
#   Base case  + faster productivity, with CBO's rule that interest rates rise with growth, and
#              discretionary spending holding its share of GDP from 2031.
#   Bad case   base case + unemployment rising in a straight line to 15 percent in 2036 and
#              labor's share of national income falling from 60.8 to 50 percent by 2056. GDP is
#              the base case's; the shock is about who receives the income.
# On every line, interest rates are 2 basis points higher for each point by which debt exceeds
# the baseline's as a share of GDP (and lower when it is below), repricing as debt rolls over.
#
# The budget's responses to productivity, unemployment and the labor share are the Explorer's own
# tables (inputs/explorer_rules_of_thumb_2026-02.csv): CBO's rules of thumb for 2026-2036 extended
# to 2056, and CBO's Budgetary Feedback Model through Econvitals' mapping. They are taken as the
# Explorer carries them; everything done WITH them is below.
#
# Wage-linked programs follow COMPENSATION (since 2026-12-06). A program indexed to wages follows
# the wage LEVEL with a lag: a new retiree's benefit is set by the average wage at 60 and then rises
# only with prices. The Explorer's lag weights (inputs/explorer_compensation_weights_2026-02.csv,
# built from Census's population by age and calibrated to CBO's long-term scenario of faster
# productivity) turn compensation above baseline into each program's change:
#     change in a program, share of its baseline, year t = sum over lags a of W[t][a] x c[t - a]
# Faster productivity: c = the GDP gain (the labor share is unchanged); Social Security, Medicare,
# Medicaid and other mandatory spending keep CBO's ten-year rule through 2036 and follow the
# weights after it, the gap between the two at 2036 fading out over five years. A lower labor
# share: c = the change in wages and salaries over their baseline share of GDP (41.7%), and Social
# Security follows the weights in every year. Both at once: Social Security also responds to the
# product of the two.
rot = read_input(HERE, "explorer_rules_of_thumb_2026-02.csv")        # $ billions per unit, by fiscal year
comp = read_input(HERE, "explorer_compensation_2026-02.csv")         # $ billions, by fiscal year
_w = pd.read_csv(HERE / "inputs" / "explorer_compensation_weights_2026-02.csv")
WEIGHTS = {(r.program, int(r.fiscal_year)): [getattr(r, f"lag_{a}") for a in range(31)] for r in _w.itertuples()}
PROGRAMS = ["social_security", "medicare", "medicaid", "other"]
SEAM, FADE = 2036, 5
alts = read_input(HERE, "explorer_policy_alternatives_2026-02.csv")  # $ billions, change from baseline
cbo_u = read_input(HERE, "cbo_unemployment_rate_2026-02.csv")["unemployment_rate_pct"]
SIM = list(range(2026, 2057))                 # fiscal 2026 is closed: every change starts in 2027
END = SIM[-1]
POLICY_SHARE = 0.5                            # "realistic" = half of each current-policy alternative
FEEDBACK_BP = 2.0                             # basis points per point of debt above the baseline's
BASE_DISC_FROM, DISC_SWITCH = 2031, 2040      # base case; and the year CBO's own rule switches to GDP
U_END, U_YEAR = 15.0, 2036                    # bad case: the unemployment rate, and when it gets there
LS_NOW, LS_END, LS_YEAR = 60.8, 50.0, END     # labor's share of national income (BEA, 2025), bad case
NI_GDP, WAGE_SHARE = 0.837, 0.82              # national income / GDP (BEA); wages / compensation (CBO)

G = b["gdp"]
disc = pd.Series(index=pd.Index(SIM), dtype=float)                  # CBO's discretionary outlays
disc.loc[2026:2036] = cbo10.loc[2026:2036, "discretionary"]
disc.loc[2037:END] = ltbo.loc[2037:END, "discretionary_pct"] / 100 * G.loc[2037:END]
price_cy = {2024: 1.0}                                               # GDP price index, calendar years
for y in range(2025, END + 1):
    price_cy[y] = price_cy[y - 1] * (1 + rates.loc[y, "gdp_price_growth_pct"])
price = {y: 0.25 * price_cy[y - 1] + 0.75 * price_cy[y] for y in SIM}   # fiscal years
policy_rev = {y: POLICY_SHARE * alts.loc[y, [c for c in alts if c.endswith("_revenues")]].sum() for y in SIM}
policy_out = {y: POLICY_SHARE * alts.loc[y, [c for c in alts if c.endswith("_outlays")]].sum() for y in SIM}


def follow(program, c, y):
    """A program's change in year y, as a share of its baseline, from a compensation path c."""
    return sum(w * c.get(y - a, 0.0) for a, w in enumerate(WEIGHTS[(program, y)]))


# Faster productivity: replace the four programs' rows after 2036 (per point, before the shift below).
c_prod = {y: rot.loc[y, "productivity_gdp"] / G[y] for y in SIM}
for p in PROGRAMS:
    base, row = comp[f"baseline_{p}"], comp[f"productivity_{p}"]
    seam_gap = row[SEAM] / base[SEAM] - follow(p, c_prod, SEAM)
    for y in range(SEAM + 1, END + 1):
        new = (follow(p, c_prod, y) + seam_gap * max(0.0, 1 - (y - SEAM) / FADE)) * base[y]
        rot.loc[y, "productivity_mandatory"] += new - row[y]
WAGES_PCT_GDP = LS_NOW * NI_GDP * WAGE_SHARE    # baseline wages and salaries, percent of GDP


def one_year_later(col, scale):
    """A rule-of-thumb response, scaled, starting a year later and kept at its share of GDP."""
    return {y: (scale * rot.loc[y - 1, col] / G[y - 1] * G[y] if y > SIM[0] else 0.0) for y in SIM}


def path_response(col, level, less=None):
    """Percent-of-GDP response to a path of levels, adding up the response to each year's step
    (less the `less` column of the compensation table, when given)."""
    lagged = {y - SIM[0]: (rot.loc[y, col] - (comp.loc[y, less] if less else 0.0)) / G[y] * 100 for y in SIM}
    step = {y: level[y] - (level[y - 1] if y > SIM[0] else 0.0) for y in SIM}
    return {y: sum(step[s] * lagged[y - s] for s in SIM if s <= y) for y in SIM}


def line(tfp=0.0, rate_share=1.0, disc_from=None, real_disc=False, labor=False, tighten=0.0):
    """One line: debt as a percent of GDP by fiscal year, and the line's GDP.

    tfp         faster total factor productivity growth, points a year (CBO's rule of thumb)
    rate_share  the share of CBO's productivity-to-interest-rate response kept (0 = none)
    disc_from   the year from which discretionary spending holds its share of GDP
    real_disc   discretionary spending grows only with inflation (after CBO's 2040 switch too)
    labor       the bad case's unemployment and labor-share paths
    tighten     a permanent cut in the primary deficit from 2027, percent of the line's GDP
    """
    d_gdp = one_year_later("productivity_gdp", tfp)
    gm = {y: G[y] + d_gdp[y] for y in SIM}
    d_rev = one_year_later("productivity_revenues", tfp)
    d_mand = one_year_later("productivity_mandatory", tfp)
    ni_rates = one_year_later("productivity_interest_from_rates", tfp * rate_share)
    ni_infl = one_year_later("productivity_interest_from_inflation", tfp)
    if real_disc:
        disc_path = {y: disc[y] if y <= DISC_SWITCH else disc[DISC_SWITCH] * price[y] / price[DISC_SWITCH] for y in SIM}
    elif disc_from:
        disc_path = {y: disc[y] if y < disc_from else disc[disc_from] / gm[disc_from] * gm[y] for y in SIM}
    else:
        disc_path = dict(disc)
    rev = {y: policy_rev[y] + d_rev[y] for y in SIM}
    out = {y: policy_out[y] + d_mand[y] + disc_path[y] - disc[y] for y in SIM}
    if labor:
        ramp = lambda y, by: min(max(0, y - SIM[0]), by - SIM[0]) / (by - SIM[0])
        u_gap = {y: ramp(y, U_YEAR) * (U_END - cbo_u.get(y, cbo_u.iloc[-1])) for y in SIM}
        wages = {y: -(LS_NOW - LS_END) * NI_GDP * WAGE_SHARE * ramp(y, LS_YEAR) for y in SIM}   # % of GDP
        u_out = path_response("unemployment_mandatory", u_gap)       # outlays only: GDP is unchanged
        w_rev = path_response("labor_share_revenues", wages)
        w_out = path_response("labor_share_mandatory", wages, less="labor_share_social_security")
        c_wage = {y: wages[y] / WAGES_PCT_GDP for y in SIM}           # Social Security: through the weights
        c_both = {y: c_wage[y] * d_gdp[y] / G[y] for y in SIM}       # ... and the product with faster growth
        for y in SIM:
            ss = (follow("social_security", c_wage, y) + follow("social_security", c_both, y)) * comp.loc[y, "baseline_social_security"]
            out[y] += (u_out[y] + w_out[y]) / 100 * gm[y] + ss
            rev[y] += w_rev[y] / 100 * gm[y]
    extra, premium, gap_prev, debt_pct = 0.0, 0.0, 0.0, {}
    for y in SIM:
        # the debt-sensitive premium reprices as debt rolls over (one-sixth a year), like section 4
        premium = FEEDBACK_BP / 10000 * gap_prev / MATURITY + (1 - 1 / MATURITY) * premium
        interest = (rates.loc[y, "interest_rate_pct"] * extra + ni_rates[y] + ni_infl[y]
                    + premium * (b.loc[y - 1, "debt"] + extra))
        cut = tighten / 100 * gm[y] if y >= 2027 else 0.0
        extra += out[y] - rev[y] - cut + interest
        debt_pct[y] = 100 * (b.loc[y, "debt"] + extra) / gm[y]
        gap_prev = debt_pct[y] - d.loc[y]
    return debt_pct, gm


def gdp_growth_added(tfp):
    """Average extra real GDP growth a year, 2026-2056, from that much faster productivity."""
    return ((line(tfp)[1][END] / G[END]) ** (1 / (END - SIM[0])) - 1) * 100


def bisect(too_low, lo, hi, steps):
    for _ in range(steps):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if too_low(mid) else (lo, mid)
    return (lo + hi) / 2


GROWTH = 0.5                                                          # the tab's default
TFP = round(bisect(lambda t: gdp_growth_added(t) < GROWTH, 0.0, 3.0, 40), 4)
CASES = {"no_ai": dict(),
         "good": dict(tfp=TFP, rate_share=0.0, real_disc=True),
         "base": dict(tfp=TFP, rate_share=1.0, disc_from=BASE_DISC_FROM),
         "bad": dict(tfp=TFP, rate_share=1.0, disc_from=BASE_DISC_FROM, labor=True)}
target = line()[0][SIM[0]]                                            # debt in 2026, percent of GDP
paths, summary = {}, []
for name, kw in CASES.items():
    paths[name] = line(**kw)[0]
    # the fiscal gap: the permanent primary tightening from 2027 that returns debt to `target` in 2056
    gap_case = bisect(lambda x: line(**kw, tighten=x)[0][END] > target, -10.0, 15.0, 50)
    needed = None
    if name != "no_ai":                                               # the growth that does it alone
        alone = {k: v for k, v in kw.items() if k != "tfp"}
        if line(tfp=5.0, **alone)[0][END] <= target:
            needed = gdp_growth_added(bisect(lambda t: line(tfp=t, **alone)[0][END] > target, 0.0, 5.0, 40))
    summary.append({"case": name, "debt_2056_pct": paths[name][END], "fiscal_gap_pct_gdp": gap_case,
                    "growth_needed_pp": needed})
prod = pd.DataFrame({f"debt_pct_{name}": {**{y: d.loc[y] for y in (2024, 2025)}, **paths[name]}
                     for name in CASES})
prod.index = pd.to_datetime([f"{y}-01-01" for y in prod.index])
prod.index.name = "date"
prod.insert(0, "date_dec31", [f"{ts.year}-12-31" for ts in prod.index])
save(prod, HERE, "productivity_scenarios")
summary = pd.DataFrame(summary).set_index("case")
save(summary, HERE, "productivity_summary")
print(f"\nProductivity scenarios, {GROWTH} point of extra GDP growth (productivity {TFP}); "
      f"debt back to {target:.1f}% of GDP by {END}:")
print(summary.round(2).to_string())


# ---------------------------------------------------------------- 6. worked example: a plan of budget options
# The Explorer's "Budget options" tab: a reader picks from the 64 options in CBO's Options for
# Reducing the Deficit: 2027 to 2036 (December 2026, cbo.gov/publication/62259) and the page shows
# what the plan does to revenues, outlays, the deficit and debt through 2036, and whether it
# reaches a goal. Here, one plan of six options (the key is CBO's option number and the version):
#
#   o4b    federal employees' health benefits: a voucher that grows with the chained CPI-U
#   o10a   higher Medicare Part B premiums, at half the size of CBO's increase
#   o19a   a higher full retirement age for Social Security
#   o23a   a smaller Department of Defense budget, at one and a half times CBO's cut
#   o37b   income tax rates 2 points higher in the four highest brackets
#   o60a   a 5 percent value-added tax on a broad base
#
# Each option is CBO's own estimate, year by year (inputs/cbo_budget_options_2026-12.csv). Where
# the tab lets a reader make an option smaller or larger, the estimate is scaled in proportion,
# an approximation the tab says is one: CBO estimated only the versions it prints. For 24 tax
# options CBO prints only the change in the deficit; the file carries it as revenue (its column
# cbo_scores says which), so debt and deficits are right and the split between revenues and
# outlays for those options is a convention. The options
# are added up as CBO estimated them, each on its own, against the February 2026 baseline, with
# GDP unchanged. Interest follows from the debt: every dollar of deficit reduction is a dollar
# not borrowed, and that dollar would have paid CBO's average interest rate on the debt each
# year after,
#     debt avoided[y] = debt avoided[y-1] x (1 + r[y]) + (revenues raised - outlays added)[y]
# (CBO's own rule of thumb, $20 billion of interest over 2028-2036 for $50 billion less debt in
# 2027, comes to $20.3 billion this way.)
#
# The four goals are read off the last year, 2036: debt no longer rising as a share of GDP; debt
# back to its 2026 share; no deficit before interest; and a deficit of 3 percent of GDP.
opts = read_input(HERE, "cbo_budget_options_2026-12.csv")            # $ billions, one row per version
PLAN = {"o4b": 1.0, "o10a": 0.5, "o19a": 1.0, "o23a": 1.5, "o37b": 1.0, "o60a": 1.0}   # size: 1 = CBO's
WINDOW = range(2027, 2037)
OPT_YEARS = range(2024, 2037)                                        # what the tab draws
more_rev = {y: sum(w * opts.loc[k, f"revenues_{y}"] for k, w in PLAN.items()) for y in WINDOW}
more_out = {y: sum(w * (opts.loc[k, f"mandatory_{y}"] + opts.loc[k, f"discretionary_{y}"])
                   for k, w in PLAN.items()) for y in WINDOW}
avoided, opt_rows, saved = 0.0, [], {"interest": 0.0, "deficit": 0.0}
for y in OPT_YEARS:
    dr, do = more_rev.get(y, 0.0), more_out.get(y, 0.0)
    less_interest = rates.loc[y, "interest_rate_pct"] * avoided if y in WINDOW else 0.0
    avoided += dr - do + less_interest
    saved["interest"] += less_interest
    saved["deficit"] += dr - do + less_interest
    plan = {"debt": b.loc[y, "debt"] - avoided,
            "deficit": b.loc[y, "deficit"] + do - dr - less_interest,
            "primary_deficit": b.loc[y, "primary_deficit"] + do - dr,
            "revenues": b.loc[y, "revenues"] + dr,
            "outlays": b.loc[y, "outlays"] + do - less_interest,
            "net_interest": b.loc[y, "net_interest"] - less_interest}
    row = {"date": pd.Timestamp(f"{y}-01-01")}
    for col, v in plan.items():
        row[f"{col}_pct"] = b.loc[y, f"{col}_pct"]
        row[f"{col}_pct_plan"] = 100 * v / gdp.loc[y]
    opt_rows.append(row)
opt = pd.DataFrame(opt_rows).set_index("date")
save(opt, HERE, "budget_options_plan")

first, last, prev = opt.index[2], opt.index[-1], opt.index[-2]      # 2026, 2036, 2035
GOALS = {  # goal: (the baseline's value, the plan's, the target it must not exceed), percent of GDP
    "debt_stops_rising": (opt.loc[last, "debt_pct"] - opt.loc[prev, "debt_pct"],
                          opt.loc[last, "debt_pct_plan"] - opt.loc[prev, "debt_pct_plan"], 0.0),
    "debt_back_to_2026": (opt.loc[last, "debt_pct"], opt.loc[last, "debt_pct_plan"], opt.loc[first, "debt_pct"]),
    "primary_balance": (opt.loc[last, "primary_deficit_pct"], opt.loc[last, "primary_deficit_pct_plan"], 0.0),
    "deficit_3_percent": (opt.loc[last, "deficit_pct"], opt.loc[last, "deficit_pct_plan"], 3.0)}
policy = sum(more_rev[y] - more_out[y] for y in WINDOW)              # deficit reduction before interest
printed = sum(w * (opts.loc[k, "cbo_ten_year_revenues"] - opts.loc[k, "cbo_ten_year_mandatory"]
                   - opts.loc[k, "cbo_ten_year_discretionary"]) for k, w in PLAN.items())
opt_summary = pd.DataFrame(
    [{"item": g, "baseline": base, "plan": plan, "target": target, "met": plan <= target}
     for g, (base, plan, target) in GOALS.items()]
    + [{"item": "ten_year_savings_before_interest_bn", "plan": policy},
       {"item": "the_same_from_cbo_printed_totals_bn", "plan": printed},
       {"item": "ten_year_interest_saved_bn", "plan": saved["interest"]},
       {"item": "ten_year_deficit_reduction_bn", "plan": saved["deficit"]},
       {"item": "debt_lower_in_2036_bn", "plan": avoided}]).set_index("item")
save(opt_summary, HERE, "budget_options_summary")
print(f"\nBudget options, a plan of {len(PLAN)}: ${policy:,.0f} billion of savings over 2027-2036 and "
      f"${saved['interest']:,.0f} billion less interest; debt in 2036 "
      f"{opt.loc[last, 'debt_pct_plan']:.1f}% of GDP, against {opt.loc[last, 'debt_pct']:.1f}%")
print(opt_summary.round(2).to_string())


# ---------------------------------------------------------------- 7. worked example: an earlier CBO forecast
# The Explorer's "Compare with an earlier CBO forecast" menu: one of CBO's earlier long-term
# forecasts is drawn beside the lines, and with the delta dial on every line is measured from
# it instead of from the baseline,
#     delta[v][y] = line[v][y] - CBO's published forecast[v][y], percent of GDP,
# in each year the forecast covers. The forecasts are CBO's extended baselines as CBO published
# them (inputs/cbo_earlier_forecasts.csv: a share of the GDP CBO expected at the time, one per
# year from September 2013 to January 2025; CBO's file and cells are named on every row). It
# applies to nine variables: debt, the deficit, the primary deficit, revenues, outlays, primary
# outlays, net interest, Social Security and Medicare.
#
# Two lines here, against CBO's January 2025 forecast: CBO's February 2026 baseline (sections 1
# and 2; Social Security and Medicare are the Explorer's copy of CBO's baseline, the table
# section 5 reads, from 2026), and that baseline with the expiring tax cuts extended (the
# current-policy alternative of section 5, at full strength and nothing else). The alternative
# changes revenues only; the debt it adds pays CBO's average interest rate on the debt,
#     extra debt[y] = extra debt[y-1] x (1 + r[y]) + (outlays added - revenues lost)[y],
# with GDP unchanged. CBO's own February 2026 extended baseline (cbo_2026_02 in the same file)
# is used only to check that CBO's published shares and the rebuilt baseline agree.
FORECASTS = pd.read_csv(HERE / "inputs" / "cbo_earlier_forecasts.csv")
FC = {(k, v): dict(zip(g["fiscal_year"], g["pct_gdp"])) for (k, v), g in FORECASTS.groupby(["forecast", "variable"])}
COMPARE, OWN = "cbo_2025_01", "cbo_2026_02"
CMP_VARS = ["debt_held_public", "deficit", "primary_deficit", "revenues_total", "outlays_total",
            "primary_outlays", "net_interest", "social_security", "medicare_net"]
base_bn = {"debt_held_public": b["debt"], "deficit": b["deficit"], "primary_deficit": b["primary_deficit"],
           "revenues_total": b["revenues"], "outlays_total": b["outlays"],
           "primary_outlays": b["outlays"] - b["net_interest"], "net_interest": b["net_interest"],
           "social_security": comp["baseline_social_security"], "medicare_net": comp["baseline_medicare"]}
# CBO prints the extended baseline's primary deficit and noninterest outlays as shares of GDP of
# their own, rounded to three decimals like the rest, so for 2037-2056 the deficit less net
# interest misses them by up to 0.001 point. The Explorer takes CBO's printed shares; so does this.
for v, col, sign in (("primary_deficit", "primary_deficit_neg_pct", -1), ("primary_outlays", "noninterest_outlays_pct", 1)):
    base_bn[v] = base_bn[v].copy()
    base_bn[v].loc[2037:2056] = sign * lt[col] / 100 * gdp.loc[2037:2056]
base_bn = {v: s.dropna() for v, s in base_bn.items()}
TAX = "extend_expiring_tax_cuts"
change = {v: {} for v in CMP_VARS}
extra = 0.0
for y in SIM:                                     # nothing changes before fiscal 2027 (2026 is closed)
    lost, added = -alts.loc[y, f"{TAX}_revenues"], alts.loc[y, f"{TAX}_outlays"]
    interest = rates.loc[y, "interest_rate_pct"] * extra
    extra += added + lost + interest
    for v, x in (("revenues_total", -lost), ("outlays_total", added + interest), ("primary_outlays", added),
                 ("net_interest", interest), ("deficit", added + lost + interest),
                 ("primary_deficit", added + lost), ("debt_held_public", extra),
                 ("social_security", 0.0), ("medicare_net", 0.0)):
        change[v][y] = x


def comparison(key, start=2024, end=END):
    """Both lines, the forecast and each line's delta from it, by variable and fiscal year: every
    year in [start, end] the forecast covers and the rebuild has."""
    rows = []
    for v in CMP_VARS:
        fc, base = FC[(key, v)], base_bn[v]
        for y in range(start, end + 1):
            if y not in fc or y not in base.index:
                continue
            line_base = 100 * base[y] / gdp[y]
            line_tax = 100 * (base[y] + change[v].get(y, 0.0)) / gdp[y]
            rows.append({"forecast": key, "variable": v, "fiscal_year": y, "forecast_pct": fc[y],
                         "baseline_pct": line_base, "baseline_minus_forecast": line_base - fc[y],
                         "tax_cuts_pct": line_tax, "tax_cuts_minus_forecast": line_tax - fc[y]})
    return pd.DataFrame(rows)


cmp = comparison(COMPARE)
save(cmp.set_index("forecast"), HERE, "forecast_comparison")
# CBO's published February 2026 extended baseline against the rebuild, 2027-2056: debt, revenues,
# net interest, Social Security and Medicare (the deficit and outlays are left out on purpose: CBO's
# extended-baseline tables omit the shifts in payment timing its ten-year tables include, so in
# 2028-29 and 2033-35 they differ by up to 0.4 percent of GDP for that reason alone).
own = comparison(OWN, start=2027)
own = own[own["variable"].isin(["debt_held_public", "revenues_total", "net_interest", "social_security", "medicare_net"])]
own_worst = own["baseline_minus_forecast"].abs().max()
debt = cmp[cmp["variable"] == "debt_held_public"].set_index("fiscal_year")
last_fc = int(debt.index.max())
print(f"\nCompared with CBO's January 2025 forecast (debt held by the public, percent of GDP; the forecast "
      f"ends in {last_fc}):")
for y in (2035, last_fc):
    print(f"  {y}: CBO's baseline {debt.loc[y, 'baseline_pct']:.1f} against {debt.loc[y, 'forecast_pct']:.1f}, "
          f"a delta of {debt.loc[y, 'baseline_minus_forecast']:+.1f}; with the expiring tax cuts extended "
          f"{debt.loc[y, 'tax_cuts_pct']:.1f}, a delta of {debt.loc[y, 'tax_cuts_minus_forecast']:+.1f}")
print(f"CBO's own published February 2026 extended baseline against the rebuild ({len(own)} numbers, 2027-2056): "
      f"largest difference {own_worst:.4f} point of GDP (CBO prints three decimals)")


# ---------------------------------------------------------------- 8. self-check against the live page
def worst_of(diffs, expected=None):
    """The largest absolute difference in `diffs`, or infinity when a comparison cannot stand: a
    value that is missing or not a finite number on either side, or fewer comparisons than
    `expected`. A check must never pass because there was nothing, or a NaN, to compare."""
    diffs = [float(x) for x in diffs]
    if not diffs or any(not math.isfinite(x) for x in diffs) or (expected is not None and len(diffs) != expected):
        return math.inf
    return max(abs(x) for x in diffs)


def page_record():
    """The record the live page ships beside it (fingerprint.json): what the Explorer's own
    engine gives for a fixed list of settings. The site refuses to deploy a page that does not
    reproduce it exactly, so it is the page. None (with the reason printed) when it cannot be
    read or is from another build."""
    try:
        rec = json.loads(get("https://econvitals.org/tools/fiscal-explorer/fingerprint.json", timeout=60))
    except Exception as exc:  # noqa: BLE001 - the check is optional
        print(f"The page's record could not be read ({type(exc).__name__}): the checks against it are skipped.")
        return None
    if rec.get("bundle_built") != VINTAGE:
        print(f"The page's record is from the {rec.get('bundle_built')} build: the checks against it are skipped.")
        return None
    return rec


def check_live_page():
    """Compare every dollar figure with the copy built into the live Explorer page.

    The page carries its whole data set inline (const FISCAL_DATA = {...}). Unreachable, or built
    on a different day from VINTAGE: say so and carry on. Built the same day and different: fail.
    """
    try:
        html = get("https://econvitals.org/tools/fiscal-explorer/", timeout=60)
        at = re.search(r"const FISCAL_DATA\s*=\s*", html).end()
        page, _ = json.JSONDecoder().raw_decode(html[at:])
    except Exception as exc:  # noqa: BLE001 - the check is optional
        print(f"\nLive-page check skipped ({type(exc).__name__}).")
        return 0
    if page["meta"].get("built") != VINTAGE:
        print(f"\nLive-page check skipped: the page was built on {page['meta'].get('built')}, "
              f"this script reproduces the {VINTAGE} build. Update VINTAGE and the inputs.")
        return 0
    keys = {"revenues": "revenues_total", "outlays": "outlays_total", "net_interest": "net_interest",
            "deficit": "deficit", "debt": "debt_held_public", "gdp": None}
    rows = []
    for ours, theirs in keys.items():
        pub = page["gdp"] if theirs is None else page["series"][theirs]
        for y in YEARS:
            mine, there = b.loc[y, ours], pub.get(str(y))
            if pd.notna(mine) and there is not None:
                rows.append({"series": ours, "fiscal_year": y, "ours": mine, "page": there,
                             "diff": mine - there})
    cmp = pd.DataFrame(rows).set_index("series")
    save(cmp, HERE, "live_page_check")
    worst = worst_of(cmp["diff"])
    print(f"\nLive page ({len(cmp)} numbers in $ billions): largest difference {worst:.4f}")
    # The page rounds every dollar figure to $1 million; nine OMB-era deficits differ by one
    # rounding step because the page takes them from OMB's printed balance, not CBO's.
    rec = page_record()
    failed = [worst > 0.002 or len(cmp) < 800, check_options_file(page)]
    if rec is not None:
        failed += [check_gap_and_rate_record(rec), check_productivity_record(rec), check_options_record(rec)]
    return 1 if any(failed) else 0


def check_options_file(page):
    """inputs/cbo_budget_options_2026-12.csv against the table the live page carries: every
    version of every option, every year, and CBO's printed ten-year totals. The worked plan of
    section 6 uses six of the 103 rows; this holds all of them."""
    there = page.get("options")
    if not there:
        print("Budget options: the page carries no options table, so the input file is not compared with it.")
        return 0
    years = range(there["meta"]["from"], there["meta"]["to"] + 1)
    discretionary = ("defense", "nondefense")
    diffs, flags, seen = [], 0, 0
    flagged = any("net" in v for e in there["list"] for v in e["alts"])     # the page marks deficit-only versions
    for entry in there["list"]:
        for version in entry["alts"]:
            key, a = version["key"], there["alts"][version["key"]]
            if key not in opts.index:
                print(f"Budget options: {key} is on the page and not in the input file.")
                return 1
            seen += 1
            out = a.get("outlay") or {}
            parts = {"revenues": list((a.get("revenue") or {}).values()),
                     "mandatory": [v for k, v in out.items() if k not in discretionary],
                     "discretionary": [v for k, v in out.items() if k in discretionary]}
            for name, cats in parts.items():
                for y in years:
                    diffs.append(opts.loc[key, f"{name}_{y}"] - sum(c.get(str(y)) or 0.0 for c in cats))
            for name, k in (("revenues", "rev"), ("mandatory", "mand"), ("discretionary", "disc")):
                diffs.append(opts.loc[key, f"cbo_ten_year_{name}"] - a["tot10"][k])
            if flagged:
                flags += (opts.loc[key, "cbo_scores"] == "deficit only") != bool(version.get("net"))
    worst = worst_of(diffs, expected=len(opts) * 33)
    same_rows = seen == len(opts)
    print(f"Budget options input file against the page's table ({seen} versions, {len(diffs)} numbers): "
          f"largest difference ${worst:.4f} billion" + ("" if same_rows else "; THE TWO DO NOT LIST THE SAME VERSIONS")
          + (f"; {flags} versions flagged differently" if flags else ""))
    return 1 if worst > 0.0005 or not same_rows or flags else 0


def check_gap_and_rate_record(rec):
    """Sections 3 and 4 against the page's record: the fiscal gap, and debt and net interest as a
    percent of GDP with Treasury rates one point higher from 2027, every year from 2026 to 2056."""
    try:
        there = rec["results"]["interest-rate-change"]
        gap_there = there["readout"]["baseline_gap"]["gap"]
        lines = {}
        for label, _a, _b, pts in there["lines"]:
            lines.setdefault(label, dict(pts))        # the first line of that name: rates up, nothing else
        debt = lines["Debt held by the public — Rates +100bp from 2027"]
        interest = lines["Net interest — Rates +100bp from 2027"]
    except (KeyError, TypeError, ValueError) as exc:
        print(f"Fiscal gap and rate dial: the page's record does not carry them as expected ({type(exc).__name__}); "
              "this check needs updating.")
        return 1
    years = [ts.year for ts in scen.index]
    d = [scen["debt_pct_rates_plus_1pt"].iloc[i] - debt.get(y, math.nan) for i, y in enumerate(years)]
    d += [scen["net_interest_pct_rates_plus_1pt"].iloc[i] - interest.get(y, math.nan) for i, y in enumerate(years)]
    worst = worst_of(d + [gap - gap_there], expected=2 * len(years) + 1)
    print(f"Fiscal gap and the rate dial against the page's own record (the gap; debt and net interest, "
          f"{years[0]}-{years[-1]}): largest difference {worst:.6f} percentage point")
    return 1 if worst > 0.0005 else 0


def check_productivity_record(rec):
    """Section 5 against the page's record: the numbers the Explorer's own engine gives for its
    default Productivity scenarios view."""
    try:
        lines = {ln["key"]: ln for ln in rec["results"]["ai-default"]["lines"]}
        d = []
        for ours, theirs in (("no_ai", "none"), ("good", "good"), ("base", "base"), ("bad", "bad")):
            there = lines[theirs]
            d += [paths[ours][y] - there["debt"][str(y)] for y in SIM]
            d.append(summary.loc[ours, "fiscal_gap_pct_gdp"] - there["gap"])
            if there.get("needed") is not None:
                d.append(summary.loc[ours, "growth_needed_pp"] - there["needed"])
    except (KeyError, TypeError) as exc:
        print(f"Productivity scenarios: the page's record does not carry them as expected ({type(exc).__name__}); "
              "this check needs updating.")
        return 1
    worst = worst_of(d)
    print(f"Productivity scenarios against the page's own record (debt every year, the fiscal gap and "
          f"the growth needed, four lines; {len(d)} numbers): largest difference {worst:.6f} percentage point")
    return 1 if worst > 0.0005 or len(d) < 4 * len(SIM) + 4 else 0


def check_options_record(rec):
    """Section 6 against the page's record: the numbers the Explorer's own engine gives for that
    plan on the Budget options tab, every line the tab draws in every year, the four goals and
    the plan's totals. The record holds this one plan: with PLAN changed there is nothing on the
    page to compare the result with, and the script says so rather than pass."""
    there = rec.get("results", {}).get("options-plan")
    if there is None:
        print("Budget options: the page's record has no budget options plan; nothing compared.")
        return 0
    asked = {p["key"]: p["w"] for p in there["picks"]}
    if asked != PLAN:
        print(f"Budget options: NOT COMPARED. The page's record is of the plan {asked}; this run worked {PLAN}. "
              "The numbers above are this script's own and have not been checked against the page.")
        return 0
    names = {"debt": "debt", "deficit": "deficit", "primary": "primary_deficit", "revenues": "revenues",
             "outlays": "outlays", "net_interest": "net_interest"}
    goal_names = {"stabilize": "debt_stops_rising", "debt_back": "debt_back_to_2026",
                  "primary": "primary_balance", "deficit3": "deficit_3_percent"}
    try:
        d = []
        for theirs, ours in names.items():
            for y in OPT_YEARS:
                at = pd.Timestamp(f"{y}-01-01")
                d.append(opt.loc[at, f"{ours}_pct"] - there["base"]["pct"][theirs][str(y)])
                d.append(opt.loc[at, f"{ours}_pct_plan"] - there["plan"]["pct"][theirs][str(y)])
        verdicts = True
        for theirs, ours in goal_names.items():
            g = there["goals"][theirs]
            d += [opt_summary.loc[ours, "plan"] - g["plan"], opt_summary.loc[ours, "target"] - g["target"]]
            verdicts = verdicts and bool(opt_summary.loc[ours, "met"]) == bool(g["met"])
        t = there["tally"]
        bn = [policy + t["policy"], printed + t["p_policy"], saved["interest"] + t["interest"],
              saved["deficit"] + t["deficit"], avoided + t["debt_end"]]
    except (KeyError, TypeError) as exc:
        print(f"Budget options: the page's record does not carry the plan as expected ({type(exc).__name__}); "
              "this check needs updating.")
        return 1
    worst = worst_of(d, expected=2 * len(names) * len(OPT_YEARS) + 2 * len(goal_names))
    worst_bn = worst_of(bn, expected=5)
    print(f"Budget options against the page's own record (six lines in every year, baseline and plan; the four "
          f"goals; the plan's totals; {len(d) + len(bn)} numbers): largest difference {worst:.6f} percentage point "
          f"and ${worst_bn:.4f} billion" + ("" if verdicts else "; A GOAL'S VERDICT DIFFERS"))
    return 1 if worst > 0.0005 or worst_bn > 0.002 or not verdicts else 0


RECORD = json.loads((HERE / "inputs" / "explorer_compare_record_2026-02.json").read_text())


def check_compare_record():
    """Section 7 against the record of what the Explorer's own engine gives with a forecast to
    compare with (inputs/explorer_compare_record_2026-02.json): every line of both lines' levels
    and deltas, for nine variables, against CBO's January 2025 and September 2013 forecasts, and
    the forecast line the engine draws against CBO's published numbers. Needs no network: the
    record says which engine and data it came from, and check_compare_page says whether the
    live page runs them."""
    d, drawn, n_drawn = [], [], 0
    try:
        for name, spec in RECORD["specs"].items():
            key, delta = spec["compare"], spec["delta"]
            ours = comparison(key, spec["start"], spec["end"]).set_index(["variable", "fiscal_year"])
            for L in RECORD["results"][name]:
                v, pts = L["varKey"], L["pts"]
                if L["cmp"]:
                    if not delta:   # the forecast as the engine draws it, against CBO's published numbers
                        fc = FC[(key, v)]
                        drawn += [pts.get(str(y), math.nan) - fc[y] for y in range(spec["start"], spec["end"] + 1) if y in fc]
                        drawn += [math.nan] * (len(pts) != sum(1 for y in fc if spec["start"] <= y <= spec["end"]))
                        n_drawn += sum(1 for y in fc if spec["start"] <= y <= spec["end"])
                    continue
                col = ("baseline" if L["base"] else "tax_cuts") + ("_minus_forecast" if delta else "_pct")
                mine = ours.loc[v, col]
                d += [mine[y] - pts.get(str(y), math.nan) for y in mine.index]
    except (KeyError, TypeError) as exc:
        print(f"Earlier CBO forecast: the engine's record is not laid out as expected ({type(exc).__name__}); "
              "this check needs updating.")
        return 1
    n_years = {k: len(comparison(k, 2024, END)) for k in {s["compare"] for s in RECORD["specs"].values()}}
    expected = sum(2 * n_years[s["compare"]] for s in RECORD["specs"].values())
    worst, worst_drawn = worst_of(d, expected=expected), worst_of(drawn, expected=n_drawn or None)
    print(f"Earlier CBO forecast against the record of the Explorer's own engine (engine {RECORD['engine_sha256'][:12]}, "
          f"data {RECORD['bundle_sha256'][:12]}; both lines, levels and deltas, nine variables, the January 2025 and "
          f"September 2013 forecasts; {len(d)} numbers): largest difference {worst:.6f} percentage point; the "
          f"forecast as the engine draws it against CBO's published numbers ({len(drawn)}): {worst_drawn:.6f}")
    own_ok = worst_of(own["baseline_minus_forecast"], expected=5 * 30) <= 0.051   # CBO's rounding
    return 1 if worst > 0.0005 or worst_drawn > 1e-9 or not own_ok else 0


def check_compare_page():
    """The page's own copy of CBO's earlier forecasts, and whether it runs the engine the record is
    of. Three outcomes, so a pass is never claimed for what was not compared: NOT YET LIVE (the
    page carries no earlier forecasts: nothing to compare, exit status untouched); NOT COMPARED
    (unreachable, another build, or an engine or data other than the record's: said, and the
    record is to be re-cut); or compared, failing on any difference. `--page FILE` reads a built
    page on disk, and the fingerprint.json beside it, instead of the live page."""
    try:
        if PAGE_FILE:
            html, label = Path(PAGE_FILE).read_text(), f"the page at {PAGE_FILE}"
            rec = json.loads((Path(PAGE_FILE).parent / "fingerprint.json").read_text())
        else:
            html, label = get("https://econvitals.org/tools/fiscal-explorer/", timeout=60), "the live page"
            rec = json.loads(get("https://econvitals.org/tools/fiscal-explorer/fingerprint.json", timeout=60))
        page, _ = json.JSONDecoder().raw_decode(html[re.search(r"const FISCAL_DATA\s*=\s*", html).end():])
    except Exception as exc:  # noqa: BLE001 - the check is optional
        print(f"Earlier CBO forecast on the page: NOT COMPARED, the page could not be read ({type(exc).__name__}).")
        return 0
    there = page.get("forecasts")
    if not there:
        print(f"Earlier CBO forecast on the page: NOT YET LIVE. {label[0].upper() + label[1:]} does not carry the "
              "comparison yet, so nothing was compared (this is not a pass).")
        return 0
    if page["meta"].get("built") != VINTAGE:
        print(f"Earlier CBO forecast on the page: NOT COMPARED, {label} was built on {page['meta'].get('built')}.")
        return 0
    ours = {k for k in FORECASTS["forecast"].unique() if k != OWN}
    same_list = set(there["order"]) == ours == set(there["items"])
    d = []
    for k in ours & set(there["items"]):
        ser = there["items"][k]["series"]
        for v in {v for (kk, v) in FC if kk == k} | set(ser):
            fc, pg = FC.get((k, v), {}), ser.get(v, {})
            d += [fc.get(int(y), math.nan) - pg.get(str(y), math.nan) for y in set(map(str, fc)) | set(pg)]
    worst = worst_of(d, expected=len(FORECASTS) - (FORECASTS["forecast"] == OWN).sum())
    same_engine = (rec.get("engine_sha256"), rec.get("bundle_sha256")) == (RECORD["engine_sha256"], RECORD["bundle_sha256"])
    print(f"Earlier CBO forecasts carried by {label} against CBO's published numbers ({len(there['items'])} forecasts, "
          f"{len(d)} numbers): largest difference {worst:.6f} point of GDP"
          + ("" if same_list else "; THE TWO DO NOT LIST THE SAME FORECASTS"))
    if same_engine:
        print(f"  Its fingerprint names the engine and data the record is of, so the comparison with the "
              "record above holds for it.")
    else:
        print(f"  NOT COMPARED with the engine: {label} runs engine {str(rec.get('engine_sha256'))[:12]} on data "
              f"{str(rec.get('bundle_sha256'))[:12]}, the record is of {RECORD['engine_sha256'][:12]} on "
              f"{RECORD['bundle_sha256'][:12]}. Re-cut it: python inputs/cut_inputs.py --compare-record ENGINE_DIR.")
    return 1 if worst > 1e-9 or not same_list else 0


PAGE_FILE = sys.argv[sys.argv.index("--page") + 1] if "--page" in sys.argv else None
sys.exit(1 if any([check_live_page(), check_compare_record(), check_compare_page()]) else 0)
