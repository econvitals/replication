"""Every computed number in “Growth Helps the Budget Twice” (Econvitals Occasional Post, December 7, 2026).

Two engines:
  * code/cbo_tool.py — CBO's rules-of-thumb tool (How Changes in Economic Conditions Might Affect the Federal Budget:
    2026 to 2036, CBO publication 61914): CBO's own run with total factor productivity (TFP) growth 0.5 percentage
    point higher in every year 2026–2036, scaled linearly to other sizes. Used for Tables 1 and 2 and the CBO section.
  * code/engine.py — the Econvitals U.S. Fiscal Explorer's engine (its Productivity scenarios tab, functions ai_*),
    on CBO's February 2026 baseline. Used for the algebra example, Figure 1 and Table 4.
"""
import csv, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine as E, cbo_tool as P
OUT = HERE.parent / "output"


def bisect(f, lo, hi, n=80):
    """Root of a function that is positive below the root and not above it."""
    for _ in range(n):
        m = (lo + hi) / 2
        if f(m) > 0: lo = m
        else: hi = m
    return (lo + hi) / 2


def cbo_section(nums):
    b = P._load(P.HERE / "productivity_flat_budget.csv"); e = P._load(P.HERE / "productivity_flat_econ.csv")
    S = E.bundle()["series"]
    # the TFP increase at which debt/GDP is the same in 2035 and 2036
    pp = bisect(lambda x: (lambda d: d[-1] - d[-2])(P.scenario("productivity", x)["debt_pct"]), 0.0, 3.0)
    ni0 = S["net_interest"]["2036"]; dni = P._K(b, "Subtotal, net interest")[-1] / 0.5
    g0 = P._K(e, "Real GDP growth in February"); g1 = P._K(e, "Real GDP growth in user")
    r0 = P._K(e, "10-year Treasury notes in February"); r1 = P._K(e, "10-year Treasury notes in user")
    rows = []
    for key, x in (("cbo", 0.0), ("cap", 0.5), ("extrap", pp)):
        s = P.scenario("productivity", x); G1 = s["gdp_scen"][-1]; defl = -s["deficit_level"][-1]
        v = {"tfp": x, "gdp_growth_2027_36": sum(g0[1:]) / 10 + x / 0.5 * sum(a - c for a, c in zip(g1[1:], g0[1:])) / 10,
             "rate10_2036": r0[-1] + x / 0.5 * (r1[-1] - r0[-1]), "debt_2035": s["debt_pct"][-2], "debt_2036": s["debt_pct"][-1],
             "debt_change_2035_2036": s["debt_pct"][-1] - s["debt_pct"][-2], "deficit_2036": defl / G1 * 100,
             "primary_2036": (defl - (ni0 + x * dni)) / G1 * 100}
        for k, val in v.items(): nums[f"t1_{key}_{k}"] = round(val, 4)
        rows.append({"case": key, **{k: round(val, 4) for k, val in v.items()}})
    with open(OUT / "table1_cbo_rule_of_thumb.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    nums["cbo_extra_gdp_growth"] = round(nums["t1_extrap_gdp_growth_2027_36"] - nums["t1_cbo_gdp_growth_2027_36"], 4)
    nums["cbo_extra_rate_2036"] = round(nums["t1_extrap_rate10_2036"] - nums["t1_cbo_rate10_2036"], 4)
    # Table 2: the 2036 primary deficit, piece by piece, in the extrapolated case
    s = P.scenario("productivity", pp); G0 = P.GDP_FY[-1]; G1 = s["gdp_scen"][-1]
    dRev = P._K(b, "Changes in revenues")[-1] / 0.5 * pp; dMand = P._K(b, "mandatory outlays")[-1] / 0.5 * pp
    t2 = [("primary_base", S["primary_deficit"]["2036"] / G0 * 100)]
    parts = {}
    for c in ("social_security", "medicare_net", "medicaid_chip_subsidies", "other_mandatory"):
        v = S[c]["2036"]; parts[c] = v / G1 * 100 - v / G0 * 100
    parts["added_mandatory"] = dMand / G1 * 100
    mand = sum(parts.values())
    D = S["discretionary"]["2036"]; disc = D / G1 * 100 - D / G0 * 100
    R = S["revenues_total"]["2036"]; rev = -((R + dRev) / G1 * 100 - R / G0 * 100)
    t2 += [("mandatory", mand)] + list(parts.items()) + [("discretionary", disc), ("revenue", rev), ("primary_faster", t2[0][1] + mand + disc + rev)]
    for k, v in t2: nums[f"t2_{k}"] = round(v, 4)
    nums["t2_gdp_larger_pct"] = round((G1 / G0 - 1) * 100, 4)
    nums["t2_mand_cents_per_dollar"] = round(dMand / (G1 - G0) * 100, 4)
    nums["t2_rev_cents_per_dollar"] = round(dRev / (G1 - G0) * 100, 4)
    nums["t2_rev_avg_cents"] = round(R / G0 * 100, 4)
    with open(OUT / "table2_primary_deficit_pieces.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["piece", "percent_of_gdp"]); w.writerows([(k, round(v, 4)) for k, v in t2])
    # carried past 2036 on CBO's long-term rules (the Explorer engine, CBO start, no debt feedback), 1.0 point of GDP growth
    t = E.ai_tfp_for_gdp(1.0)
    A = E.ai_case({"start": "cbo", "endog_bp": 0.0, "tfp": t, "rate_pct": 100.0, "rate_flat": 0.0, "disc": "cbo", "labor": 0.0})
    nums["after2036_debt_2036"] = round(A["debt"][2036], 4); nums["after2036_debt_2056"] = round(A["debt"][2056], 4)
    nums["after2036_debt_change_2036_2056"] = round(A["debt"][2056] - A["debt"][2036], 4)
    nums["after2036_primary_2056"] = round(A["primary"][2056], 4)
    # the algebra claim: 1 point faster GDP growth and higher rates (above) vs 2 points faster nominal growth alone
    G = E.bundle()["gdp"]; d = S["debt_held_public"]["2026"] / G["2026"]
    for y in range(2027, 2057):
        i = S["net_interest"][str(y)] / S["debt_held_public"][str(y - 1)]; gn = G[str(y)] / G[str(y - 1)] - 1
        d = d * (1 + i) / (1 + gn + 0.02) + S["primary_deficit"][str(y)] / G[str(y)]
    nums["algebra_growth_only_debt_2056"] = round(d * 100, 4)
    nums["algebra_both_minus_growth_only_2056"] = round(A["debt"][2056] - d * 100, 4)
    nums["cbo_debt_2056"] = round(S["debt_held_public"]["2056"] / G["2056"] * 100, 4)


def scenarios(nums):
    base = E.ai_case_spec("none"); target = E.ai_target(base)
    nums["target_debt_2026"] = round(target, 4)
    def need(spec, f):
        if f(E.ai_case(dict(spec, tfp=0.0))) <= 0: return 0.0
        return bisect(lambda t: f(E.ai_case(dict(spec, tfp=t))), 0.0, 5.0, 45)
    crit = {"stable2056": lambda r: r["debt"][2056] - r["debt"][2055],
            "back2026": lambda r: r["debt"][2056] - target,
            "stable2036": lambda r: r["debt"][2036] - r["debt"][2035]}
    rows, allv = [], []
    for rp in (0.0, 50.0, 100.0):
        for disc, lab, name in (("real", 0.0, "real"), (2031, 0.0, "share2031"), (2031, 1.0, "share2031_labor")):
            spec = dict(base, rate_pct=rp, rate_flat=0.0, disc=disc, labor=lab)
            row = {"rate_pct_of_cbo_rule": rp, "discretionary": name}
            for k, f in crit.items():
                t = need(spec, f); row[k] = round(E.ai_gdp_gain(t), 4); allv.append(row[k])
                nums[f"t4_r{int(rp)}_{name}_{k}"] = row[k]
            rows.append(row)
    with open(OUT / "table4_growth_needed.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    nums["t4_min"] = round(min(allv), 4); nums["t4_max"] = round(max(allv), 4); nums["t4_cells"] = len(allv)
    for c, col in (("stable2056", "stable2056"), ("back2026", "back2026"), ("stable2036", "stable2036")):
        vals = [r[col] for r in rows]; nums[f"t4_{c}_min"] = min(vals); nums[f"t4_{c}_max"] = max(vals)
    # the three definitions in order, easiest to hardest, in every row (the text's "ranging from ... to ...")
    nums["t4_rows_out_of_order"] = sum(1 for r in rows if not (r["stable2056"] <= r["back2026"] <= r["stable2036"]))
    nums["good"] = nums["t4_r0_real_back2026"]; nums["base"] = nums["t4_r100_share2031_back2026"]; nums["bad"] = nums["t4_r100_share2031_labor_back2026"]
    # the realistic starting point's policy add-on (half of four policy changes), percent of GDP
    G = E.bundle()["gdp"]; r_, o_ = E._ai_start_tot("realistic", 1.0)
    sh = {y: (o_[y] - r_[y]) / G[str(y)] * 100 for y in r_}
    nums["realistic_add_avg_2027_2056"] = round(sum(sh[y] for y in range(2027, 2057)) / 30, 4)
    nums["debt_feedback_bp"] = E.ai_case_spec("none")["endog_bp"]
    # Figure 1: the realistic baseline and the base case at the growth that returns debt to its 2026 level in 2056
    tb = bisect(lambda t: E.ai_case(E.ai_case_spec("base", t))["debt"][2056] - target, 0.0, 5.0, 45)
    N = E.ai_case(base); B = E.ai_case(E.ai_case_spec("base", tb))
    with open(OUT / "figure1_debt_primary.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["fiscal_year", "debt_realistic_baseline", "debt_base_case", "primary_realistic_baseline", "primary_base_case"])
        for y in sorted(N["debt"]): w.writerow([y] + [round(v, 4) for v in (N["debt"][y], B["debt"][y], N["primary"][y], B["primary"][y])])
    nums["fig1_base_gdp"] = round(E.ai_gdp_gain(tb), 4)
    nums["fig1_rate_rise_2036"] = round(E._ai()["rate_per_tfp"] * tb, 4)
    nums["fig1_baseline_debt_2056"] = round(N["debt"][2056], 4); nums["fig1_base_debt_2056"] = round(B["debt"][2056], 4)
    pk = max(range(2027, 2057), key=lambda y: B["debt"][y]); nums["fig1_base_peak_year"] = pk; nums["fig1_base_peak"] = round(B["debt"][pk], 4)
    # "This would require the economy to grow at a 3.3 percent annual rate over the next decade": the base case's real GDP,
    # fiscal 2026 to 2036, average annual growth (nominal GDP over CBO's GDP price index)
    Gd, Pi = E.bundle()["gdp"], E.bundle()["indexes"]["gdp_price"]
    real = lambda y: (B["gdp"][y] if y in B["gdp"] else Gd[str(y)]) / Pi[str(y)]
    nums["fig1_base_real_growth_2026_2036"] = round(((real(2036) / real(2026)) ** (1 / 10) - 1) * 100, 4)
    nums["fig1_base_first_surplus_year"] = min(y for y in range(2027, 2057) if B["primary"][y] < 0)
    # the Explorer's own panel at its default (0.5 point of GDP growth) gives the same three "growth needed" figures
    p = E.ai_panel({"gdp_pp": 0.5})
    for l in p["lines"]:
        if l["key"] != "none": nums[f"panel_needed_{l['key']}"] = round(l["needed"], 4)


def christmas(nums):
    d = json.loads((HERE.parent / "data" / "boston_christmas_high.json").read_text())
    v = [float(x) for x in d["highs"].values()]
    nums["boston_share_55_or_more"] = round(sum(x >= 55 for x in v) / len(v) * 100, 4)
    nums["boston_years"] = len(v)


def main():
    OUT.mkdir(exist_ok=True)
    nums = {}
    cbo_section(nums); scenarios(nums); christmas(nums)
    return nums
