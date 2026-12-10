#!/usr/bin/env python3
"""run_all.py: rebuild every number, table and figure in “AI and Jobs So Far: Some Losses, Low Unemployment, Record-Low
Churn” from the frozen inputs in data/, then check them against the post.

    python run_all.py          # about 15 seconds; no network

Writes output/numbers.json (every rebuilt number), the tables behind the figures (output/*.csv), Figures 1-6 and
Table 1 as PNGs, and output/verify_report.csv. Ends by running verify.py.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
sys.path.insert(0, str(ROOT / "code"))


def main():
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    import post_numbers
    import figures
    nums, series = post_numbers.main(OUT)
    (OUT / "numbers.json").write_text(json.dumps(nums, indent=1, ensure_ascii=False))
    print(f"run_all: {len(nums)} numbers rebuilt in {time.time() - t0:.0f} s", flush=True)
    figures.draw(OUT, series)
    print("run_all: Figures 1-6 and Table 1 written to output/", flush=True)
    sys.exit(subprocess.run([sys.executable, str(ROOT / "verify.py")]).returncode)


if __name__ == "__main__":
    main()
