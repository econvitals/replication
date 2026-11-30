#!/usr/bin/env python3
"""rebuild.py: every number in the post that comes from data, rebuilt from the frozen inputs in data/.

Writes output/numbers.json (flat: metric -> value) and output/series/*.csv (what each figure plots).
    python rebuild.py            # or set PART5_DATA to another data folder (see refresh/)
"""
import csv, json, os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("PART5_DATA", ROOT / "data"))
OUT = ROOT / "output"; (OUT / "series").mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- loaders
def bea(name):
    rows = list(csv.DictReader(open(DATA / name)))
    return {r["period"]: {k: (float(v) if v else None) for k, v in r.items() if k != "period"} for r in rows}
Q, A = bea("bea_nipa_q.csv"), bea("bea_nipa_a.csv")
F = defaultdict(dict)
for r in csv.DictReader(open(DATA / "fred_series.csv")):
    F[r["series"]][r["date"]] = float(r["value"])
C30 = {r["month"]: r for r in csv.DictReader(open(DATA / "census_c30_private_sa_m.csv"))}
DEC = [r for r in csv.DictReader(open(DATA / "econvitals_decomposer_us10y.csv"))]

N = {}
def put(k, v, nd=4): N[k] = round(v, nd) if isinstance(v, float) else v

# ---------------------------------------------------------------- Figure 1: investment in three booms (percent of GDP)
def sh(q, codes): return 100 * sum(Q[q][c] or 0.0 for c in codes) / Q[q]["A191RC"]
TECH = ["B935RC", "C275RC", "C314RC"]          # computers, communication equipment, communication structures
AI = ["B935RC", "C275RC", "LA001282"]          # computers, communication equipment, data centers (Part 1's definition)
# Telecom and computers, 1991Q4-2000Q4. Imported share of the increase = change in net imports of computers,
# peripherals and parts (NIPA 4.2.5, annual) over the change in investment in the three categories (annual).
inv_ann = lambda y: sum(sum(Q[f"{y}Q{i}"][c] or 0.0 for c in TECH) for i in range(1, 5)) / 4
netimp = lambda y: A[str(y)]["B852RC"] - A[str(y)]["B850RC"]
tech_imp_share = (netimp(2000) - netimp(1991)) / (inv_ann(2000) - inv_ann(1991))
tech_up = sh("2000Q4", TECH) - sh("1991Q4", TECH)
# Housing, 2000Q4-2005Q4: residential investment; 10 percent imported (Part 1's import share for construction).
res_up = sh("2005Q4", ["A011RC"]) - sh("2000Q4", ["A011RC"])
# AI, 2023Q4 to the latest quarter: Part 1's import shares by type (computers 90, communication equipment 80, structures 10).
LASTQ = max(q for q in Q if Q[q]["LA001282"])
parts = {c: sh(LASTQ, [c]) - sh("2023Q4", [c]) for c in AI}
ai_imp = 0.9 * parts["B935RC"] + 0.8 * parts["C275RC"] + 0.1 * parts["LA001282"]
ai_up = sum(parts.values())
put("latest_quarter", LASTQ)
put("fig1_tech_domestic", tech_up * (1 - tech_imp_share)); put("fig1_tech_imported", tech_up * tech_imp_share)
put("fig1_housing_domestic", res_up * 0.9); put("fig1_housing_imported", res_up * 0.1)
put("fig1_ai_domestic", ai_up - ai_imp); put("fig1_ai_imported", ai_imp)
put("domestic_ratio_tech_vs_ai", N["fig1_tech_domestic"] / N["fig1_ai_domestic"]); put("domestic_ratio_housing_vs_ai", N["fig1_housing_domestic"] / N["fig1_ai_domestic"])
put("tech_import_share", tech_imp_share); put("ai_import_share", ai_imp / ai_up)
put("netimp_semis_telecom_2000_bn", (A["2000"]["LA001145"] + A["2000"]["LA001146"] - A["2000"]["LA001105"] - A["2000"]["LA001106"]) / 1000)
with open(OUT / "series/fig1.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["boom", "domestic", "imported"])
    for b in ("tech", "housing", "ai"): w.writerow([b, N[f"fig1_{b}_domestic"], N[f"fig1_{b}_imported"]])

# ---------------------------------------------------------------- Figure 2: jobs in each boom's industries
TECHJ = ["CES5051700001", "CES3133400001", "CES6054150001", "CES5051800001", "CES5051900001"]
def ch(ids, a, z): return sum(F[i][z] - F[i][a] for i in ids)
LASTM = max(F["PAYEMS"])
booms = {"tech": (TECHJ, ["CES2023700001"], "1991-12-01", "2000-12-01"),
         "housing": ([], ["CES2023610001", "CES2023800101"], "2001-01-01", "2005-12-01"),
         "ai": (TECHJ, ["CES2023620001", "CES2023800201", "CES2023700001", "CES3133500001"], "2023-12-01", LASTM)}
with open(OUT / "series/fig2.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["boom", "start", "end", "tech_thousands", "construction_thousands", "payrolls_at_start", "tech_pct", "construction_pct"])
    for b, (t, c, a, z) in booms.items():
        tk, ck, p0 = ch(t, a, z), ch(c, a, z), F["PAYEMS"][a]
        put(f"jobs_{b}_tech_k", tk); put(f"jobs_{b}_constr_k", ck); put(f"jobs_{b}_total_k", tk + ck)
        put(f"fig2_{b}_tech_pct", 100 * tk / p0); put(f"fig2_{b}_constr_pct", 100 * ck / p0); put(f"fig2_{b}_total_pct", 100 * (tk + ck) / p0)
        w.writerow([b, a, z, tk, ck, p0, N[f"fig2_{b}_tech_pct"], N[f"fig2_{b}_constr_pct"]])
put("latest_month_jobs", LASTM)

# ---------------------------------------------------------------- Figure 3: construction by type, 24 months, real
def c(m, col): return float(C30[m][col])
L = max(m for m in C30 if C30[m]["Total Private Construction"]); P = f"{int(L[:4]) - 2}{L[4:]}"
ppi = F["WPSFD43"] if "WPSFD43" in F else F["PPIDCS"]
def real(col_fn): return 100 * ((col_fn(L) / ppi[L]) / (col_fn(P) / ppi[P]) - 1)
cols = {"data_centers": "Data center", "power": "Power (inc. Gas and Oil)", "health": "Health care", "lodging": "Lodging",
        "educational": "Educational", "commercial": "Commercial (inc. Farm)", "factories": "Manufacturing",
        "single_family": "New single family", "multifamily": "New multifamily"}
with open(OUT / "series/fig3.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["type", "real_pct_change"])
    for k, col in cols.items():
        put(f"fig3_{k}", real(lambda m, col=col: c(m, col))); w.writerow([k, N[f"fig3_{k}"]])
    put("fig3_offices_ex_dc", real(lambda m: c(m, "Office") - c(m, "Data center"))); w.writerow(["offices_ex_dc", N["fig3_offices_ex_dc"]])
    put("fig3_improvements", real(lambda m: c(m, "Residential (inc. Improvements)") - c(m, "New single family") - c(m, "New multifamily")))
    w.writerow(["improvements", N["fig3_improvements"]])
put("constr_ex_dc_power_pct", real(lambda m: c(m, "Total Private Construction") - c(m, "Data center") - c(m, "Power (inc. Gas and Oil)")))
put("constr_latest_month", L); put("constr_base_month", P)
home = [N["fig3_single_family"], N["fig3_multifamily"], N["fig3_improvements"]]
put("home_building_min_fall", max(home)); put("home_building_max_fall", min(home))

# ---------------------------------------------------------------- housing starts and real house prices (text only)
hs = sorted(F["HOUST"].items())
put("starts_12m_avg_m", sum(v for _, v in hs[-12:]) / 12000); put("starts_avg_since_1959_m", sum(v for _, v in hs) / len(hs) / 1000)
pop = F["POPTHM"]; put("population_ratio_vs_1959", pop[max(pop)] / (sum(v for d, v in pop.items() if d[:4] == "1959") / 12))
hp, cpi = F["HPIPONM226S"], F["CPIAUCSL"]
rhp = {d: v / cpi[d] for d, v in hp.items() if d in cpi}
b = rhp["2000-01-01"]; rhp = {d: 100 * v / b for d, v in rhp.items()}
pk06 = max((d for d in rhp if d < "2009"), key=rhp.get); last = max(rhp)
put("real_hp_2006_peak", rhp[pk06]); put("real_hp_now", rhp[last]); put("real_hp_now_vs_2006_pct", 100 * (rhp[last] / rhp[pk06] - 1))
put("real_hp_latest_month", last)
with open(OUT / "series/housing_starts_prices.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date", "starts_12m_avg_millions", "real_house_price_jan2000_100"])
    for i in range(11, len(hs)):
        d = hs[i][0]; w.writerow([d, sum(v for _, v in hs[i - 11:i + 1]) / 12000, round(rhp[d], 3) if d in rhp else ""])

# ---------------------------------------------------------------- Figure 4: residential investment share of GDP
rs = {q: 100 * Q[q]["A011RC"] / Q[q]["A191RC"] for q in sorted(Q) if Q[q]["A011RC"]}
put("res_share_now", rs[max(rs)]); put("res_share_avg_since_1947", sum(rs.values()) / len(rs))
put("res_share_avg_since_1990", sum(v for q, v in rs.items() if q >= "1990") / len([1 for q in rs if q >= "1990"]))
put("housing_vs_ai_multiple", 0.9 * (N["res_share_avg_since_1947"] - N["res_share_now"]) / N["fig1_ai_domestic"])
put("housing_vs_ai_multiple_1990avg", 0.9 * (N["res_share_avg_since_1990"] - N["res_share_now"]) / N["fig1_ai_domestic"])
with open(OUT / "series/fig4_residential.csv", "w", newline="") as f:      # Figure 4: 1990 to the latest quarter
    w = csv.writer(f); w.writerow(["quarter", "residential_pct_gdp"]); [w.writerow([q, v]) for q, v in rs.items() if q >= "1990"]

# ---------------------------------------------------------------- interest rates
dec = {r["date"]: r for r in DEC}
def dv(date, k):
    d = max(x for x in dec if x <= date); return float(dec[d][k])
LD = max(dec)
for k in ("yield", "expected_path", "term_premium"):
    put(f"ytd_10y_{k}", dv(LD, k) - dv("2025-12-31", k))
    put(f"since2019_10y_{k}", dv(LD, k) - dv("2019-12-31", k))
    put(f"since_stock_peak_10y_{k}", dv(LD, k) - dv("2026-10-06", k))
put("decomposer_latest", LD)
# Figure 5: change in the 10-year yield and its two parts since 2025-12-31, at each month's last trading day and the latest day
months = sorted({d[:7] for d in dec if d > "2025-12-31"})
ends = [max(d for d in dec if d[:7] == m) for m in months]
with open(OUT / "series/fig5_rates.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date", "yield_change", "expected_path_change", "term_premium_change"])
    for d0 in ends:
        w.writerow([d0] + [round(dv(d0, k) - dv("2025-12-31", k), 4) for k in ("yield", "expected_path", "term_premium")])
up = F["DFEDTARU"]
hikes = [d for d in sorted(up) if d >= "2026-01-01" and up[d] > up[max(x for x in up if x < d)]]
put("hikes_2026_dates", ",".join(hikes)); put("fed_upper_now", up[max(up)])
tgt = F["DFEDTAR"]
put("cut_2001_bp", 100 * (max(v for d, v in tgt.items() if "2000-06" <= d <= "2001-01-02") - min(v for d, v in tgt.items() if "2003-01" <= d <= "2003-12")))
put("cut_2007_08_bp", 100 * (max(v for d, v in tgt.items() if "2007-08" <= d <= "2007-09-17") - up["2008-12-16"]))
debt = F["FYGFGDQ188S"]
put("debt_2019q4", debt["2019-10-01"]); put("debt_latest", debt[max(debt)]); put("debt_rise_since_2019", debt[max(debt)] - debt["2019-10-01"])
put("debt_rate_effect_pp", 0.025 * N["debt_rise_since_2019"])     # the post's rule of thumb: 2.5 basis points per point of GDP
dol = F["RTWEXBGS"]; vals = sorted(dol.values()); now = dol[max(dol)]
put("dollar_percentile_since_2006", 100 * sum(v <= now for v in vals) / len(vals)); put("dollar_vs_avg_pct", 100 * (now / (sum(vals) / len(vals)) - 1))

json.dump(N, open(OUT / "numbers.json", "w"), indent=1)
print(json.dumps(N, indent=1))
