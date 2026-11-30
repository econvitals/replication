#!/usr/bin/env python3
"""verify.py: check every rebuilt number against the post (expected.csv, typed from the post, never from the output).

A row passes when |rebuilt - expected| <= tol, or lo <= rebuilt <= hi for a qualitative statement (the note says
what it means), or the rebuilt text matches. Rows marked CITED are numbers the post takes from elsewhere (an earlier
post, a paper, a market quote) and are listed, not checked. Exit status 1 if any row fails.
"""
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
N = json.load(open(ROOT / "output/numbers.json"))
def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None
res = {"PASS": 0, "FAIL": 0, "CITED": 0}; out = []
for r in csv.DictReader(open(ROOT / "expected.csv")):
    m = r["metric"]
    if m.startswith("CITED"):
        st, got = "CITED", ""
    else:
        got = N.get(m)
        if got is None: st = "FAIL"
        elif f(r["expected"]) is not None and f(r["tol"]) is not None: st = "PASS" if abs(float(got) - float(r["expected"])) <= float(r["tol"]) + 1e-9 else "FAIL"
        elif r["lo"] or r["hi"]:
            ok = (not r["lo"] or float(got) >= float(r["lo"])) and (not r["hi"] or float(got) <= float(r["hi"])); st = "PASS" if ok else "FAIL"
        else: st = "PASS" if str(got) in r["expected"].split("|") else "FAIL"
    res[st] += 1; out.append([r["id"], st, m, r["expected"] or f"[{r['lo']}, {r['hi']}]", got, r["quote"]])
    if st != "PASS": print(f"{st:5} {r['id']} {m} expected {r['expected'] or (r['lo'], r['hi'])} got {got} | {r['quote'][:80]}")
with open(ROOT / "output/verify_report.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["id", "status", "metric", "expected", "rebuilt", "quote"]); w.writerows(out)
print(f"verify: {res['PASS']} PASS, {res['FAIL']} FAIL, {res['CITED']} CITED (not checked)")
sys.exit(1 if res["FAIL"] else 0)
