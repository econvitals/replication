"""Assemble check.json from the sections' check-<name>.json fragments (each a JSON list of compare entries, in
tools/check_all.py's format). Run after changing a fragment: python measures/ai-monitor/merge_checks.py"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
compare, keys = [], set()
for f in sorted(HERE.glob("check-*.json")):
    frag = json.loads(f.read_text())
    compare += frag.get("compare", [])
    keys |= set(frag.get("needs_keys", []))
doc = {"status": "reproduces", "timeout_seconds": 900, "needs_keys": sorted(keys),
       "note": "Each section's own README part says what is exact and what is within a tolerance. The household-survey section is run by hand (IPUMS microdata) and is not in the nightly comparison.",
       "compare": compare}
(HERE / "check.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
print(f"check.json: {len(compare)} series, keys {sorted(keys)}")
