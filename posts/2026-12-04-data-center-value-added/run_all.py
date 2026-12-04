#!/usr/bin/env python3
"""run_all.py: rebuild every number in the December 4, 2026 Chart of the Day on U.S. imports of
data-center goods (gross and value added) from the frozen inputs in data/, then run verify.py.

    python run_all.py

Writes output/value_added.csv (the chart), output/us_by_country.csv and output/mexico_by_partner.csv
(the two comparisons with 2022), output/origin_shares.csv (the shares used for each exporting
country) and output/numbers.json (every number verify.py checks). README.md explains the method.
Standard library only. No network, no keys.
"""
import csv, json, subprocess, sys
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
D, OUT = ROOT / "data", ROOT / "output"

# ── definitions ──────────────────────────────────────────────────────────────────────────────
CHART_WINDOW = "12m_2026-09"
# Comtrade HS lines that match the four Census end-use categories; telephone sets subtracted
HS_PLUS = {"8471", "847330", "8541", "8542", "8517"}
HS_MINUS = {"851711", "851712", "851713", "851714", "851718"}
# ADB MRIO economy code -> Census country name (the 62 ADB economies; "RoW" is the rest)
ADB2CENSUS = {'AUS': 'AUSTRALIA', 'AUT': 'AUSTRIA', 'BEL': 'BELGIUM', 'BGR': 'BULGARIA',
 'BRA': 'BRAZIL', 'CAN': 'CANADA', 'SWI': 'SWITZERLAND', 'PRC': 'CHINA', 'CYP': 'CYPRUS',
 'CZE': 'CZECH REPUBLIC', 'GER': 'GERMANY', 'DEN': 'DENMARK', 'SPA': 'SPAIN', 'EST': 'ESTONIA',
 'FIN': 'FINLAND', 'FRA': 'FRANCE', 'UKG': 'UNITED KINGDOM', 'GRC': 'GREECE', 'HRV': 'CROATIA',
 'HUN': 'HUNGARY', 'INO': 'INDONESIA', 'IND': 'INDIA', 'IRE': 'IRELAND', 'ITA': 'ITALY',
 'JPN': 'JAPAN', 'KOR': 'KOREA, SOUTH', 'LTU': 'LITHUANIA', 'LUX': 'LUXEMBOURG', 'LVA': 'LATVIA',
 'MEX': 'MEXICO', 'MLT': 'MALTA', 'NET': 'NETHERLANDS', 'NOR': 'NORWAY', 'POL': 'POLAND',
 'POR': 'PORTUGAL', 'ROM': 'ROMANIA', 'RUS': 'RUSSIA', 'SVK': 'SLOVAKIA', 'SVN': 'SLOVENIA',
 'SWE': 'SWEDEN', 'TUR': 'TURKEY', 'TAP': 'TAIWAN', 'BAN': 'BANGLADESH', 'MAL': 'MALAYSIA',
 'PHI': 'PHILIPPINES', 'THA': 'THAILAND', 'VIE': 'VIETNAM', 'KAZ': 'KAZAKHSTAN',
 'MON': 'MONGOLIA', 'SRI': 'SRI LANKA', 'PAK': 'PAKISTAN', 'FIJ': 'FIJI', 'LAO': 'LAOS',
 'BRU': 'BRUNEI', 'BHU': 'BHUTAN', 'KGZ': 'KYRGYZSTAN', 'CAM': 'CAMBODIA', 'MLD': 'MALDIVES',
 'NEP': 'NEPAL', 'SIN': 'SINGAPORE', 'HKG': 'HONG KONG'}
# Comtrade M49 partner code -> ADB code (490 = "Other Asia, nes" = Taiwan)
M49 = {842: "USA", 156: "PRC", 490: "TAP", 410: "KOR", 704: "VIE", 458: "MAL", 764: "THA",
       392: "JPN", 702: "SIN", 608: "PHI", 344: "HKG", 276: "GER", 528: "NET", 372: "IRE",
       356: "IND", 360: "INO", 124: "CAN", 250: "FRA", 826: "UKG", 380: "ITA", 724: "SPA", 484: "MEX"}
