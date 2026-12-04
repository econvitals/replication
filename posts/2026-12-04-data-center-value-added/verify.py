#!/usr/bin/env python3
"""verify.py: check the rebuilt numbers (output/numbers.json) against the numbers in the Chart of the
Day text and chart (expected.csv, typed from the published text and chart, never from the output).

A row passes when |rebuilt - expected| <= tol (half a unit of the last printed digit), or, for a
comparison row ("a > b"), when the comparison holds. Writes output/verify_report.csv; exit status 1
if anything fails.
"""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
nums = json.load(open(ROOT / "output" / "numbers.json"))["numbers"]
rows, fails = [], 0
with open(ROOT / "expected.csv") as f:
    for r in csv.DictReader(f):
        m = r["metric"]
        if ">" in m:
            a, b = (x.strip() for x in m.split(">"))
            ok = nums[a] > nums[b]; got = f"{nums[a]} > {nums[b]}"
        else:
            got = nums.get(m)
            ok = got is not None and abs(got - float(r["expected"])) <= float(r["tol"]) + 1e-9
        fails += not ok
        rows.append({**r, "rebuilt": got, "result": "PASS" if ok else "FAIL"})
        print(f"{'PASS' if ok else 'FAIL'}  {m:38s} expected {r['expected']:>6s}  rebuilt {got}")
with open(ROOT / "output" / "verify_report.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"verify: {len(rows) - fails} PASS, {fails} FAIL")
sys.exit(1 if fails else 0)
