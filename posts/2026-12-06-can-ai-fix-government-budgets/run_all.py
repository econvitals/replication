#!/usr/bin/env python3
"""run_all.py: rebuild every number in "AI Will Help Budgets, Unlikely to Save Them" from the frozen inputs, then verify them.

    python run_all.py          # needs Python 3.11+ and Node.js 18+ (for the cross-country engine); no network
Writes output/numbers.json, output/figure1_productivity_by_cycle.csv, output/figure2_us_debt.csv,
output/table4_productivity_needed.csv and output/verify_report.csv.
"""
import csv, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "code"))
OUT = ROOT / "output"; OUT.mkdir(exist_ok=True)

import productivity, us  # noqa: E402

nums = {}
nums.update(productivity.main())
nums.update(us.main())
subprocess.run(["node", str(ROOT / "code" / "countries.mjs")], check=True, stdout=subprocess.DEVNULL)
C = json.loads((OUT / "countries.json").read_text())
for iso, r in C.items():
    k = iso.lower()
    nums[f"{k}_real_gdp_growth"] = round(r["gavg"], 4)
    nums[f"{k}_fiscal_gap"] = round(r["gap"], 4)
    for c in ("good", "base", "bad"):
        nums[f"{k}_need_{c}"] = round(r[f"need_{c}"], 4)
    nums[f"{k}_bad_minus_base"] = round(r["need_bad"] - r["need_base"], 4)
nums["usa_bad_minus_base"] = round(nums["us_need_bad"] - nums["us_need_base"], 4)
nums["max_good_need_excluding_kor"] = round(max([nums["us_need_good"]] + [r["need_good"] for i, r in C.items() if i != "KOR"]), 4)
nums["min_bad_minus_base"] = round(min([nums["usa_bad_minus_base"]] + [r["need_bad"] - r["need_base"] for i, r in C.items() if r["need_base"] > 0]), 4)
nums["max_bad_minus_base"] = round(max([nums["usa_bad_minus_base"]] + [r["need_bad"] - r["need_base"] for r in C.values()]), 4)
# revised text (2026-12-06): "rise by up to about 0.6 ... except in Germany and the Netherlands" (the Netherlands about the same, Germany less)
nums["max_bad_minus_base_excl_deu_nld"] = round(max([nums["usa_bad_minus_base"]] + [r["need_bad"] - r["need_base"] for i, r in C.items() if i not in ("DEU", "NLD")]), 4)

names = {"AUS": "Australia (federal)", "CAN": "Canada (federal)", "FRA": "France", "DEU": "Germany", "ITA": "Italy", "JPN": "Japan",
         "KOR": "Korea", "NLD": "Netherlands", "ESP": "Spain", "GBR": "United Kingdom"}
with open(OUT / "table4_productivity_needed.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["economy", "real_gdp_growth", "fiscal_gap", "need_good", "need_base", "need_bad"])
    for iso, nm in names.items():
        r = C[iso]; w.writerow([nm] + [f"{x:.3f}" for x in (r["gavg"], r["gap"], r["need_good"], r["need_base"], r["need_bad"])])
    w.writerow(["United States"] + [f"{nums[k]:.3f}" for k in ("us_real_gdp_growth_2026_2056", "us_fiscal_gap", "us_need_good", "us_need_base", "us_need_bad")])

(OUT / "numbers.json").write_text(json.dumps(nums, indent=1))
(OUT / "skipped.json").write_text("{}")
print(f"run_all: {len(nums)} numbers rebuilt")
sys.exit(subprocess.run([sys.executable, str(ROOT / "verify.py")]).returncode)
