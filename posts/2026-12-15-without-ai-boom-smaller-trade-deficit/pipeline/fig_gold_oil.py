"""Figure 7a/7b (Jason, R7, 2026-12-12): net exports of nonmonetary gold and of energy, percent of GDP, 1974–2026,
side by side in one picture (each panel its own scale), for the "why" section.

Gold, 1967–2025: the chartbook's net-gold-exports-gdp series (BEA NIPA reconciliation tables 4.3A–C, "Less: Gold, ITAs",
the ITA basis), copied into raw/gold_net_exports_chartbook.csv. Gold, 2026: January–September from BEA's quarterly
international transactions (raw/quarterly_components_bop.csv, the same file as the rest of the post).
Energy, 1974–2026: EIA Monthly Energy Review table 1.5 (raw/eia_energy_trade_value.json), annual and Jan–Sep 2026 monthly.
GDP: NIPA table 1.1.5, annual and 2026 Q1–Q3 (raw/petroleum_nipa.json, which also holds BEA's petroleum lines, unused:
BEA's petroleum exports begin only in 1985).
Run: ~/.venvs/chartbook/bin/python code/fig_gold_oil.py   (fetches BEA the first time only)
"""
import csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import charts_common as cc
bc, C, np, mt = cc.bc, cc.C, cc.np, cc.mt
ROOT = cc.ROOT; RAW = ROOT / "raw"

# ---------------------------------------------------------------- petroleum (fetch once)
pj = RAW / "petroleum_nipa.json"
if not pj.exists():
    from macrolib import bea
    get = lambda t, f, y: bea._get_json({"method": "GetData", "datasetname": "NIPA", "TableName": t, "Frequency": f, "Year": y})["BEAAPI"]["Results"]["Data"]
    val = lambda r: float(r["DataValue"].replace(",", ""))
    out = {"annual": {}, "q2026": {}}
    for t, lx, lm in (("T40205A", "7", "31"), ("T40205B", "15", "107")):
        for r in get(t, "A", "ALL"):
            if r["LineNumber"] in (lx, lm):
                assert r["LineDescription"].strip() == "Petroleum and products", r
                out["annual"].setdefault(r["TimePeriod"], {})["x" if r["LineNumber"] == lx else "m"] = val(r)
    for r in get("T10105", "A", "ALL"):
        if r["LineNumber"] == "1": out["annual"].setdefault(r["TimePeriod"], {})["gdp"] = val(r)
    for r in get("T40205B", "Q", "2026"):
        if r["LineNumber"] in ("15", "107"): out["q2026"].setdefault(r["TimePeriod"], {})["x" if r["LineNumber"] == "15" else "m"] = val(r)
    for r in get("T10105", "Q", "2026"):
        if r["LineNumber"] == "1": out["q2026"].setdefault(r["TimePeriod"], {})["gdp"] = val(r)
    json.dump(out, open(pj, "w"), indent=1)
P = json.load(open(pj))
# Energy (Jason, R7): EIA Monthly Energy Review table 1.5, merchandise trade value — total energy (petroleum, natural gas,
# coal, electricity and the rest) net exports, $ millions, annual from 1974, monthly for 2026. Petroleum alone (PANIVUS) is
# kept beside it for the text. BEA's own petroleum exports begin only in 1985, which is why EIA is used.
E = json.load(open(RAW / "eia_energy_trade_value.json"))
gdpA = {int(y): v["gdp"] / 1000 for y, v in P["annual"].items() if "gdp" in v}           # $ billions
gdp26 = sum(r["gdp"] for r in q2026) / 3 / 1000 * 0.75 if (q2026 := [P["q2026"][k] for k in ("2026Q1", "2026Q2", "2026Q3")]) else None
def eia_pct(code):
    ser = {int(d[:4]): 100 * v / 1000 / gdpA[int(d[:4])] for d, v in E[code + ".A"].items()}
    ser[2026] = 100 * sum(v for d, v in E[code + ".M"].items() if d[:4] == "2026" and int(d[5:7]) <= 9) / 1000 / gdp26
    return ser