# Countries whose shares are updated: Census name, Comtrade reporter, last month of its own data
UPDATE = {"MEX": ("MEXICO", "484", "2026-08"), "THA": ("THAILAND", "764", "2026-05"),
          "MAL": ("MALAYSIA", "458", "2026-09"), "VIE": ("VIETNAM", "704", "2026-07")}
VNM_PARTNERS = {"CHN": 156, "TWN": 490, "KOR": 410, "JPN": 392, "USA": 842, "MYS": 458,
                "IRL": 372, "ISR": 376, "PHL": 608, "SGP": 702, "HKG": 344}
VNM_MEASURED = {"JPN": ("392", "window"), "MYS": ("458", "window"), "KOR": ("410", "2025")}
CHART_ROWS = [("Taiwan", "TAIWAN"), ("Mexico", "MEXICO"), ("Vietnam", "VIETNAM"),
              ("Thailand", "THAILAND"), ("South Korea", "KOREA, SOUTH"), ("Malaysia", "MALAYSIA"),
              ("China", "CHINA"), ("Japan", "JAPAN"), ("United States", "UNITED STATES")]


# ── inputs ───────────────────────────────────────────────────────────────────────────────────
def census():
    t = defaultdict(lambda: defaultdict(float))
    with open(D / "census_us_imports.csv") as f:
        for r in csv.DictReader(f):
            t[r["window"]][r["country"]] += float(r["dollars"])
    return t


def months_ending(end, n=12):
    y, m = int(end[:4]), int(end[5:])
    out = []
    for _ in range(n):
        out.append(f"{y}{m:02d}")
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return set(out)


COMTRADE = []
with open(D / "comtrade.csv") as f:
    for r in csv.DictReader(f):
        COMTRADE.append((r["reporter"], r["flow"], r["freq"], r["period"], int(r["partner"]),
                         r["hs"], float(r["dollars"])))


def ct(reporter, flow, freq, periods, partner=None):
    """{partner: $} of the matching HS lines, telephone sets subtracted; partner 0 = World."""
    t = defaultdict(float)
    for rep, fl, fq, per, p, hs, v in COMTRADE:
        if rep == reporter and fl == flow and fq == freq and per in periods and (partner is None or p == partner):
            t[p] += (1 if hs in HS_PLUS else -1 if hs in HS_MINUS else 0) * v
    return t


IMTS = defaultdict(dict)
with open(D / "imf_imts_vietnam.csv") as f:
    for r in csv.DictReader(f):
        IMTS[(r["indicator"], r["partner"])][r["month"]] = float(r["dollars"])


def imts(ind, cp, months):
    return sum(IMTS[(ind, cp)][m] for m in months)


def adb_shares():
    with open(D / "adb_mrio_2024_c14_origin_shares.csv") as f:
        rd = csv.reader(f)
        hdr = next(rd)[1:]
        return {r[0]: dict(zip(hdr, map(float, r[1:]))) for r in rd}


# ── the 2026 update ──────────────────────────────────────────────────────────────────────────
def own_growth(a3):
    _, rep, end = UPDATE[a3]
    win = months_ending(end)
    M24, ML = ct(rep, "M", "A", {"2024"}), ct(rep, "M", "M", win)
    X24, XL = ct(rep, "X", "A", {"2024"})[0], ct(rep, "X", "M", win)[0]
    dM = {k: ML.get(k, 0) - M24.get(k, 0) for k in set(ML) | set(M24) if k != 0}
    return dM, ML[0] - M24[0], XL - X24, {}


