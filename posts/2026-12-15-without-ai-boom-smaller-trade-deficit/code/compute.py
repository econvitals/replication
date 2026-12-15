"""Every number in the post, rebuilt from the frozen inputs in data/ and raw/ (run code/ranges.py first; run_all.py does).
Writes out/facts.json, a flat {metric: value} file that verify.py checks against expected.csv. Standard library only.
"""
import csv, json, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, RAW, OUT = ROOT / "data", ROOT / "raw", ROOT / "out"
OUT.mkdir(exist_ok=True)
F = {}
R = json.load(open(DATA / "ranges.json"))
M = R["methods"]
A = {r["period"]: r for r in csv.DictReader(open(DATA / "trade_annual_pct_gdp.csv"))}
FACTS = json.load(open(DATA / "facts.json"))
fl = float

# ---------------------------------------------------------------- the trade deficit and data-center goods (BOP basis)
F["deficit_2026"] = -fl(A["2026 YTD"]["tb"])
F["deficit_2024"] = -fl(A["2024"]["tb"]); F["deficit_2025"] = -fl(A["2025"]["tb"])
F["dc_deficit_2026"] = -fl(A["2026 YTD"]["dc"])
F["dc_deficit_2015_19"] = statistics.mean(-fl(A[str(y)]["dc"]) for y in range(2015, 2020))
F["static_base"] = M["static"]["default"]["deficit"]
F["static_min"] = R["summary"]["static"]["min"]; F["static_max"] = R["summary"]["static"]["max"]
years = [p for p in A if p.isdigit()]
def smallest_since(d):
    """the latest full year whose deficit was at least as small as d (None if never)"""
    ys = [int(y) for y in years if -fl(A[y]["tb"]) <= d + 1e-9]
    return max(ys) if ys else None
F["since_1p75"] = smallest_since(1.75)
F["ex_dc_2026"] = -fl(A["2026 YTD"]["ex_dc"])
exdc_hist = [-fl(A[y]["ex_dc"]) for y in years if A[y]["ex_dc"] and int(y) >= 1999]
F["ex_dc_2026_below_all_since_1999"] = int(F["ex_dc_2026"] < min(exdc_hist))
F["ex_dc_first_year"] = min(int(y) for y in years if A[y]["ex_dc"])
F["goods_ex_dc_2026"] = -FACTS["trade"]["ytd_goods_ex_dc"]
gx = [-fl(A[y]["goods_ex_dc"]) for y in years if A[y]["goods_ex_dc"] and int(y) >= 1999]
F["goods_ex_dc_2026_below_all_since_1999"] = int(F["goods_ex_dc_2026"] < min(gx))
# Figure 3: the part due to the boom by year (data-center deficit above its 2015–19 average, from 2023)
for p in ("2023", "2024", "2025", "2026 YTD"):
    F[f"fig3_boom_{p[:4]}"] = max(0.0, -fl(A[p]["dc"]) - F["dc_deficit_2015_19"])

# ---------------------------------------------------------------- exports and imports
tr = M["trade"]; per = tr["per_pct_dollar"]["central"]
F["dollar_needed_pct"] = (F["deficit_2026"] - F["static_base"]) / per
F["exports_fall_pct"] = 0.75 * F["dollar_needed_pct"]
F["imports_rise_pct"] = 0.75 * 0.30 * F["dollar_needed_pct"]
F["trade_base"] = tr["default"]["deficit"]
F["trade_base_minus_static"] = F["trade_base"] - F["static_base"]
F["trade_all_min"] = min(c["deficit"] for c in tr["combos"]); F["trade_all_max"] = max(c["deficit"] for c in tr["combos"])
F["trade_fig1_min"] = R["summary"]["trade"]["min"]; F["trade_fig1_max"] = R["summary"]["trade"]["max"]
F["trade_dollar_options"] = sorted({c["dollar_change_pct"] for c in tr["combos"]}) == [-4, -2, 0, 2, 4]
F["income_imports_pct_gdp"] = 0.6 * tr["income_import_share"]
dol = [(r["month"], fl(r["real_broad_2006eq100"])) for r in csv.DictReader(open(DATA / "dollar_real_broad_monthly.csv")) if r["real_broad_2006eq100"]]
avg = lambda y0, y1: statistics.mean(v for m, v in dol if y0 <= m[:4] <= y1)
F["dollar_2026"] = avg("2026", "2026"); F["dollar_2023_24"] = avg("2023", "2024")
F["dollar_2026_pct_vs_2023_24"] = 100 * (F["dollar_2026"] / F["dollar_2023_24"] - 1)
F["dollar_2026_pctile_since_1990"] = 100 * sum(v < F["dollar_2026"] for m, v in dol if m >= "1990") / sum(1 for m, v in dol if m >= "1990")

