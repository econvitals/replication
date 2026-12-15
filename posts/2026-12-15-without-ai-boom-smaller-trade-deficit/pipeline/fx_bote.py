"""How much stronger would the dollar have to be to offset the rise in the data-center goods deficit since 2022?
ΔNX/Y ≈ −[εx·X/Y + (εm − 1)·π·M/Y]·d  for a log appreciation d: export volumes fall εx·d at unchanged dollar
prices; import dollar prices fall π·d and volumes rise εm·π·d, so the import bill moves (εm − 1)·π·d.
Shares are non-data-center exports and imports of goods and services, 2026 H1, BOP basis."""
import csv, json
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ita = defaultdict(dict)
for r in csv.DictReader(open(ROOT / "raw/ita_long.csv")): ita[r["indicator"]][r["date"]] = float(r["value"])
nipa = {}
for r in csv.DictReader(open(ROOT / "raw/nipa_long.csv")):
    if r["table"] == "T10105" and r["freq"] == "Q" and r["SeriesCode"] == "A191RC": nipa[r["TimePeriod"]] = float(r["value"]) / 4
qs = ["2026-01-01", "2026-04-01"]; gq = nipa["2026Q1"] + nipa["2026Q2"]
DCX = ["ExpGdsComp", "ExpGdsCompAccPeriAndParts", "ExpGdsSemiconductors", "ExpGdsTelecomEquip"]
DCM = [k.replace("Exp", "Imp") for k in DCX]
X = sum(ita["ExpGdsServ"][q] for q in qs) / gq * 100; M = sum(ita["ImpGdsServ"][q] for q in qs) / gq * 100
xdc = sum(ita[k][q] for k in DCX for q in qs) / gq * 100; mdc = sum(ita[k][q] for k in DCM for q in qs) / gq * 100
Xn, Mn = X - xdc, M - mdc
F = json.load(open(ROOT / "data/facts.json")); target = -(F["trade"]["ytd_dc"] - F["trade"]["dc_2022_share"])
cases = {"more responsive": (1.0, 1.5, 0.5), "central": (0.75, 0.75, 0.3), "less responsive": (0.5, 0.5, 0.2)}
out = {"X_nonDC": Xn, "M_nonDC": Mn, "X": X, "M": M, "target_pp": target, "cases": {}}
for k, (ex, em, pi) in cases.items():
    per10 = (ex * Xn + (em - 1) * pi * Mn) * 0.10
    out["cases"][k] = {"eps_x": ex, "eps_m": em, "passthrough": pi, "dNX_per_10pct": per10,
                       "exports_part": ex * Xn * 0.1, "imports_part": (em - 1) * pi * Mn * 0.1,
                       "needed_appreciation_pct": 100 * target / (per10 * 10)}
# IMF WEO (Oct 2015) cross-check: 10% → 1.5% of GDP for the average economy; scale by openness (US trade/GDP vs sample)
out["imf_note"] = "IMF WEO Oct 2015 ch. 3: 10% real effective depreciation → ~1.5% of GDP rise in real net exports on average (economies far more open than the U.S.)."
json.dump(out, open(ROOT / "data/fx_bote.json", "w"), indent=1)
print(json.dumps(out, indent=1))