def vietnam_growth(C):
    yr = lambda y: [f"{y}-{m:02d}" for m in range(1, 13)]
    win = sorted(f"{p[:4]}-{p[4:]}" for p in months_ending("2026-07"))
    v23 = ct("704", "M", "A", {"2023"})
    dM, notes, listed23, listed_d = {}, {}, 0.0, 0.0
    for cp, code in VNM_PARTNERS.items():
        dj = imts("MG_CIF_USD", cp, win) - imts("MG_CIF_USD", cp, yr(2024))
        if cp in VNM_MEASURED:
            rep, w = VNM_MEASURED[cp]
            base = ct(rep, "X", "A", {"2024"}, 704)[704]
            if w == "window":
                share = (ct(rep, "X", "M", months_ending("2026-07"), 704)[704] - base) / dj
            else:
                share = (ct(rep, "X", "A", {w}, 704)[704] - base) / \
                    (imts("MG_CIF_USD", cp, yr(int(w))) - imts("MG_CIF_USD", cp, yr(2024)))
            share = min(1.0, max(0.0, share))
        else:
            share = min(1.0, 2 * v23.get(code, 0) / imts("MG_CIF_USD", cp, yr(2023)))
        dM[code] = share * dj
        notes[cp] = {"total_import_growth_bn": round(dj / 1e9, 2), "data_center_share_of_growth": round(share, 3)}
        listed23 += v23.get(code, 0); listed_d += dj
    rest_d = imts("MG_CIF_USD", "G001", win) - imts("MG_CIF_USD", "G001", yr(2024)) - listed_d
    rest_lvl = (v23[0] - listed23) / (imts("MG_CIF_USD", "G001", yr(2023))
                                      - sum(imts("MG_CIF_USD", c, yr(2023)) for c in VNM_PARTNERS))
    dM["rest"] = min(1.0, 2 * rest_lvl) * rest_d
    x23 = ct("704", "X", "A", {"2023"})
    nonus = lambda ms: imts("XG_FOB_USD", "G001", ms) - imts("XG_FOB_USD", "USA", ms)
    nonus24 = (x23[0] - x23[842]) * nonus(yr(2024)) / nonus(yr(2023))
    d_nonus = nonus24 * (nonus(win) / nonus(yr(2024)) - 1)
    dX = C["12m_2026-07"]["VIETNAM"] - C["2024"]["VIETNAM"] + d_nonus
    return dM, sum(dM.values()), dX, notes


def updated(a3, sh, C):
    cname, _, end = UPDATE[a3]
    dM, dMtot, dXworld, notes = vietnam_growth(C) if a3 == "VIE" else own_growth(a3)
    dom = max(0.0, 1 - dMtot / dXworld) if dXworld > 0 else 1.0
    pos = {k: v for k, v in dM.items() if v > 0}
    inc = {a3: dom}
    for k, v in pos.items():
        w = (1 - dom) * v / sum(pos.values())
        j = M49.get(k)
        for o, s in (sh[j].items() if j in sh else [("RoW", 1.0)]):
            inc[o] = inc.get(o, 0) + w * s
    b = min(C["2024"][cname] / C[CHART_WINDOW][cname], 1.0)
    new = {o: b * sh[a3].get(o, 0) + (1 - b) * inc.get(o, 0) for o in set(sh[a3]) | set(inc)}
    info = {"us_imports_2024_bn": round(C["2024"][cname] / 1e9, 2),
            f"us_imports_12m_to_{end}_bn": round(C[f"12m_{end}"][cname] / 1e9, 2),
            "own_import_growth_bn": round(dMtot / 1e9, 2), "own_export_growth_bn": round(dXworld / 1e9, 2),
            "domestic_share_of_growth": round(dom, 3), "own_share_2024_table": round(sh[a3][a3], 3),
            "own_share_updated": round(new[a3], 3), **({"vietnam_partners": notes} if notes else {})}
    return new, info


