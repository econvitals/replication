#!/usr/bin/env python3
"""run_all.py: rebuild every number in “Growth Helps the Budget Twice” from the frozen inputs, then verify them.

    python run_all.py          # Python 3.11+, standard library only; no network
Writes output/numbers.json, output/table1_cbo_rule_of_thumb.csv, output/table2_primary_deficit_pieces.csv,
output/figure1_debt_primary.csv, output/table4_growth_needed.csv, output/appendix_figures_1_3.csv, output/appendix_figure_4.csv and output/verify_report.csv.
"""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "code"))
OUT = ROOT / "output"; OUT.mkdir(exist_ok=True)
import post  # noqa: E402
nums = post.main()
import appendix  # noqa: E402
nums.update(appendix.main(OUT))
nums["fig1_rate_minus_growth_2036"] = round(nums["fig1_rate_rise_2036"] - nums["fig1_base_gdp"], 4)
nums["fig1_base_minus_target_2056"] = round(nums["fig1_base_debt_2056"] - nums["target_debt_2026"], 4)
(OUT / "numbers.json").write_text(json.dumps(nums, indent=1))
(OUT / "skipped.json").write_text("{}")
print(f"run_all: {len(nums)} numbers rebuilt")
sys.exit(subprocess.run([sys.executable, str(ROOT / "verify.py")]).returncode)