# ---------------------------------------------------------------- saving and investment
SI = {r["period"]: r for r in csv.DictReader(open(DATA / "saving_investment_annual_pct_gdp.csv"))}
F["investment_min_2019_26"] = min(fl(SI[p]["I"]) for p in ("2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026 YTD") if p in SI)
F["investment_max_2019_26"] = max(fl(SI[p]["I"]) for p in ("2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026 YTD") if p in SI)
F["investment_min_2022_26"] = min(fl(SI[p]["I"]) for p in ("2022", "2023", "2024", "2025", "2026 YTD"))
F["investment_max_2022_26"] = max(fl(SI[p]["I"]) for p in ("2022", "2023", "2024", "2025", "2026 YTD"))
dcq = list(csv.DictReader(open(RAW / "si_charts/dc_investment_share.csv")))
dcy = lambda y: statistics.mean(fl(r["total"]) for r in dcq if r["date"][:4] == y)
F["dc_invest_2022"] = dcy("2022"); F["dc_invest_2026"] = dcy("2026")
F["dc_invest_2015_19"] = statistics.mean(fl(r["total"]) for r in dcq if "2015" <= r["date"][:4] <= "2019")
tips = [(r["date"], fl(r["value"])) for r in csv.DictReader(open(RAW / "fred/DFII10.csv")) if r["value"] not in ("", ".")]
F["real10_2022"] = statistics.mean(v for d, v in tips if d[:4] == "2022"); F["real10_2026"] = statistics.mean(v for d, v in tips if d[:4] == "2026")
F["real10_2023q4"] = statistics.mean(v for d, v in tips if d[:7] in ("2023-10", "2023-11", "2023-12"))
WI = json.load(open(RAW / "whatif_rg10.json")); qi = [WI["dates"].index(q) for q in ("2026Q1", "2026Q2", "2026Q3")]
F["frbus_rg10_backward"] = statistics.mean(WI["rg10_effect"]["var|75|0|on"][i] for i in qi)
F["frbus_rg10_forward"] = statistics.mean(WI["rg10_effect"]["mcap|75|0|on"][i] for i in qi)
P1 = json.load(open(RAW / "frbus_post_runs.json")); qj = [P1["index"].index(q) for q in ("2026Q1", "2026Q2", "2026Q3")]
cr = lambda run: -statistics.mean(P1["runs"][run]["eff"]["res"][i] + P1["runs"][run]["eff"]["bfio"][i] for i in qj)
F["frbus_crowdin_backward"] = cr("B_s75"); F["frbus_crowdin_forward"] = cr("C0_s75")
si = M["si"]; H = si["H"]
F["wealth_1c_pct_gdp"] = H / 100
base = next(c for c in si["combos"] if c["wealth_cents"] == 1 and c["business_offset"] and c["crowd_in"] == 0.15)
three = next(c for c in si["combos"] if c["wealth_cents"] == 3 and c["business_offset"] and c["crowd_in"] == 0.15)
F["si_dI"] = -base["dI"]; F["si_dSI"] = base["dSI"]; F["si_base"] = base["deficit"]; F["si_3c"] = three["deficit"]
BS = json.load(open(RAW / "business_saving_profits.json"))
prof = {r["period"]: r for r in BS["profits"]}
F["business_saving_2022"] = prof["2022"]["Business gross saving / GDP"]; F["business_saving_2026"] = prof["2026 YTD"]["Business gross saving / GDP"]
F["undistributed_2022"] = prof["2022"]["Undistributed profits / GDP"]; F["undistributed_2026"] = prof["2026 YTD"]["Undistributed profits / GDP"]
pr = BS["profit_ratios_annual"]; und = {int(y): v["profit_share"] * (1 - v["tax_rate"] / 100) * v["retention"] / 100 for y, v in pr.items()}
F["undistributed_highest_since"] = max(y for y in und if y < 2026 and und[y] >= und[2026])
pi = BS["profits_industry"]
F["ai_industry_profits_2022"] = pi["Computer and electronic products"]["2022 % GDP"] + pi["Information"]["2022 % GDP"]
F["ai_industry_profits_2026h1"] = pi["Computer and electronic products"]["2026 H1 % GDP"] + pi["Information"]["2026 H1 % GDP"]
# Figure 5 (the waterfall): data-center investment step, other investment, denominator, the two saving lines, the results
dI_dc = F["dc_invest_2026"] - F["dc_invest_2015_19"]
F["fig5_dc_step"] = -dI_dc; F["fig5_other_inv"] = 0.15 * dI_dc
F["fig5_household_1c"] = -H / 100; F["fig5_business"] = H / 100; F["fig5_household_3c_extra"] = -2 * H / 100