energy = eia_pct("TENIVUS"); petro = eia_pct("PANIVUS")
YEARS = list(range(1974, 2026))

# ---------------------------------------------------------------- gold
gold = {int(r["year"]): float(r["value"]) for r in csv.DictReader(open(RAW / "gold_net_exports_chartbook.csv")) if int(r["year"]) < 2026}
qb = [r for r in csv.DictReader(open(RAW / "quarterly_components_bop.csv")) if r["quarter"] in ("2026Q1", "2026Q2", "2026Q3")]
gold[2026] = 100 * sum(float(r["gold_bal"]) for r in qb) / sum(float(r["gdp_q_mn"]) for r in qb)
assert min(gold) == 1967 and min(energy) == 1974 and 2026 in energy

# ---------------------------------------------------------------- the figure
fig, axes = cc.two_panel()
fig.subplots_adjust(top=0.66, wspace=0.3)
ys = list(range(1974, 2027))
for ax, ser, sub, lim, step in ((axes[0], gold, "Figure 7a. Nonmonetary gold", (-0.2, 0.3), 0.1),
                                (axes[1], energy, "Figure 7b. Energy", (-3.0, 1.0), 0.5)):
    v = np.array([ser[y] for y in ys])
    ax.bar(ys[:-1], v[:-1], 0.75, color=cc.BLUE, zorder=3)
    ax.bar([2026], [v[-1]], 0.75, color=cc.RED, zorder=3)
    ax.axhline(0, color=C["ink"], lw=0.8)
    ax.set_ylim(*lim); ax.set_yticks(np.arange(lim[0], lim[1] + 1e-9, step))
    ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda t, _: f"{t:.1f}".replace("-", "−")))
    ax.set_xticks([1975, 1985, 1995, 2005, 2015, 2026]); ax.set_xticklabels(["1975", "1985", "1995", "2005", "2015", "2026*"], fontsize=8.5)
    ax.set_xlim(1972.8, 2027.2)
    ax.set_title(sub, fontsize=10, fontweight="bold", pad=6)
NOTE = ("Net exports (exports minus imports) in percent of GDP. *2026 is January–September. Nonmonetary gold is part of the trade balance and the current account but not of GDP. "
        "Energy is petroleum, natural gas, coal, electricity and other energy, valued as in the Census Bureau’s trade data.")
SRC = "BEA national accounts (tables 1.1.5 and 4.3) and international transactions; Energy Information Administration (Monthly Energy Review, table 1.5); Claude’s calculations."
T = cc.finish(fig, axes[0], "fig7-gold-oil", "Figure 7. Net Exports of Nonmonetary Gold and of Energy, 1974–2026", "Percent of GDP", NOTE, SRC, tick_lines=3)
TEXTS = json.load(open(ROOT / "out" / "chart_text.json")); TEXTS["fig7-gold-oil.png"] = T
json.dump(TEXTS, open(ROOT / "out" / "chart_text.json", "w"), indent=1, ensure_ascii=False)
prev_g = max((v, y) for y, v in gold.items() if y < 2026); prev_e = max((v, y) for y, v in energy.items() if y < 2026)
json.dump({"gold": gold, "energy": energy, "petroleum_eia": petro}, open(ROOT / "data" / "gold_energy_pct_gdp.json", "w"), indent=1)
print(f"gold 2026 {gold[2026]:.3f}, previous high since 1967 {prev_g[0]:.3f} in {prev_g[1]} ({gold[2026] / prev_g[0]:.1f}x)")
for nm, ser in (("energy", energy), ("petroleum", petro)):
    pv = max((v, y) for y, v in ser.items() if y < 2026)
    print(f"{nm} 2026 {ser[2026]:.3f}; previous high {pv[0]:.3f} in {pv[1]}; 2023-25 avg {sum(ser[y] for y in (2023, 2024, 2025)) / 3:.3f}; 2025 {ser[2025]:.3f}; first surplus {min(y for y in ser if ser[y] > 0)}; low {min(ser.values()):.2f} in {min(ser, key=ser.get)}")
