#!/usr/bin/env python3
"""figures.py: Figures 1-5 from output/series/ (plain matplotlib, not the post's house style). Run rebuild.py first."""
import csv, json
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent; S = ROOT / "output/series"; O = ROOT / "output/figures"; O.mkdir(parents=True, exist_ok=True)
N = json.load(open(ROOT / "output/numbers.json"))
rd = lambda n: list(csv.DictReader(open(S / n)))
LAB = {"tech": "Telecom and computers\n1991–2000", "housing": "Housing\n2000–2005 (jobs 2001–05)", "ai": "AI\n2023–2026"}

def bars(rows, a, b, la, lb, title, ylabel, fn):
    fig, ax = plt.subplots(figsize=(8, 5))
    x = range(len(rows)); va = [float(r[a]) for r in rows]; vb = [float(r[b]) for r in rows]
    ax.bar(x, va, label=la); ax.bar(x, vb, bottom=[v if v > 0 else 0 for v in va], label=lb)
    for i, (p, q) in enumerate(zip(va, vb)):
        ax.text(i, max(p, 0) + q + 0.03, f"{p + q:+.2f}", ha="center")
    ax.axhline(0, color="k", lw=0.8); ax.set_xticks(list(x)); ax.set_xticklabels([LAB[r["boom"]] for r in rows])
    ax.set_title(title); ax.set_ylabel(ylabel); ax.legend(); fig.tight_layout(); fig.savefig(O / fn, dpi=150); plt.close(fig)

bars(rd("fig1.csv"), "domestic", "imported", "Made in the United States", "Imported",
     "Figure 1. Increase in investment during three booms", "Percentage points of GDP", "figure1.png")
bars(rd("fig2.csv"), "tech_pct", "construction_pct", "Technology industries", "Construction (and electrical equipment for AI)",
     "Figure 2. Jobs in industries tied to three booms", "Percent of payroll jobs at the start", "figure2.png")

r3 = sorted(rd("fig3.csv"), key=lambda r: float(r["real_pct_change"]))
fig, ax = plt.subplots(figsize=(8, 5)); ax.barh([r["type"] for r in r3], [float(r["real_pct_change"]) for r in r3])
ax.set_title(f"Figure 3. Private construction spending, real, {N['constr_base_month'][:7]} to {N['constr_latest_month'][:7]}")
ax.set_xlabel("Percent change"); fig.tight_layout(); fig.savefig(O / "figure3.png", dpi=150); plt.close(fig)

r4 = rd("fig4_residential.csv")
fig, ax = plt.subplots(figsize=(8, 5)); ax.plot([r["quarter"] for r in r4], [float(r["residential_pct_gdp"]) for r in r4])
ax.axhline(N["res_share_avg_since_1990"], ls="--", color="gray"); ax.set_xticks(ax.get_xticks()[::20])
ax.set_title("Figure 4. Residential investment, percent of GDP, since 1990"); fig.tight_layout(); fig.savefig(O / "figure4.png", dpi=150); plt.close(fig)

r5 = rd("fig5_rates.csv")
fig, ax = plt.subplots(figsize=(8, 5)); x = range(len(r5))
p = [float(r["expected_path_change"]) for r in r5]; t = [float(r["term_premium_change"]) for r in r5]
ax.bar(x, p, label="Expected path of short rates"); ax.bar(x, t, bottom=[min(v, 0) if q < 0 else (v if v > 0 and q > 0 else 0) for v, q in zip(p, t)], label="Term premium")
ax.plot(x, [float(r["yield_change"]) for r in r5], "kD", label="10-year yield"); ax.axhline(0, color="k", lw=0.8)
ax.set_xticks(list(x)); ax.set_xticklabels([r["date"][:7] for r in r5], rotation=45); ax.legend()
ax.set_title("Figure 5. Change in the 10-year Treasury yield since the end of 2025"); fig.tight_layout(); fig.savefig(O / "figure5.png", dpi=150); plt.close(fig)
print("figures written to", O)