# ---------------------------------------------------------------- global (Korea, Taiwan, East Asia and Mexico; Table 1)
def own_gdp_share(cc):
    ex = {r["date"]: fl(r[f"imf_sta:EXPORTS/{cc}"]) for r in csv.DictReader(open(RAW / f"imf/imf_sta_EXPORTS_{cc}_20261209.csv"))}
    im = {r["date"]: fl(r[f"imf_sta:IMPORTS/{cc}"]) for r in csv.DictReader(open(RAW / f"imf/imf_sta_IMPORTS_{cc}_20261209.csv"))}
    gdp = {r["date"][:4]: fl(r[f"imf:NGDPD/{cc}"]) for r in csv.DictReader(open(RAW / f"imf/imf_NGDPD_{cc}_20261209.csv"))}
    months = [d for d in ex if d[:4] == "2026" and d in im and int(d[5:7]) <= 8]
    return 100 * sum(ex[d] - im[d] for d in months) * 12 / len(months) / 1e9 / gdp["2026"]
F["korea_surplus_own_gdp"] = own_gdp_share("KOR"); F["taiwan_surplus_own_gdp"] = own_gdp_share("TWN")
EA = {r["period"]: r for r in csv.DictReader(open(DATA / "east_asia_goods_balances_pct_usgdp.csv"))}
F["ea_exchina_rise_2019_26"] = fl(EA["2026 YTD"]["ex China and Hong Kong"]) - fl(EA["2019"]["ex China and Hong Kong"])
F["tk_rise_2019_26"] = fl(EA["2026 YTD"]["Taiwan and Korea"]) - fl(EA["2019"]["Taiwan and Korea"])
for p in ("2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026 YTD"):
    F[f"fig6_total_{p[:4]}"] = fl(EA[p]["EA11 + Mexico"])
C = {r["key"]: r for r in csv.DictReader(open(RAW / "imf/composition_change.csv"))}
def grp(keys, col):
    g = lambda c: sum(fl(C[k][c]) for k in keys)
    tot = fl(EA["2025"][col]) - fl(EA["2019"][col]); ai, en = g("d_ai_narrow"), g("d_energy")
    return {"ai": ai, "en": en, "else": tot - ai - en, "tot": tot, "n26": fl(EA["2026 YTD"][col]) - fl(EA["2025"][col])}
ALL = grp(["EAST_ASIA_11_2019_2025", "MEX_2019_2025"], "EA11 + Mexico"); CH = grp(["CHN_HKG_2019_2025"], "China and Hong Kong")
for k in ALL:
    F[f"t1_all_{k}"] = ALL[k]; F[f"t1_china_{k}"] = CH[k]; F[f"t1_else_{k}"] = ALL[k] - CH[k]
gl = M["global"]
F["global_dc_rise_2025"] = gl["rise"]["included|measured through 2025"]; F["global_dc_rise_2026"] = gl["rise"]["included|estimated through 2026"]
F["global_half"] = F["global_dc_rise_2026"] / 2; F["global_half_deficit"] = F["deficit_2026"] - F["global_half"]
F["global_min"] = R["summary"]["global"]["min"]; F["global_max"] = R["summary"]["global"]["max"]; F["global_base"] = R["summary"]["global"]["default"]

