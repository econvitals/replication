"""Every combination of assumptions for the six ways of estimating the 2026 trade deficit without the AI boom
(Jason's R2 comment, 2026-12-11) → data/ranges.json (all combos, each method's range and the suggested base case).
Deficits are positive numbers, percent of GDP, January–September 2026 (actual 2.7).

  1 Static          base period × definition of data-center goods
  2 Exports/imports static (2015–19, four lines) adjusted for a dollar change absent the boom (−4/0/+4 percent;
                    negative = weaker dollar without the boom) and a U.S. income shortfall relative to partners (0–2 percent);
                    trade elasticity as a dial (central in the range)
  3 Saving-invest.  data-center investment back to its 2015–19 share; crowd-in 0/15/30 percent; 75 percent imported (no dial:
                    with saving set by the wealth effect, import content moves only the GDP denominator); wealth effect 0/1/3 cents
  (4 Capital flows — dropped from the chart and the appendix, 2026-12-11; qualitative only)
  5 Global          AI-related rise in East Asian surpluses (0.70 measured through 2025 / 1.19 Taiwan+Korea / 1.5 estimate
                    through 2026) × share landing in the U.S. deficit (half / three-quarters / all)
  6 FRB/US          every run: Part 1's (import share, stock gain, expectations, productivity), the bigger-GDP runs, and the
                    Fed-rule × dollar × expectations runs from the tariff study
Run: ~/.venvs/chartbook/bin/python -I code/ranges.py
"""
import csv, itertools, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DATA, RAW = ROOT / "data", ROOT / "raw"
SCR = ROOT.parent
F = json.load(open(DATA / "facts.json")); FX = json.load(open(DATA / "fx_bote.json"))
A = {r["period"]: r for r in csv.DictReader(open(DATA / "trade_annual_pct_gdp.csv"))}
TB = -F["trade"]["ytd_tb"]                       # 2.716, deficit positive
DC26 = -float(A["2026 YTD"]["dc"])               # 2.057
out = {"actual": TB, "methods": {}}

# ---------------------------------------------------------------- 1 static
dcm = json.load(open(RAW / "census_dc_monthly.json"))["months"]
def census_share(months, lines):
    return sum(sum(dcm[m]["m"][l] - dcm[m]["x"][l] for l in lines) for m in months if m in dcm)
ALL = ["computers", "accessories", "semis", "telecom"]
DEFS = {"Four lines (computers, accessories and parts, semiconductors, telecommunications equipment)": ALL,
        "Excluding telecommunications equipment": ["computers", "accessories", "semis"],
        "Computers and accessories only": ["computers", "accessories"]}
def months_of(label):
    if label == "2026": return [f"2026-{i:02d}" for i in range(1, 10)]
    return [f"{label}-{i:02d}" for i in range(1, 13)]
def dc_share(year, lines):
    """BOP four-line share of GDP scaled by the Census ratio of the chosen lines to all four (same months)."""
    key = "2026 YTD" if year == "2026" else str(year)
    full = -float(A[key]["dc"])
    ratio = census_share(months_of(year), lines) / census_share(months_of(year), ALL)
    return full * ratio
BASES = {"2015–19 average": [2015, 2016, 2017, 2018, 2019], "2017–19 average": [2017, 2018, 2019], "2019": [2019],
         "2022": [2022], "2023–24 average": [2023, 2024]}
combos = []
for (bn, ys), (dn, lines) in itertools.product(BASES.items(), DEFS.items()):
    base = sum(dc_share(str(y), lines) for y in ys) / len(ys)
    now = dc_share("2026", lines)
    combos.append({"base": bn, "definition": dn, "excess": now - base, "deficit": TB - (now - base)})
static_default = next(c for c in combos if c["base"] == "2015–19 average" and c["definition"].startswith("Four"))
out["methods"]["static"] = {"label": "Static, all else equal", "combos": combos, "default": static_default,
                            "dials": {"base": list(BASES), "definition": list(DEFS)}}
S0 = static_default["deficit"]

# ---------------------------------------------------------------- 2 exports and imports
el = {"less responsive": FX["cases"]["less responsive"]["dNX_per_10pct"] / 10, "central": FX["cases"]["central"]["dNX_per_10pct"] / 10,
      "more responsive": FX["cases"]["more responsive"]["dNX_per_10pct"] / 10}
