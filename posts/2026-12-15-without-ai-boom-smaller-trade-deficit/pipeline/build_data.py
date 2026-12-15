"""Assemble every series the R2 of “AI boom trade deficit” uses → data/*.csv and data/facts.json.

Inputs (raw/, copied from the earlier studies so this folder reruns on its own):
  ita_long.csv, nipa_long.csv, panel_*.csv   — Desk/Research/Saving-Investment-AI-Boom (BEA API, 2026-12-09)
  quarterly_components_bop.csv, attribution.json, monthly_balances.csv
                                              — Desk/Research/Data-Center-Imports (2026Q3 = FT-900 on a BOP basis)
  frbus_post_runs.json                        — Desk/Research/Data-Center-Investment/History-2023-2026 (Part 1 runs)
  census_dc_monthly.json, imf/*               — the Economic Briefing of 2026-12-09 (Census end-use, IMF IMTS/WEO)
  fred/*.csv                                  — fetched here (monthly goods trade, the dollar)
Run: ~/.venvs/chartbook/bin/python -I code/build_data.py   (from this folder)
"""
import csv, json, glob, math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / "raw", ROOT / "data"
DATA.mkdir(exist_ok=True)
F = {}  # facts

def q_of(date):  # '2026-04-01' -> '2026Q2'
    y, m = int(date[:4]), int(date[5:7]); return f"{y}Q{(m - 1) // 3 + 1}"

# ---------- quarterly BOP trade, $mn per quarter ----------
ita = defaultdict(dict)
for r in csv.DictReader(open(RAW / "ita_long.csv")):
    ita[r["indicator"]][q_of(r["date"])] = float(r["value"])
DC_X = ["ExpGdsComp", "ExpGdsCompAccPeriAndParts", "ExpGdsSemiconductors", "ExpGdsTelecomEquip"]
DC_M = ["ImpGdsComp", "ImpGdsCompAccPeriAndParts", "ImpGdsSemiconductors", "ImpGdsTelecomEquip"]

nipa = defaultdict(dict)
for r in csv.DictReader(open(RAW / "nipa_long.csv")):
    nipa[(r["table"], r["freq"], r["SeriesCode"])][r["TimePeriod"]] = float(r["value"])
gdp_q = {k: v / 4 for k, v in nipa[("T10105", "Q", "A191RC")].items()}  # SAAR $mn -> quarterly $mn
gdp_a = nipa[("T10105", "A", "A191RC")]

Q = {}
for q, tb in ita["BalGdsServ"].items():
    row = {"tb": tb, "goods": ita["BalGds"][q], "services": ita["BalServ"][q], "gdp": gdp_q[q],
           "x_gs": ita["ExpGdsServ"][q], "m_gs": ita["ImpGdsServ"][q], "x_g": ita["ExpGds"][q], "m_g": ita["ImpGds"][q]}
    if q in ita["ImpGdsComp"]:
        row["dc_x"] = sum(ita[k][q] for k in DC_X); row["dc_m"] = sum(ita[k][q] for k in DC_M)
        row["dc"] = row["dc_x"] - row["dc_m"]
        row["gold"] = ita["ExpGdsNonmonetaryGold"][q] - ita["ImpGdsNonmonetaryGold"][q]
    Q[q] = row
# 2026Q3 from the imports study (FT-900 September less June YTD, put on a BOP basis)
for r in csv.DictReader(open(RAW / "quarterly_components_bop.csv")):
    if r["quarter"] == "2026Q3":
        g = float(r["gdp_q_mn"])
        goods = float(r["total_bal"]) - float(r["services_bal"])
        Q["2026Q3"] = {"tb": float(r["total_bal"]), "goods": goods, "services": float(r["services_bal"]), "gdp": gdp_q.get("2026Q3", g),
                       "dc_x": float(r["dc_x"]), "dc_m": float(r["dc_m"]), "dc": float(r["dc_bal"]), "gold": float(r["gold_bal"])}
qs = sorted(Q)
assert qs[-1] == "2026Q3", qs[-1]

# FRB/US effects (Part 1 runs), 2023Q1..2026Q4; nx/ca are percent-of-GDP differences, boom minus no boom
runs = json.load(open(RAW / "frbus_post_runs.json"))
idx = runs["index"]
def eff(run, var):
    return dict(zip(idx, runs["runs"][run]["eff"][var]))
RUNS = {"central": "B_s75", "imp50": "B_s50", "imp85": "B_s85", "build_only": "A_s75",
        "fwd": "C0_s75", "fwd_prod": "C_s75"}