# ---------------------------------------------------------------- FRB/US (Table 2)
fr = M["frbus"]
F["frbus_central"] = fr["default"]["deficit"]; F["frbus_min"] = R["summary"]["frbus"]["min"]; F["frbus_max"] = R["summary"]["frbus"]["max"]
F["frbus_n_runs"] = len(fr["combos"])
for c in fr["combos"]:
    src = "base" if c["source"] == "Base" else "larger"
    F[f"t2_{src}_{c['fed']}_{c['dollar']}_{c['expectations'].split('-')[0]}"] = -c["effect"]

# ---------------------------------------------------------------- gold and energy (Figure 7)
gold = {int(r["year"]): fl(r["value"]) for r in csv.DictReader(open(RAW / "gold_net_exports_chartbook.csv")) if int(r["year"]) < 2026}
qb = {r["quarter"]: r for r in csv.DictReader(open(RAW / "quarterly_components_bop.csv"))}
q26 = [qb[q] for q in ("2026Q1", "2026Q2", "2026Q3")]
F["gold_2026"] = 100 * sum(fl(r["gold_bal"]) for r in q26) / sum(fl(r["gdp_q_mn"]) for r in q26)
F["gold_prev_high"] = max(gold.values()); F["gold_prev_high_year"] = max(gold, key=gold.get)
F["gold_ratio_to_prev_high"] = F["gold_2026"] / F["gold_prev_high"]; F["gold_first_year"] = min(gold)
F["gold_net_imports_2025q1_bn"] = -fl(qb["2025Q1"]["gold_bal"]) / 1000
dest = json.load(open(RAW / "census_gold_exports_by_country_2026.json"))
tot = dest["total_bn"]
for k, v in dest["by_country_bn"].items():
    F[f"gold_dest_share_{k.lower().replace(' ', '_')}"] = 100 * v / tot
E = json.load(open(RAW / "eia_energy_trade_value.json")); PN = json.load(open(RAW / "petroleum_nipa.json"))
gdpA = {int(y): v["gdp"] / 1000 for y, v in PN["annual"].items() if "gdp" in v}
gdp26 = sum(PN["q2026"][k]["gdp"] for k in ("2026Q1", "2026Q2", "2026Q3")) / 3 / 1000 * 0.75
en = {int(d[:4]): 100 * v / 1000 / gdpA[int(d[:4])] for d, v in E["TENIVUS.A"].items()}
en[2026] = 100 * sum(v for d, v in E["TENIVUS.M"].items() if d[:4] == "2026" and int(d[5:7]) <= 9) / 1000 / gdp26
F["energy_2026"] = en[2026]; F["energy_2023_25"] = statistics.mean(en[y] for y in (2023, 2024, 2025))
F["energy_excess"] = F["energy_2026"] - F["energy_2023_25"]
F["gold_plus_energy_excess"] = F["gold_2026"] + F["energy_excess"]

# ---------------------------------------------------------------- Figure 1 (the summary chart)
for k in ("static", "trade", "si", "global", "frbus"):
    s = R["summary"][k]; F[f"fig1_{k}_min"] = s["min"]; F[f"fig1_{k}_max"] = s["max"]; F[f"fig1_{k}_base"] = s["default"]
F["fig1_base_min_adjusting"] = min(R["summary"][k]["default"] for k in ("trade", "si", "global", "frbus"))
F["fig1_base_max_adjusting"] = max(R["summary"][k]["default"] for k in ("trade", "si", "global", "frbus"))

F["tk_minus_exchina"] = F["tk_rise_2019_26"] - F["ea_exchina_rise_2019_26"]
F["gold_dest_top3_share"] = sum(F[f"gold_dest_share_{k}"] for k in ("switzerland", "united_kingdom", "hong_kong"))
F["energy_minus_gold"] = F["energy_excess"] - F["gold_2026"]
json.dump(F, open(OUT / "facts.json", "w"), indent=1)
print(f"compute: {len(F)} numbers -> out/facts.json")