# ── main ─────────────────────────────────────────────────────────────────────────────────────
def main():
    OUT.mkdir(exist_ok=True)
    C = census()
    sh = adb_shares()
    info = {}
    base = {k: dict(v) for k, v in sh.items()}
    for a3 in UPDATE:
        sh[a3], info[a3] = updated(a3, base, C)
    c2a = {v: k for k, v in ADB2CENSUS.items()}
    gross = C[CHART_WINDOW]
    origin = defaultdict(float)
    for name, g in gross.items():
        k = c2a.get(name)
        if k is None:                       # outside ADB's 62 economies: all its own value
            origin[name] += g; continue
        for j, s in sh[k].items():
            origin["UNITED STATES" if j == "USA" else ADB2CENSUS.get(j, j)] += g * s
    tg, to = sum(gross.values()), sum(origin.values())
    assert abs(tg - to) < 1e3, (tg, to)

    nums = {}
    rows, sg, so = [], 0.0, 0.0
    for lab, k in CHART_ROWS:
        a, b = gross.get(k, 0) / 1e9, origin.get(k, 0) / 1e9
        sg += a; so += b
        rows.append((lab, round(a, 1), round(b, 1)))
    rows.append(("All other", round(tg / 1e9 - sg, 1), round(to / 1e9 - so, 1)))
    with open(OUT / "value_added.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["country", "gross_bn", "value_added_bn"]); w.writerows(rows)
    for lab, a, b in rows:
        nums[f"gross_{lab}"] = a; nums[f"value_added_{lab}"] = b
    nums["total_bn"] = round(tg / 1e9, 1)

    us = [(lab, round(C["2022"].get(k, 0) / 1e9, 1), round(gross.get(k, 0) / 1e9, 1)) for lab, k in CHART_ROWS[:7]]
    us.append(("All other", round((sum(C["2022"].values()) - sum(C["2022"].get(k, 0) for _, k in CHART_ROWS[:7])) / 1e9, 1),
               round((tg - sum(gross.get(k, 0) for _, k in CHART_ROWS[:7])) / 1e9, 1)))
    with open(OUT / "us_by_country.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["country", "y2022_bn", "12m_to_2026-09_bn"]); w.writerows(us)

    m22 = ct("484", "M", "M", {f"2022{m:02d}" for m in range(1, 13)})
    mL = ct("484", "M", "M", months_ending("2026-08"))
    MEXROWS = [("Taiwan", 490), ("Vietnam", 704), ("China", 156), ("Malaysia", 458),
               ("South Korea", 410), ("United States", 842), ("Thailand", 764)]
    mex = [(lab, round(m22.get(c, 0) / 1e9, 1), round(mL.get(c, 0) / 1e9, 1)) for lab, c in MEXROWS]
    mex.append(("All other", round((m22[0] - sum(m22.get(c, 0) for _, c in MEXROWS)) / 1e9, 1),
                round((mL[0] - sum(mL.get(c, 0) for _, c in MEXROWS)) / 1e9, 1)))
    with open(OUT / "mexico_by_partner.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["partner", "y2022_bn", "12m_to_2026-08_bn"]); w.writerows(mex)
    for lab, a, b in mex:
        nums[f"mexico_from_{lab}_2022"] = a; nums[f"mexico_from_{lab}_latest"] = b

    with open(OUT / "origin_shares.csv", "w", newline="") as f:
        w = csv.writer(f); keys = sorted(sh)
        w.writerow(["exporter"] + keys)
        for k in keys:
            w.writerow([k] + [f"{sh[k].get(o, 0):.6f}" for o in keys])
    json.dump({"numbers": nums, "updates": info}, open(OUT / "numbers.json", "w"), indent=1)
    for lab, a, b in rows:
        print(f"{lab:15s} gross {a:6.1f}  value added {b:6.1f}")
    return subprocess.call([sys.executable, str(ROOT / "verify.py")])


if __name__ == "__main__":
    sys.exit(main())
