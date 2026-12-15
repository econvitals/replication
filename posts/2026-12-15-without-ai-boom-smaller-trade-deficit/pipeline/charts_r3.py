"""R3 charts (Jason's R2 comments, 2026-12-11): the summary range chart, the static-counterfactual bars, the long
trade chart from 1999. Merges into out/chart_text.json. Run after ranges.py:
  ~/.venvs/chartbook/bin/python code/charts_r3.py
"""
import csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import charts_common as cc
bc, C, np, mt = cc.bc, cc.C, cc.np, cc.mt
ROOT = cc.ROOT; DATA = ROOT / "data"
R = json.load(open(DATA / "ranges.json"))
TEXTS = json.load(open(ROOT / "out" / "chart_text.json"))
A = {r["period"]: r for r in csv.DictReader(open(DATA / "trade_annual_pct_gdp.csv"))}
TB = R["actual"]

# ---------------------------------------------------------------- Figure 1: the summary range chart
order = [("static", "Static: all else equal"), ("trade", "Exports and imports"), ("si", "Saving and investment"),
         ("global", "Global trade balance"), ("frbus", "FRB/US model")]
fig, ax = bc.new_fig(); fig.subplots_adjust(left=0.3)
y = np.arange(len(order))[::-1]
for yi, (k, lab) in zip(y, order):
    s = R["summary"][k]
    ax.plot([s["min"], s["max"]], [yi, yi], color=cc.BLUE, lw=5, solid_capstyle="round", zorder=3)
    ax.scatter([s["default"]], [yi], s=60, color=cc.RED, zorder=4, edgecolor="white", linewidth=1)
    ax.text(s["min"] - 0.05, yi, f"{s['min']:.1f}", ha="right", va="center", fontsize=8.5, color=C["muted"])
    ax.text(s["max"] + 0.05, yi, f"{s['max']:.1f}", ha="left", va="center", fontsize=8.5, color=C["muted"])
ax.axvline(TB, color=C["ink"], lw=1.2, ls=":")
ax.text(TB + 0.04, len(order) - 0.45, f"Actual, {TB:.1f}", fontsize=9, va="center")
ax.set_yticks(y); ax.set_yticklabels([o[1] for o in order], fontsize=9.5)
ax.set_xlim(0.4, 3.2); ax.set_ylim(-0.7, len(order) - 0.2)
ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:.1f}"))
ax.grid(axis="y", visible=False); ax.grid(axis="x", color=C.get("gridline", "#E3E1DB"), linewidth=0.8, zorder=0)
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([0], [0], color=cc.BLUE, lw=5, label="Range across assumptions"),
                   Line2D([0], [0], marker="o", color="w", markerfacecolor=cc.RED, markersize=8, label="Base case")],
          loc="upper center", bbox_to_anchor=(0.4, -0.1), frameon=False, fontsize=8.5, ncol=2)
TEXTS["fig-summary-ranges.png"] = cc.finish(fig, ax, "fig-summary-ranges", "Figure 1. U.S. Trade Deficit in 2026 Without the AI Boom, by Method",
    "Percent of GDP, January–September 2026",
    "Each line runs across every combination of assumptions for that method; the dot is the base case. Details in the online appendix.",
    "BEA; Census Bureau; IMF; FRB/US simulations and calculations by Claude.", tick_lines=2)

# ---------------------------------------------------------------- Figure 2: the long trade chart, from 1999
per = [str(y) for y in range(1999, 2026)] + ["2026 YTD"]
fig, ax = bc.new_fig()
x = np.arange(len(per))
ex = np.array([-float(A[p]["ex_dc"]) for p in per]); dc = np.array([-float(A[p]["dc"]) for p in per])   # deficits up (Jason, R4)
ax.bar(x, ex, 0.72, color=cc.BLUE, label="Everything else", zorder=3)
ax.bar(x, dc, 0.72, bottom=np.where(ex > 0, ex, 0), color=cc.RED, label="Data-center goods", zorder=3)
ax.axhline(0, color=C["ink"], lw=0.8)
keep = [i for i, p in enumerate(per) if (p.endswith(("0", "5")) and p != "2025") or "YTD" in p]
ax.set_xticks(keep); ax.set_xticklabels([per[i] if "YTD" not in per[i] else "2026*" for i in keep], fontsize=9)
ax.set_ylim(0, 6.5); cc.pct_axis(ax)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), frameon=False, fontsize=9, ncol=2)
TEXTS["fig-trade-dc-1999.png"] = cc.finish(fig, ax, "fig-trade-dc-1999", "Figure 2. U.S. Trade Deficit, Data-Center Goods and Everything Else, 1999–2026",
    "Percent of GDP",
    "Goods and services, balance-of-payments basis. Data-center goods are computers, computer accessories and parts, semiconductors and telecommunications equipment. *2026 is January–September.",
    "BEA international transactions; Census Bureau (2026 Q3 from the September trade report); Claude’s calculations.", tick_lines=2)

# ---------------------------------------------------------------- Figure 3: static counterfactual bars
st = R["methods"]["static"]["default"]
base = sum(-float(A[str(y)]["dc"]) for y in range(2015, 2020)) / 5
per = [str(y) for y in range(2019, 2026)] + ["2026 YTD"]
fig, ax = bc.new_fig()
x = np.arange(len(per))
tot = np.array([-float(A[p]["tb"]) for p in per])
ai = np.array([max(0.0, -float(A[p]["dc"]) - base) if (p >= "2023") else 0.0 for p in per])
ax.bar(x, tot - ai, 0.62, color=cc.BLUE, label="Trade deficit without the rise in data-center goods", zorder=3)
sel = ai > 0
ax.bar(x[sel], ai[sel], 0.62, bottom=(tot - ai)[sel], facecolor="white", edgecolor=cc.RED, linewidth=1.6, label="Due to the AI boom", zorder=3)
for i in range(len(per)):
    ax.text(x[i], tot[i] + 0.06, f"{tot[i]:.1f}", ha="center", va="bottom", fontsize=8.5)
    if ai[i] > 0.15:
        ax.text(x[i], tot[i] - ai[i] / 2, f"{ai[i]:.1f}", ha="center", va="center", fontsize=8, color=cc.RED)
        ax.text(x[i], tot[i] - ai[i] - 0.06, f"{tot[i]-ai[i]:.1f}", ha="center", va="top", fontsize=8, color="white", fontweight="bold")
ax.set_xticks(x); ax.set_xticklabels([p.replace(" YTD", "\n(Jan–Sep)") for p in per], fontsize=9)
ax.set_ylim(0, 4.6); cc.pct_axis(ax, 0)
ax.legend(loc="upper left", frameon=False, fontsize=8.5)
TEXTS["fig-static-counterfactual.png"] = cc.finish(fig, ax, "fig-static-counterfactual",
    "Figure 3. Static Counterfactual: U.S. Trade Deficit With and Without the AI Boom",
    "Percent of GDP",
    f"Goods and services, balance-of-payments basis. From 2023, the part due to the AI boom is the data-center goods deficit above its 2015–19 average ({base:.2f} percent of GDP); labels show the total, the part due to the boom and the rest. Data-center goods are computers, computer accessories and parts, semiconductors and telecommunications equipment.",
    "BEA international transactions; Census Bureau; Claude’s calculations.", tick_lines=2)
json.dump(TEXTS, open(ROOT / "out" / "chart_text.json", "w"), indent=1, ensure_ascii=False)
print("ok", {k: (round(v["min"], 2), round(v["max"], 2), round(v["default"], 2)) for k, v in R["summary"].items()}, "dc base", round(base, 3))