MN = FX["M_nonDC"] / 100
combos = []
for d, g, e in itertools.product([-4, -2, 0, 2, 4], [0, 0.6, 1, 2], list(el)):   # ±5 dropped (Jason, R10)
    dnx = -d * el[e] + g * 1.0 * MN * 100 / 100      # weaker dollar absent the boom (d<0) and lower U.S. income raise NX
    combos.append({"dollar_change_pct": d, "income_gap_pct": g, "elasticity": e, "deficit": S0 - dnx})
rng = [c for c in combos if c["dollar_change_pct"] in (-4, 0, 4) and c["income_gap_pct"] in (0, 2) and c["elasticity"] == "central"]
out["methods"]["trade"] = {"label": "Exports and imports", "combos": combos, "range_combos": rng,
                           "default": next(c for c in combos if c["dollar_change_pct"] == 4 and c["income_gap_pct"] == 0 and c["elasticity"] == "central"),
                           "per_pct_dollar": el, "income_import_share": MN}

# ---------------------------------------------------------------- 3 saving and investment
SI = {r["period"]: r for r in csv.DictReader(open(DATA / "saving_investment_annual_pct_gdp.csv"))}
I0 = float(SI["2026 YTD"]["I"])
dcq = list(csv.DictReader(open(RAW / "si_charts/dc_investment_share.csv")))
dc1519 = sum(float(r["total"]) for r in dcq if "2015" <= r["date"][:4] <= "2019") / sum(1 for r in dcq if "2015" <= r["date"][:4] <= "2019")
dc26 = sum(float(r["total"]) for r in dcq if r["date"][:4] == "2026") / sum(1 for r in dcq if r["date"][:4] == "2026")
DI = dc26 - dc1519
H = 19.886
combos = []
OFF = 0.01 * H          # lower business saving absent the boom, set equal to a 1 cent wealth effect (Jason, R4: "fine if they're equal")
for w, off, c in itertools.product([1, 3], [True, False], [0, 0.15, 0.30]):
    m = 0.75
    dY = -(1 - m) * DI + (1 - 0.20) * c * DI
    Y1 = 100 + dY
    dIy = 100 * (I0 - DI + c * DI) / Y1 - I0
    dSy = w / 100 * H - (OFF if off else 0.0)
    combos.append({"wealth_cents": w, "business_offset": off, "crowd_in": c, "dS": dSy, "dI": dIy, "dSI": dSy - dIy, "deficit": TB - (dSy - dIy)})
rng = combos
out["methods"]["si"] = {"label": "Saving and investment", "combos": combos, "range_combos": rng, "business_offset": OFF,
                        "default": next(x for x in combos if x["wealth_cents"] == 1 and x["business_offset"] and x["crowd_in"] == 0.15),
                        "dc_invest_excess_vs_2015_19": DI, "dc_invest_2015_19": dc1519, "dc_invest_2026": dc26, "H": H}

# (4 capital flows: dropped 2026-12-11 — Jason: too far from any basis; the text keeps the section qualitative.)
EA = {r["period"]: r for r in csv.DictReader(open(DATA / "east_asia_goods_balances_pct_usgdp.csv"))}
TK = float(EA["2026 YTD"]["Taiwan and Korea"]) - float(EA["2019"]["Taiwan and Korea"])

# ---------------------------------------------------------------- 5 global
comp = {r["key"]: r for r in csv.DictReader(open(RAW / "imf" / "composition_change.csv"))}
ai = lambda k: float(comp[k]["d_ai_narrow"])
meas_incl = ai("EAST_ASIA_11_2019_2025") + ai("MEX_2019_2025")
meas_excl = meas_incl - ai("CHN_HKG_2019_2025")
TK26 = float(EA["2026 YTD"]["Taiwan and Korea"]) - float(EA["2025 Jan–Aug"]["Taiwan and Korea"])   # 2026 jump, assumed all chips
RISE = {("included", "measured through 2025"): meas_incl, ("excluded", "measured through 2025"): meas_excl,
        ("included", "estimated through 2026"): meas_incl + TK26, ("excluded", "estimated through 2026"): meas_excl + TK26}
combos = []
for (ch, per), u in itertools.product([k for k in RISE if k[1] == "estimated through 2026"], (0.5, 0.75, 1.0)):   # 2025-only case dropped (Jason, R5)
    x = RISE[(ch, per)]
    combos.append({"china": ch, "period": per, "ai_rise_pp": x, "us_share": u, "deficit": TB - x * u})
