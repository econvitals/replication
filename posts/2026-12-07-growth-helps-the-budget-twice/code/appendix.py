"""The online appendix of “Growth Helps the Budget Twice”: modeling a changing labor share.
Two approaches to labor's share of national income falling from 60.8 to 50 percent in a straight line by 2056:
  Econvitals    the engine as published: revenue falls; Social Security follows compensation through lag weights;
                Medicare, Medicaid and the rest follow CBO's Budgetary Feedback Model labor-share response
  revenue only  the same revenue; no program responds (they follow GDP, which does not change)
Part A (Appendix Figures 1-3; Figure 2's right panel has the labor share falling to 50 percent at once, in 2027): CBO's baseline, nothing else changed; interest rates 2 basis points higher per point of
debt/GDP above CBO's. Appendix Figure 4: the immediate fall's primary deficit and debt. Part B (Appendix Figure 5): the bad case at +0.5 point of GDP growth, both approaches, and the
extra growth each needs to bring 2056 debt back to its 2026 level."""
import csv
import engine as E

def main(OUT):
    S = E.bundle()["series"]; G = E.bundle()["gdp"]; A = E.bundle()["ai"]; YRS = E._sim_years()
    LS0, NI = float(A["labor_share_now"]), float(A["ni_gdp"])
    _out = E._ai_ls_outlays
    def rev_only(spec):
        E._ai_ls_outlays = lambda wg, dGDP, gm: (E._z(), E._z())
        try: return E.ai_case(spec)
        finally: E._ai_ls_outlays = _out
    def measures(r, ls_end):
        P = r.get("parts") or {}; out = {}
        for y in [YRS[0] - 2, YRS[0] - 1] + YRS:
            g = G[str(y)]
            if y < YRS[0]:
                rev = S["revenues_total"][str(y)] / g * 100; ss = S["social_security"][str(y)] / g * 100
            else:
                rev = (S["revenues_total"][str(y)] + r["eff"]["dRevTot"].get(y, 0.0)) / g * 100
                ss = S["social_security"][str(y)] / g * 100 + (P.get("ls_ss", {}).get(y, 0.0) if P else 0.0)
            ls = LS0 if (ls_end is None or y <= YRS[0]) else LS0 - (LS0 - ls_end) * min(1.0, (y - YRS[0]) / (YRS[-1] - YRS[0]))
            out[y] = dict(debt=r["debt"][y], primary=r["primary"][y], revenue=rev, ss=ss, ss_comp=ss / (ls * NI) * 100)
        return out
    spec = {"start": "cbo", "endog_bp": 2.0}; lsspec = dict(spec, ls_end=50.0, ls_year=YRS[-1])
    base_r = E.ai_case(spec)
    a, b, c = measures(base_r, None), measures(E.ai_case(lsspec), 50.0), measures(rev_only(lsspec), 50.0)
    keys = ["debt", "primary", "revenue", "ss", "ss_comp"]
    with open(OUT / "appendix_figures_1_3.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["fiscal_year"] + [f"{k}_{n}" for n in ("cbo", "econvitals", "revenue_only") for k in keys])
        for y in sorted(a): w.writerow([y] + [round(d[y][k], 3) for d in (a, b, c) for k in keys])
    # Appendix Figure 2, right: the labor share falls to 50 percent in 2027 and stays there
    wg = E._ai_ws_gap(1.0, 50.0, YRS[0] + 1); WC = float(A["ws_comp"])
    jspec = dict(spec, ls_end=50.0, ls_year=YRS[0] + 1)
    jb, jc = E.ai_case(jspec), rev_only(jspec)
    with open(OUT / "appendix_figure_2_immediate.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["fiscal_year", "labor_share", "ss_comp_cbo", "ss_comp_revenue_only", "ss_comp_econvitals"])
        for y in YRS:
            ls = LS0 + wg[y] / (NI * WC); ss0 = S["social_security"][str(y)] / G[str(y)] * 100
            w.writerow([y, round(ls, 3), round(ss0 / (LS0 * NI) * 100, 3), round(ss0 / (ls * NI) * 100, 3),
                        round((ss0 + jb["parts"]["ls_ss"][y]) / (ls * NI) * 100, 3)])
    # Appendix Figure 4: the same immediate fall (to 50 percent in 2027, then flat), primary deficit and debt
    with open(OUT / "appendix_figure_4.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["fiscal_year", "primary_cbo", "primary_econvitals", "primary_revenue_only", "debt_cbo", "debt_econvitals", "debt_revenue_only"])
        for y in YRS: w.writerow([y] + [round(r["primary"][y], 3) for r in (base_r, jb, jc)] + [round(r["debt"][y], 3) for r in (base_r, jb, jc)])
    # the latest year the labor share can reach 50 percent (straight line, then flat) and still leave the 2056 primary deficit below CBO's
    def ls_delta(Y): return E.ai_case(dict(spec, ls_end=50.0, ls_year=Y))["primary"][2056] - base_r["primary"][2056]
    t = E.ai_tfp_for_gdp(0.5)
    none = E.ai_case(E.ai_case_spec("none")); badE = E.ai_case(E.ai_case_spec("bad", t)); badR = rev_only(E.ai_case_spec("bad", t))
    with open(OUT / "appendix_figure_5.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["fiscal_year", "primary_realistic_baseline", "primary_bad_econvitals", "primary_bad_revenue_only",
                                       "debt_realistic_baseline", "debt_bad_econvitals", "debt_bad_revenue_only"])
        for y in sorted(none["debt"]): w.writerow([y] + [round(r["primary"][y], 3) for r in (none, badE, badR)] + [round(r["debt"][y], 3) for r in (none, badE, badR)])
    target = E.ai_target(E.ai_case_spec("none"))
    def bisect(f, lo=0.0, hi=5.0, n=60):
        for _ in range(n):
            m = (lo + hi) / 2
            if f(m) > 0: lo = m
            else: hi = m
        return (lo + hi) / 2
    need_e = E.ai_gdp_gain(bisect(lambda x: E.ai_case(E.ai_case_spec("bad", x))["debt"][2056] - target))
    need_r = E.ai_gdp_gain(bisect(lambda x: rev_only(E.ai_case_spec("bad", x))["debt"][2056] - target))
    y = 2056
    rev_gap = a[y]["revenue"] - b[y]["revenue"]; out_gap = rev_gap - (b[y]["primary"] - a[y]["primary"])
    n = {}
    for lab, d in (("cbo", a), ("econvitals", b), ("revonly", c)):
        for k in keys:
            n[f"apx_{k}_{lab}_2056"] = round(d[2056][k], 4)
    n["apx_ss_comp_2026"] = round(a[2026]["ss_comp"], 4)
    n["apx_offset_pct_2056"] = round(out_gap / rev_gap * 100, 2)
    n["apx_bad_debt_2056_econvitals"] = round(badE["debt"][y], 3); n["apx_bad_debt_2056_revonly"] = round(badR["debt"][y], 3)
    n["apx_realistic_debt_2056"] = round(none["debt"][y], 3)
    n["apx_bad_need_econvitals"] = round(need_e, 4); n["apx_bad_need_revonly"] = round(need_r, 4)
    n["apx_imm_primary_delta_2056"] = round(jb["primary"][2056] - base_r["primary"][2056], 4)
    n["apx_imm_debt_delta_2056"] = round(jb["debt"][2056] - base_r["debt"][2056], 4)
    n["apx_ls2050_primary_delta_2056"] = round(ls_delta(2050), 4)
    n["apx_ls2051_primary_delta_2056"] = round(ls_delta(2051), 4)
    return n
