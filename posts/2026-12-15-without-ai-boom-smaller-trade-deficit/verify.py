"""Check every rebuilt number (out/facts.json) against the post (expected.csv, typed from the post's text, tables and
figures). A row with `expected` passes when |value − expected| <= tol; a row with lo/hi passes when the value is in range."""
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
F = json.load(open(ROOT / "out" / "facts.json"))
ok = bad = 0
for r in csv.DictReader(open(ROOT / "expected.csv")):
    v = F.get(r["metric"])
    if v is None:
        print(f"FAIL {r['id']}: no value for {r['metric']}"); bad += 1; continue
    v = float(v)
    if r["expected"] != "":
        good = abs(v - float(r["expected"])) <= float(r["tol"] or 0) + 1e-9
        want = f"{r['expected']} ± {r['tol']}"
    else:
        good = (r["lo"] == "" or v >= float(r["lo"]) - 1e-9) and (r["hi"] == "" or v <= float(r["hi"]) + 1e-9)
        want = f"[{r['lo'] or '−∞'}, {r['hi'] or '∞'}]"
    if good: ok += 1
    else:
        bad += 1; print(f"FAIL {r['id']} ({r['where']}): {r['metric']} = {v:.4f}, post says {want} — “{r['quote']}”")
print(f"verify: {ok} PASS, {bad} FAIL")
sys.exit(1 if bad else 0)
