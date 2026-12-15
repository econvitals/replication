"""Freeze U.S. exports of gold (HS 7108 unwrought gold + HS 7115 other articles of precious metal, which is how most bars
were classified in 2025–26) by destination, January–September 2026, from the Census Bureau's international trade API.
Needs a free Census API key in CENSUS_API_KEY. Writes raw/census_gold_exports_by_country_2026.json."""
import json, os, sys, urllib.parse, urllib.request
from pathlib import Path
key = os.environ.get("CENSUS_API_KEY") or (sys.argv[1] if len(sys.argv) > 1 else "")
tot, by = 0.0, {}
for m in range(1, 10):
    for hs in ("7108", "7115"):
        q = urllib.parse.urlencode({"get": "CTY_CODE,CTY_NAME,ALL_VAL_MO", "E_COMMODITY": hs, "COMM_LVL": "HS4", "time": f"2026-{m:02d}", "key": key})
        rows = json.load(urllib.request.urlopen("https://api.census.gov/data/timeseries/intltrade/exports/hs?" + q, timeout=60))
        for x in rows[1:]:
            d = dict(zip(rows[0], x)); c = d["CTY_CODE"]
            if c == "-": tot += float(d["ALL_VAL_MO"])
            elif len(c) == 4 and c[0] in "123456789" and not c.endswith("XXX"):
                by[d["CTY_NAME"].title()] = by.get(d["CTY_NAME"].title(), 0) + float(d["ALL_VAL_MO"])
top = dict(sorted(by.items(), key=lambda t: -t[1])[:8])
out = {"source": "Census Bureau international trade API, exports by HS commodity (7108 + 7115), January–September 2026, fetched 2026-12-15",
       "total_bn": tot / 1e9, "by_country_bn": {k: v / 1e9 for k, v in top.items()}}
json.dump(out, open(Path(__file__).resolve().parents[1] / "raw" / "census_gold_exports_by_country_2026.json", "w"), indent=1)
print(out)