out["methods"]["global"] = {"label": "Global trade balance", "combos": combos, "rise": {f"{k[0]}|{k[1]}": v for k, v in RISE.items()}, "tk_2026_jump": TK26,
                            "default": next(c for c in combos if c["china"] == "included" and c["period"] == "estimated through 2026" and c["us_share"] == 0.75)}

# ---------------------------------------------------------------- 6 FRB/US (Jason, 2026-12-12)
# One model — buildout plus the AI stock gain, 75 percent imported — under five Fed assumptions × backward- or
# forward-looking × the dollar free or held fixed, in two sets: Base (the model's own wealth effect, raw/tariff case 2) and Larger wealth effect (three
# times the AI stock gain, raw/frbus_wealth, wealth_runs.py).
FEDN = {"actual": "Fed on its actual path", "inertial": "inertial rule", "balanced": "balanced-approach rule", "taylor93": "Taylor (1993) rule", "firstdiff": "first-difference rule"}
EXPN = {"var": "backward-looking", "mcap": "forward-looking"}
runs = []
for setname, files, pick in (("Base", [RAW / "tariff" / "combo_var.json", RAW / "tariff" / "combo_mcap.json"], lambda j: j.get("case") == 2 and not j.get("tariffs")),
                             ("Larger wealth effect", [RAW / "frbus_wealth" / "wealth_x3_rules.json", RAW / "frbus_wealth" / "wealth_x3_rules_fixed.json"], lambda j: True)):
    for fn in files:
        for r in json.load(open(fn)):
            j = r["job"]
            if not r.get("ok") or not pick(j) or "on tariff model" in str(j.get("case")): continue
            dol = "fixed" if j["fixfx"] else "free"
            if any(x["source"] == setname and x["fed"] == j["fed"] and x["expectations"] == EXPN[j["exp"]] and x["dollar"] == dol for x in runs): continue
            runs.append({"source": setname, "run": f"{FEDN[j['fed']]}, dollar {dol}, {EXPN[j['exp']]}", "fed": j["fed"], "expectations": EXPN[j["exp"]], "dollar": dol,
                         "effect": r["tradebal"], "deficit": TB - r["tradebal"]})
assert len(runs) == 40, len(runs)
out["methods"]["frbus"] = {"label": "FRB/US", "combos": runs, "range_combos": runs,
                           "default": next(r for r in runs if r["source"] == "Base" and r["fed"] == "inertial" and r["expectations"] == "backward-looking" and r["dollar"] == "free"),
                           "import_share_note": {"50 percent imported": None, "85 percent imported": None}}
P1 = json.load(open(RAW / "frbus_post_runs.json")); idx = P1["index"]; qi = [idx.index(q) for q in ("2026Q1", "2026Q2", "2026Q3")]
for tag, key in (("50 percent imported", "B_s50"), ("85 percent imported", "B_s85")):
    out["methods"]["frbus"]["import_share_note"][tag] = TB + sum(P1["runs"][key]["eff"]["nx"][i] for i in qi) / 3

# ---------------------------------------------------------------- summary
summ = {}
for k, m in out["methods"].items():
    cs = m.get("range_combos", m["combos"])
    ds = [c["deficit"] for c in cs]
    summ[k] = {"label": m["label"], "min": min(ds), "max": max(ds), "default": m["default"]["deficit"], "n": len(cs)}
out["summary"] = summ
json.dump(out, open(DATA / "ranges.json", "w"), indent=1, ensure_ascii=False)
for k, v in summ.items():
    print(f"{v['label']:32s} {v['min']:.2f}–{v['max']:.2f}  default {v['default']:.2f}  n={v['n']}")
print("static combos:"); [print(f"  {c['base']:16s} {c['definition'][:30]:30s} excess {c['excess']:.2f} deficit {c['deficit']:.2f}") for c in out["methods"]["static"]["combos"]]
print("DC investment 2015–19", round(dc1519, 3), "2026", round(dc26, 3), "excess", round(DI, 3))
print("SI with 0 cents included:", round(min(c['deficit'] for c in out['methods']['si']['combos']), 2), round(max(c['deficit'] for c in out['methods']['si']['combos']), 2))
