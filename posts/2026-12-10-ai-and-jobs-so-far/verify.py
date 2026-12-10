#!/usr/bin/env python3
"""verify.py: check the rebuilt numbers against the numbers printed in the post.

expected.csv holds every number in the post's text, its table and its figures, typed from the post itself (never
from the rebuilt output), with the sentence, table cell or chart label it comes from. A row passes when
  * expected and tol are given:  |rebuilt - expected| <= tol, where tol is half a unit of the post's last printed
    digit (so "38 percent" passes for anything that rounds to 38), plus 0.0005 for table cells and chart labels;
    counts are exact (tol 0); "about" numbers carry the tolerance stated in the row's note; values read off a
    chart without a printed label carry a reading tolerance (kind "read");
  * lo and/or hi are given:       lo <= rebuilt <= hi (qualitative statements, with the test spelled out in the note);
  * the expected value is text:   an exact match.
Rows of kind "cited" are facts from elsewhere that this package does not compute; they are listed, not checked.
Rows of kind "unconfirmed" are statements the computed test does not support; they are listed with the rebuilt
value as NOT CONFIRMED (see the README), and do not count as failures.

    python verify.py         # PASS / FAIL for every row; exit status 1 if anything fails
Writes output/verify_report.csv.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def check(row, nums):
    if row["kind"] == "cited":
        return "CITED", None, "not computed here"
    m = row["metric"]
    if m not in nums:
        return "FAIL", None, "not computed"
    v, exp = nums[m], row["expected"]
    if exp != "" and num(exp) is None:
        ok = str(v) == exp
        rule = f"expected {exp}"
    else:
        v = float(v)
        lo, hi = num(row["lo"]), num(row["hi"])
        if lo is not None or hi is not None:
            ok = (lo is None or v >= lo) and (hi is None or v <= hi)
            rule = f"range [{'-inf' if lo is None else f'{lo:g}'}, {'inf' if hi is None else f'{hi:g}'}]"
        else:
            e, t = float(exp), float(row["tol"])
            ok = abs(v - e) <= t + 1e-9
            rule = f"expected {e:g} ± {t:g}"
    if row["kind"] == "unconfirmed":
        return ("PASS" if ok else "NOT CONFIRMED"), v, rule
    return ("PASS" if ok else "FAIL"), v, rule


def main():
    if not (OUT / "numbers.json").exists():
        sys.exit("verify: output/numbers.json is missing; run python run_all.py first")
    nums = json.loads((OUT / "numbers.json").read_text())
    rows = list(csv.DictReader(open(ROOT / "expected.csv", encoding="utf-8")))
    out = []
    for r in rows:
        status, v, rule = check(r, nums)
        out.append({**r, "rebuilt": v, "rule": rule, "status": status})
    w = max(len(r["id"]) for r in rows)
    STATUSES = ("PASS", "FAIL", "CITED", "NOT CONFIRMED")
    for where in ("text", "table", "figure"):
        sub = [o for o in out if o["where"] == where]
        n = {s: sum(o["status"] == s for o in sub) for s in STATUSES}
        print(f"\n== {where}: {n['PASS']} pass, {n['FAIL']} fail, {n['CITED']} cited, {n['NOT CONFIRMED']} not confirmed (of {len(sub)})")
        for o in sub:
            v = o["rebuilt"]
            vs = "" if v is None else (v if isinstance(v, str) else f"{v:.3f}")
            q = o["quote"] if len(o["quote"]) <= 80 else o["quote"][:77] + "..."
            print(f"{o['status']:13s}  {o['id']:<{w}s}  {vs[:24]:>12}  {o['rule'][:34]:<34s}  {q}")
    with open(OUT / "verify_report.csv", "w", newline="", encoding="utf-8") as f:
        dw = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        dw.writeheader()
        dw.writerows(out)
    n = {s: sum(o["status"] == s for o in out) for s in STATUSES}
    checked = len(rows) - n["CITED"]
    print(f"\nverify: {n['PASS']} PASS, {n['FAIL']} FAIL out of {checked} checked numbers and statements from the post"
          f" ({n['CITED']} cited from elsewhere and listed, not checked; {n['NOT CONFIRMED']} not confirmed, listed above)")
    sys.exit(1 if n["FAIL"] else 0)


if __name__ == "__main__":
    main()
