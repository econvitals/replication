"""U.S. numbers: Figure 2's four debt paths, the U.S. row of Table 4, and the bad-case budget cost that the other
countries' bad case borrows, less its Social Security part, which they replace with their own pension response
(output/us_bad_case_cost.json; revised 2026-12-06 with the engine change of that day). Engine: the Econvitals U.S. Fiscal Explorer's engine
(code/engine.py) on CBO's February 2026 baseline, with the post's recipe in code/ai_scenarios.py."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ai_scenarios as A
E, SC, S, G, YRS = A.E, A.SC, A.S, A.G, A.YRS
OUT = HERE.parent / "output"


def solve(f, target, lo, hi):
    for _ in range(50):
        m = (lo + hi) / 2
        if f(m) > target: lo = m
        else: hi = m
    return (lo + hi) / 2


def main():
    L = A.lines()
    d26 = S["debt_held_public"]["2026"] / G["2026"] * 100
    nums = {}
    for k in ("no_ai", "good", "base", "bad"):
        for y in (2026, 2036, 2046, 2056):
            nums[f"us_debt_{k}_{y}"] = round(L[k]["debt"][y], 4)
    good = L["good"]["debt"]; peak_year = max(range(2027, 2057), key=lambda y: good[y])
    nums["us_good_peak_year"] = peak_year; nums["us_good_peak"] = round(good[peak_year], 4)
    nums["us_base_rise_2055_2056"] = round(L["base"]["debt"][2056] - L["base"]["debt"][2055], 4)
    nums["us_bad_minus_base_over_base_minus_good_2056"] = round(
        (L["bad"]["debt"][2056] - L["base"]["debt"][2056]) / (L["base"]["debt"][2056] - L["good"]["debt"][2056]), 4)
    # the fiscal gap: the permanent primary tightening from FY2027, % of GDP, that returns FY2056 debt to its FY2026 level
    # on the No AI line (the engine's ai_gap, which the U.S. Fiscal Explorer's Productivity scenarios tab shows)
    nums["us_fiscal_gap"] = round(E.ai_gap(E.ai_case_spec("none")), 4)
    # the shock is CBO's TFP lever; "needed" is reported, like the shock itself, as extra real GDP growth a year
    nums["us_ai_tfp_shock"] = A.AI_PP
    nums["us_ai_gdp_gain"] = round(A.gdp_gain(A.AI_PP), 4)
    for nm, kw in (("good", dict(rates_coupled=False, disc="real")), ("base", dict(rates_coupled=True, disc="share2031")),
                   ("bad", dict(rates_coupled=True, disc="share2031", bad=True))):
        t = solve(lambda p: A.run(p, **kw)["debt"][2056], d26, 0, 6)
        nums[f"us_need_{nm}_tfp"] = round(t, 4)
        nums[f"us_need_{nm}"] = round(A.gdp_gain(t), 4)
    # CBO's rule: the 10-year rate rises 0.12 point by 2036 per 0.1 point of TFP growth
    nums["us_rate_rise_2036"] = round(A.AI_PP * 1.2, 4)
    nums["us_debt_feedback_bp"] = SC.ENDOG_BP
    # nonfarm business labor productivity: approximate -- all of the extra growth in that sector (0.76 of GDP), hours unchanged
    nums["us_nfb_productivity_gain_approx"] = round(nums["us_ai_gdp_gain"] / 0.76, 4)
    nums["us_nfb_productivity_level_approx"] = round(1.8 + nums["us_ai_gdp_gain"] / 0.76, 4)
    # realistic policy additions (half of CBO's four policy dials): average primary-deficit addition, % of GDP, FY2027-2056
    fe = E.effect_of(SC.POL)[0]
    add = [(fe["dOutTot"][y] - fe["dRevTot"][y]) / G[str(y)] * 100 for y in range(2027, 2057)]
    nums["us_realistic_policy_avg_pct_gdp"] = round(sum(add) / len(add), 4)
    # real GDP growth in the No AI line, 2026-2056 average (CBO's long-term baseline)
    real = {y: G[str(y)] / A.P[str(y)] for y in range(2026, 2057)}
    nums["us_real_gdp_growth_2026_2056"] = round(((real[2056] / real[2026]) ** (1 / 30) - 1) * 100, 4)
    # bad-case budget cost, bad minus base, primary balance change in % of GDP, FY2027-2056
    p = A.run(A.AI_PP, True, "share2031", bad=True)["parts"]
    cost = [p["ls_revenue"][y] - p["unemp_outlays"][y] - p["ls_outlays"][y] for y in range(2027, 2057)]
    # the Social Security part of it (lower wages -> lower benefits; + = a higher primary balance) and the wage path behind
    # it: the other countries' bad case swaps the U.S. Social Security part for their own pension response (countries.mjs)
    pension = [-p["ls_ss"][y] for y in range(2027, 2057)]
    wg = E._ai_ws_gap(1.0); wage = [wg[y] / E._comp_ws() for y in range(2027, 2057)]
    (OUT / "us_bad_case_cost.json").write_text(json.dumps({"hit": cost, "hit_pension": pension, "wage_gap": wage}))
    nums["us_bad_case_cost_2056"] = round(-cost[-1], 4)
    nums["us_bad_case_cost_ex_pensions_2056"] = round(-(cost[-1] - pension[-1]), 4)
    nums["us_bad_unemp_outlays_2056"] = round(p["unemp_outlays"][2056], 4)
    nums["us_bad_ls_revenue_2056"] = round(p["ls_revenue"][2056], 4)
    nums["us_bad_ls_outlays_2056"] = round(p["ls_outlays"][2056], 4)
    # Figure 2 data
    with open(OUT / "figure2_us_debt.csv", "w") as f:
        f.write("fiscal_year,no_ai,good,base,bad\n")
        for y in range(2024, 2057):
            f.write(f"{y}," + ",".join(f"{L[k]['debt'][y]:.3f}" for k in ("no_ai", "good", "base", "bad")) + "\n")
    return nums


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