def pct(num, den): return 100 * num / den
qrows = []
dc22 = sum(Q[f"2022Q{i}"]["dc"] for i in range(1, 5)) / sum(Q[f"2022Q{i}"]["gdp"] for i in range(1, 5))
for q in qs:
    r = Q[q]; o = {"quarter": q, "tb": pct(r["tb"], r["gdp"]), "goods": pct(r["goods"], r["gdp"])}
    if "dc" in r:
        o["dc"] = pct(r["dc"], r["gdp"]); o["ex_dc"] = o["tb"] - o["dc"]; o["goods_ex_dc"] = o["goods"] - o["dc"]
        o["ex_dc_ex_gold"] = o["ex_dc"] - pct(r["gold"], r["gdp"])
        o["static"] = o["ex_dc"] + 100 * dc22; o["goods_static"] = o["goods_ex_dc"] + 100 * dc22
    for name, run in RUNS.items():
        if q in idx:
            o[f"frbus_{name}"] = o["tb"] - eff(run, "nx")[q]
    qrows.append(o)

def write(name, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(DATA / name, "w", newline="") as f:
        w = csv.DictWriter(f, keys); w.writeheader()
        for r in rows: w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
write("trade_quarterly_pct_gdp.csv", qrows)

# ---------- annual (ratio of sums) and 2026 Q1–Q3 ----------
def window(quarters, label):
    s = defaultdict(float)
    for q in quarters:
        for k, v in Q[q].items(): s[k] += v
    o = {"period": label, "tb": pct(s["tb"], s["gdp"]), "goods": pct(s["goods"], s["gdp"]), "services": pct(s["services"], s["gdp"])}
    if all("dc" in Q[q] for q in quarters):
        o["dc"] = pct(s["dc"], s["gdp"]); o["ex_dc"] = o["tb"] - o["dc"]; o["goods_ex_dc"] = o["goods"] - o["dc"]
        o["ex_dc_ex_gold"] = o["ex_dc"] - pct(s["gold"], s["gdp"])
        o["static"] = o["ex_dc"] + 100 * dc22; o["goods_static"] = o["goods_ex_dc"] + 100 * dc22
        o["dc_m"] = pct(s["dc_m"], s["gdp"]); o["dc_x"] = pct(s["dc_x"], s["gdp"])
    if "x_gs" in s and all("x_gs" in Q[q] for q in quarters):
        o["x_gs"] = pct(s["x_gs"], s["gdp"]); o["m_gs"] = pct(s["m_gs"], s["gdp"])
    for name, run in RUNS.items():
        if all(q in idx for q in quarters):
            e = eff(run, "nx"); o[f"frbus_{name}"] = o["tb"] - sum(e[q] * Q[q]["gdp"] for q in quarters) / s["gdp"]
            c = eff(run, "ca"); o[f"frbus_{name}_dca"] = sum(c[q] * Q[q]["gdp"] for q in quarters) / s["gdp"]
            o[f"frbus_{name}_dnx"] = sum(e[q] * Q[q]["gdp"] for q in quarters) / s["gdp"]
    return o

arows = [window([f"{y}Q{i}" for i in range(1, 5)], str(y)) for y in range(1960, 2026)]
ytd = window(["2026Q1", "2026Q2", "2026Q3"], "2026 YTD")
ytd22 = window(["2022Q1", "2022Q2", "2022Q3"], "2022 Q1–Q3")
ytd25 = window(["2025Q1", "2025Q2", "2025Q3"], "2025 Q1–Q3")
arows.append(ytd)
write("trade_annual_pct_gdp.csv", arows + [ytd22, ytd25])

def since(series_key, value, rows, smaller_deficit=True):
    """Latest earlier year whose balance was at least as high (deficit as small) as value."""
    best = None
    for r in rows:
        if r["period"] == "2026 YTD" or series_key not in r: continue
        if r[series_key] >= value - 1e-9: best = r["period"]
    return best

A = {r["period"]: r for r in arows}
F["trade"] = {
    "ytd_tb": ytd["tb"], "ytd_dc": ytd["dc"], "ytd_ex_dc": ytd["ex_dc"], "ytd_ex_dc_ex_gold": ytd["ex_dc_ex_gold"],
    "ytd_static": ytd["static"], "dc_2022_share": 100 * dc22, "tb_2022": A["2022"]["tb"], "tb_2022_q1q3": ytd22["tb"],
    "tb_2025": A["2025"]["tb"], "tb_2024": A["2024"]["tb"], "tb_2023": A["2023"]["tb"],
    "avg_tb_2016_2025": sum(A[str(y)]["tb"] for y in range(2016, 2026)) / 10,
    "avg_ex_dc_2016_2025": sum(A[str(y)]["ex_dc"] for y in range(2016, 2026)) / 10,
    "avg_ex_dc_2015_2024": sum(A[str(y)]["ex_dc"] for y in range(2015, 2025)) / 10,
    "tb_since_ytd": since("tb", ytd["tb"], arows), "tb_since_static": since("tb", ytd["static"], arows),
    "tb_since_ex_dc": since("tb", ytd["ex_dc"], arows),
    "exdc_since_ex_dc": since("ex_dc", ytd["ex_dc"], arows),
    "frbus_central_ytd": ytd["frbus_central"], "tb_since_frbus": since("tb", ytd["frbus_central"], arows),
    "frbus": {k: ytd[f"frbus_{k}"] for k in RUNS}, "frbus_dca": {k: ytd[f"frbus_{k}_dca"] for k in RUNS},
    "frbus_dnx": {k: ytd[f"frbus_{k}_dnx"] for k in RUNS},
    "frbus_since": {k: since("tb", ytd[f"frbus_{k}"], arows) for k in RUNS},
    # goods version
    "ytd_goods": ytd["goods"], "ytd_goods_ex_dc": ytd["goods_ex_dc"], "ytd_goods_static": ytd["goods_static"],
    "goods_2022": A["2022"]["goods"], "goods_2022_q1q3": ytd22["goods"],
    "goods_since_ytd": since("goods", ytd["goods"], arows), "goods_since_static": since("goods", ytd["goods_static"], arows),
    "goods_since_ex_dc": since("goods", ytd["goods_ex_dc"], arows), "goods_exdc_since": since("goods_ex_dc", ytd["goods_ex_dc"], arows),
    "dc_m_ytd": ytd["dc_m"], "dc_m_2022": A["2022"]["dc_m"], "dc_x_ytd": ytd["dc_x"], "dc_x_2022": A["2022"]["dc_x"],
    "m_gs_ytd": ytd["m_gs"] if "m_gs" in ytd else None, "x_gs_ytd": ytd.get("x_gs"),
}
# quarterly facts
QR = {r["quarter"]: r for r in qrows}
def qsince(key, value):
    best = None
    for r in qrows:
        if r["quarter"] == "2026Q3" or key not in r: continue
        if r[key] >= value - 1e-9: best = r["quarter"]
    return best
q3 = QR["2026Q3"]
F["quarterly"] = {k: {"2022avg": sum(QR[f"2022Q{i}"].get(k, float("nan")) for i in range(1, 5)) / 4,
                       **{q: QR[q].get(k) for q in ["2025Q3", "2025Q4", "2026Q1", "2026Q2", "2026Q3"]}}
                  for k in ["tb", "dc", "ex_dc", "static", "goods", "goods_ex_dc", "goods_static", "frbus_central"]}
F["quarterly"]["since"] = {"tb_q3": qsince("tb", q3["tb"]), "static_q3": qsince("tb", q3["static"]),
                           "frbus_q3": qsince("tb", q3["frbus_central"]), "ex_dc_q3": qsince("tb", q3["ex_dc"]),
                           "tb_q1": qsince("tb", QR["2026Q1"]["tb"]),
                           "static_q1": qsince("tb", QR["2026Q1"]["static"]), "goods_static_q3": qsince("goods", q3["goods_static"]),
                           "goods_q3": qsince("goods", q3["goods"])}

# ---------- monthly goods exports/imports, total and excluding data-center goods ----------
import sys
sys.path.insert(0, str(Path.home() / "Code/macrolib"))
FRED = RAW / "fred"; FRED.mkdir(exist_ok=True)
def fred_series(sid):
    p = FRED / f"{sid}.csv"
    if not p.exists():
        from macrolib import fred
        s = fred.try_series(sid)
        with open(p, "w") as f:
            f.write("date,value\n")
            for ob in s.obs: f.write(f"{ob.d.isoformat()},{ob.v}\n")
    return {r["date"][:7]: float(r["value"]) for r in csv.DictReader(open(p)) if r["value"] not in ("", "None")}
gx, gm = fred_series("BOPGEXP"), fred_series("BOPGIMP")
dcm = json.load(open(RAW / "census_dc_monthly.json"))["months"]
months = sorted(set(gx) & set(dcm))
mrows = []
for m in months:
    x_dc = sum(dcm[m]["x"].values()); m_dc = sum(dcm[m]["m"].values())
    mrows.append({"month": m, "x": gx[m], "m": gm[m], "x_dc": x_dc, "m_dc": m_dc, "x_ex": gx[m] - x_dc, "m_ex": gm[m] - m_dc})
def growth12(key, i, rows):  # 12-month change of the 3-month sum, percent
    if i < 14: return None
    a = sum(rows[j][key] for j in range(i - 2, i + 1)); b = sum(rows[j][key] for j in range(i - 14, i - 11))
    if any(rows[j]["month"][:4] in ("2001", "2002", "2003") for j in range(i - 14, i + 1)): return None
    return 100 * (a / b - 1)
for i, r in enumerate(mrows):
    for k in ["x", "m", "x_ex", "m_ex", "x_dc", "m_dc"]:
        r[f"g_{k}"] = growth12(k, i, mrows)
write("goods_trade_monthly.csv", mrows)
last = mrows[-1]
F["monthly_growth"] = {"last_month": last["month"], **{k: last[f"g_{k}"] for k in ["x", "m", "x_ex", "m_ex", "x_dc", "m_dc"]}}
# YTD Jan–Oct growth of levels
def ytd_sum(y, key, upto):
    return sum(r[key] for r in mrows if r["month"].startswith(str(y)) and r["month"][5:] <= upto)
up = last["month"][5:]
F["monthly_growth"]["ytd_vs_prev"] = {k: 100 * (ytd_sum(2026, k, up) / ytd_sum(2025, k, up) - 1) for k in ["x", "m", "x_ex", "m_ex", "x_dc", "m_dc"]}
F["monthly_growth"]["ytd_vs_2024"] = {k: 100 * (ytd_sum(2026, k, up) / ytd_sum(2024, k, up) - 1) for k in ["x", "m", "x_ex", "m_ex", "x_dc", "m_dc"]}

# ---------- the dollar ----------
rd = fred_series("RTWEXBGS")          # real broad, Jan 2006 = 100, monthly from 2006
old = fred_series("TWEXBPA")          # older real broad index (Mar 1973 = 100), through 2019
ov = sorted(set(rd) & set(old))
k = sum(rd[m] for m in ov[:12]) / sum(old[m] for m in ov[:12]) if ov else None
dollar = {}
for m, v in old.items():
    if m < "2006-01": dollar[m] = v * k
dollar.update(rd)
drows = [{"month": m, "real_broad_2006eq100": dollar[m]} for m in sorted(dollar)]
write("dollar_real_broad_monthly.csv", drows)
latest_m = max(dollar)
vals = sorted(dollar.values())
def avg(y): xs = [v for m, v in dollar.items() if m.startswith(str(y))]; return sum(xs) / len(xs)
F["dollar"] = {"latest_month": latest_m, "latest": dollar[latest_m], "avg_2022": avg(2022), "avg_2019": avg(2019),
               "avg_2025": avg(2025), "max": max(dollar.values()), "max_month": max(dollar, key=dollar.get),
               "max_since_1990_month": max((m for m in dollar if m >= "1990"), key=dollar.get),
               "percentile_latest": 100 * sum(v <= dollar[latest_m] for v in vals) / len(vals),
               "start": min(dollar), "splice_factor": k,
               "peak_2022": max(v for m, v in dollar.items() if m.startswith("2022")),
               "peak_2022_month": max((m for m in dollar if m.startswith("2022")), key=dollar.get),
               "jan2025": dollar.get("2025-01"), "feb2026": dollar.get("2026-02"),
               "avg_1995": avg(1995), "max_1995_2002": max(v for m, v in dollar.items() if "1995" <= m[:4] <= "2002"),
               "max_1995_2002_month": max((m for m in dollar if "1995" <= m[:4] <= "2002"), key=dollar.get)}

# ---------- saving, investment, current account (NIPA), annual 2015–2025 + 2026 Q1–Q3 ----------
pa = {r["TimePeriod"]: r for r in csv.DictReader(open(RAW / "panel_a_levels.csv"))}
py = {r[""] if "" in r else r[list(r)[0]]: r for r in csv.DictReader(open(RAW / "panel_ytd_levels.csv"))}
def nipa_sum(code, table, quarters):
    return sum(nipa[(table, "Q", code)][q] for q in quarters) / 1000  # sum of SAAR $mn -> $bn, same basis as panel_ytd_levels
sirows = []
def sirow(label, lv, quarters=None, year=None):
    g = float(lv["gdp"])
    def p(x): return 100 * float(x) / g
    if year:
        comp = nipa[("T50305", "A", "B935RC")][year] / 1000; comm = nipa[("U50505", "A", "C275RC")][year] / 1000
        dcs = nipa[("U50405", "A", "LA001282")].get(year, 0) / 1000
    else:
        comp = nipa_sum("B935RC", "T50305", quarters); comm = nipa_sum("C275RC", "U50505", quarters)
        dcs = nipa_sum("LA001282", "U50405", quarters)
    o = {"period": label, "S": p(lv["S"]), "I": p(lv["I"]), "SD": p(lv["SD"]), "CA": p(lv["ca_nipa"]),
         "S_bus": p(lv["S_bus"]), "S_hh": p(lv["S_hh"]), "S_gov": p(lv["S_gov"]),
         "nr_struct": p(lv["nr_struct"]), "nr_equip": p(lv["nr_equip"]), "nr_ipp": p(lv["nr_ipp"]),
         "resid": p(lv["resid"]), "inventories": p(lv["inventories"]), "I_gov": p(lv["I_gov"]),
         "pce": p(lv["pce"]), "gov_cgi": p(lv["gov_cgi"]),
         "dc_comp": 100 * comp / g, "dc_comm": 100 * comm / g, "dc_struct": 100 * dcs / g}
    o["dc_narrow"] = o["dc_comp"] + o["dc_comm"] + o["dc_struct"]
    o["S_minus_I"] = o["S"] - o["I"]
    o["priv_ex_dc_ex_resid_inv"] = o["nr_struct"] + o["nr_equip"] + o["nr_ipp"] - o["dc_narrow"]
    o["I_check"] = o["nr_struct"] + o["nr_equip"] + o["nr_ipp"] + o["resid"] + o["inventories"] + o["I_gov"]
    return o
for y in range(2015, 2026):
    sirows.append(sirow(str(y), pa[str(y)], year=str(y)))
sirows.append(sirow("2026 YTD", py["2026Q1-Q3"], quarters=["2026Q1", "2026Q2", "2026Q3"]))
write("saving_investment_annual_pct_gdp.csv", sirows)
SI = {r["period"]: r for r in sirows}
F["si"] = {k: {p: SI[p][k] for p in ["2019", "2022", "2023", "2024", "2025", "2026 YTD"]}
           for k in ["S", "I", "S_minus_I", "SD", "CA", "dc_narrow", "resid", "inventories", "I_gov", "pce", "gov_cgi",
                     "S_bus", "S_hh", "S_gov", "priv_ex_dc_ex_resid_inv"]}
F["si"]["I_check_gap_2026"] = SI["2026 YTD"]["I_check"] - SI["2026 YTD"]["I"]

# ---------- East Asian and Mexican goods balances, percent of U.S. GDP ----------
IMF = RAW / "imf"
def ser(path):
    return {r[0][:7]: float(r[1]) for r in list(csv.reader(open(path)))[1:] if r[1]}
ECON = ["CHN", "HKG", "TWN", "KOR", "JPN", "VNM", "MYS", "THA", "SGP", "IDN", "PHL", "MEX"]
bal = {}
for c in ECON:
    ex = ser(glob.glob(str(IMF / f"imf_sta_EXPORTS_{c}_*"))[0]); im = ser(glob.glob(str(IMF / f"imf_sta_IMPORTS_{c}_*"))[0])
    bal[c] = {m: (ex[m] - im[m]) / 1e9 for m in set(ex) & set(im)}  # $bn per month
usg = {r["date"][:7]: float(r["fred:GDP"]) for r in csv.DictReader(open(RAW / "fred_GDP_20261209.csv"))}  # SAAR $bn, quarter start months
def usgdp_months(months):  # $bn over these months
    tot = 0
    for m in months:
        y, mo = m[:4], int(m[5:7]); qm = f"{y}-{(mo - 1) // 3 * 3 + 1:02d}"
        tot += usg[qm] / 12
    return tot
sgp_over = {r["period"][1:]: float(r["comtrade"]) for r in csv.DictReader(open(IMF / "sgp_itg_override.csv"))}
GROUPS = {"China and Hong Kong": ["CHN", "HKG"], "Taiwan": ["TWN"], "Korea": ["KOR"], "Japan": ["JPN"],
          "Southeast Asia (6)": ["VNM", "MYS", "THA", "SGP", "IDN", "PHL"], "Mexico": ["MEX"]}
earows = []
YTD_M = [f"2026-{i:02d}" for i in range(1, 9)]  # Jan–Aug: the latest month every economy has
for label, months in [(str(y), [f"{y}-{i:02d}" for i in range(1, 13)]) for y in range(2015, 2026)] + \
                     [("2026 YTD", YTD_M), ("2025 Jan–Aug", [f"2025-{i:02d}" for i in range(1, 9)]),
                      ("12 months to Aug 2026", [f"2025-{i:02d}" for i in range(9, 13)] + YTD_M)]:
    den = usgdp_months(months)
    o = {"period": label}
    for c in ECON:
        v = sum(bal[c][m] for m in months)
        if c == "SGP" and label in sgp_over: v = sgp_over[label]
        o[c] = 100 * v / den
    for gname, cs in GROUPS.items(): o[gname] = sum(o[c] for c in cs)
    o["East Asia 11"] = sum(o[c] for c in ECON if c != "MEX")
    o["EA11 + Mexico"] = o["East Asia 11"] + o["MEX"]
    o["ex China and Hong Kong"] = o["EA11 + Mexico"] - o["China and Hong Kong"]
    o["Taiwan and Korea"] = o["TWN"] + o["KOR"]
    earows.append(o)
write("east_asia_goods_balances_pct_usgdp.csv", earows)
E = {r["period"]: r for r in earows}
eb_check = {r["period"]: r for r in csv.DictReader(open(IMF / "balances_pct_usgdp.csv"))}
F["east_asia"] = {
    "check_vs_briefing_2025_EA11": [E["2025"]["East Asia 11"], float(eb_check["Y2025"]["EAST_ASIA_11"])],
    "check_vs_briefing_2019_EA11": [E["2019"]["East Asia 11"], float(eb_check["Y2019"]["EAST_ASIA_11"])],
    **{g: {p: E[p][g] for p in ["2019", "2022", "2024", "2025", "2026 YTD", "2025 Jan–Aug", "12 months to Aug 2026"]}
       for g in list(GROUPS) + ["East Asia 11", "EA11 + Mexico", "ex China and Hong Kong", "Taiwan and Korea"]}}
# own-GDP shares for Taiwan and Korea (IMF WEO projections for 2026 GDP and current account)
own = {}
for c in ["TWN", "KOR", "CHN", "JPN"]:
    gdp = ser(glob.glob(str(IMF / f"imf_NGDPD_{c}_*"))[0]); bca = ser(glob.glob(str(IMF / f"imf_BCA_{c}_*"))[0])
    ytd_goods = sum(bal[c][m] for m in YTD_M) * 12 / 8
    t12 = sum(bal[c][m] for m in [f"2025-{i:02d}" for i in range(9, 13)] + YTD_M)
    own[c] = {"ca_pct_own_2025": 100 * bca["2025-01"] / gdp["2025-01"], "ca_pct_own_2026_weo": 100 * bca["2026-01"] / gdp["2026-01"],
              "goods_ytd_annualized_pct_own_2026": 100 * ytd_goods / gdp["2026-01"], "goods_t12_pct_own_2026gdp": 100 * t12 / gdp["2026-01"],
              "goods_2025_pct_own": 100 * sum(bal[c][f"2025-{i:02d}"] for i in range(1, 13)) / gdp["2025-01"],
              "goods_2019_pct_own": 100 * sum(bal[c][f"2019-{i:02d}"] for i in range(1, 13)) / gdp["2019-01"],
              "ca_bn_2026_weo": bca["2026-01"], "gdp_bn_2026_weo": gdp["2026-01"]}
F["own_gdp"] = own
comp = {r["key"]: r for r in csv.DictReader(open(IMF / "composition_change.csv"))}
F["composition"] = {k: {"d_total": float(v["d_total"]), "d_ai_narrow": float(v["d_ai_narrow"]), "d_energy": float(v["d_energy"])}
                    for k, v in comp.items() if k.split("_")[0] in ("TWN", "KOR", "CHN", "JPN", "EA11", "TWN+KOR", "MEX")
                    or "EA" in k or "TK" in k}

# ---------- the imports study's attribution, for “why did the rest fall” ----------
F["attribution"] = json.load(open(RAW / "attribution.json"))

json.dump(F, open(DATA / "facts.json", "w"), indent=1, default=str)
print(json.dumps({k: F[k] for k in ["trade", "quarterly", "dollar", "monthly_growth"]}, indent=1, default=lambda x: round(x, 3)))
