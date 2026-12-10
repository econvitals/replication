"""AI Monitor, Productivity and the technology-investment charts of Investment and trade: rebuilds what
Econvitals computes itself on those tabs, from the publishers' own files. A fresh implementation of the
page's method, sharing no code with Econvitals' builders.

    python replicate.py productivity      # no key needed: every source here is a public flat file

PRODUCTIVITY (the page's lab/ai-monitor/prod.json)

1. OUTPUT PER HOUR, nonfarm business (BLS Productivity and Costs, series PRS85006093, from the bulk
   file download.bls.gov/pub/time.series/pr/pr.data.1.AllData). With I(q) the index in quarter q:
       rate since 2019 Q4  = 100 x ((I(latest) / I(2019 Q4)) ^ (1 / years) - 1),  years = quarters / 4
       pace 2007 Q4-2019 Q4 = 100 x ((I(2019 Q4) / I(2007 Q4)) ^ (1 / 12) - 1)
   rounded to four decimals; the two index levels as BLS prints them.

2. TOTAL FACTOR PRODUCTIVITY.
   Quarterly: the Federal Reserve Bank of San Francisco's series by John Fernald (quarterly_tfp.xlsx,
   sheet "quarterly"), business sector. The workbook gives each quarter's growth at an annual rate as
   400 x the change in the natural log. The index (2019 Q4 = 100) is 100 x exp(the sum of growth / 400)
   from 2019 Q4, forward and backward to 2007 Q4, rounded to three decimals. A pace from quarter a to b,
   percent a year, is 100 x (exp(sum of growth over a+1..b / 100 / (b - a)) - 1), rounded to four
   decimals, for total factor productivity (dtfp), its utilization-adjusted version (dtfp_util) and
   output per hour (dLP). The vintage is the readme sheet's "Produced on" date.
   Annual: BLS Total Factor Productivity (download.bls.gov/pub/time.series/mp), private nonfarm
   business: total factor productivity MPU4910012 and output per hour MPU4910062, as indexes with
   2019 = 100 (three decimals) and compounded rates since 2019 and over 2007-2019 (four decimals).

3. PRODUCTIVITY BY INDUSTRY AGAINST AI EXPOSURE. The industries are BLS's most detailed industry
   accounts in the same mp files: every industry whose NAICS list (in its name) contains no other
   industry's list (61 of them). Each of the 542 payroll industries in the site's Industries file
   (tools/trend-gaps/industries.json, a recorded input here: its own replication is industries.py) goes
   to the account whose NAICS prefix is the longest match for its first NAICS code, after three
   translations from the 2022 NAICS to BLS's 2017 edition: 513 is 2017's 511, 516 is placed with 515,
   and retail (44, 45) is one account. An account's exposure (and Felten score) is the average of its
   payroll industries' scores weighted by their average 2019 jobs (thousands). Its growth is output per
   hour's compounded annual rate from 2019 to the latest year (three decimals), beside the same for
   2007-2019 and total factor productivity since 2019. "Computer" industries are the accounts holding
   any member of the Industries file's "computer and software" group. Correlations (four decimals):
   Pearson's r and the slope of growth on exposure, unweighted and weighted by 2019 jobs, and r for
   growth less the 2007-2019 pace, for all accounts and without the computer ones.

TECHNOLOGY INVESTMENT (the page's lab/ai-monitor/invest.json), from BEA's quarterly flat file
apps.bea.gov/national/Release/TXT/NipaDataQ.txt (millions of dollars, annual rates): each series as a
percent of GDP (A191RC), three decimals. Information processing equipment and software (A679RC) from
1980, with its highest quarter before 2010; by kind from 2019: computers and peripheral equipment
(B935RC), other information processing equipment (Y034RC less B935RC), software (B985RC) and
data-center structures (LA001282, from 2020); GDP in billions from 2014; the latest quarter's levels.

Writes to output/ (prod_* and invest_*); check-productivity.json says what is compared with what.
"""
from __future__ import annotations

import io
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))     # the repository root, for common/
from common import econdata  # noqa: E402

FERNALD = "https://www.frbsf.org/wp-content/uploads/quarterly_tfp.xlsx"
BEA_Q = "https://apps.bea.gov/national/Release/TXT/NipaDataQ.txt"
INDUSTRIES = "tools/trend-gaps/industries.json"


def rate(a: float, b: float, years: float) -> float:
    """Compounded growth from a to b over `years`, percent a year."""
    return 100 * ((b / a) ** (1 / years) - 1)


def qdate(y: int, q: int) -> str:
    return f"{y}-{3 * q - 2:02d}-01"


def keyed(rows: dict, out: Path, name: str) -> None:
    """A two-column file of named values (key, value)."""
    pd.DataFrame({"key": list(rows), "value": list(rows.values())}).to_csv(out / name, index=False)


# ------------------------------------------------------------------------------ 1. output per hour
def output_per_hour(out: Path) -> dict:
    pr = econdata.bls_flat("pr", "pr.data.1.AllData")
    pr = pr[(pr["series_id"] == "PRS85006093") & pr["period"].str.fullmatch(r"Q0[1-4]")]
    idx = {(int(y), int(p[2])): float(v) for y, p, v in zip(pr["year"], pr["period"], pr["value"])}
    last = max(idx)
    years = (last[0] - 2019) + (last[1] - 4) / 4
    a, b, z = idx[(2007, 4)], idx[(2019, 4)], idx[last]
    keyed({"pace_2007q4_2019q4": round(rate(a, b, 12), 4), "rate_since_2019q4": round(rate(b, z, years), 4),
           "index_2019q4": b, "index_latest": z}, out, "prod_productivity.csv")
    return {"productivity": qdate(*last)}


# ------------------------------------------------------------------------------ 2. TFP, quarterly
def fernald(out: Path) -> tuple[dict, dict]:
    blob = econdata.get(FERNALD, binary=True, timeout=120)
    readme = pd.read_excel(io.BytesIO(blob), sheet_name="readme", header=None, dtype=str)
    produced = None
    for row in readme.itertuples(index=False):
        m = re.search(r"Produced on (\w+) (\d{1,2}), (\d{4})", " ".join(str(x) for x in row if isinstance(x, str)))
        if m:
            produced = pd.Timestamp(f"{m.group(1)} {m.group(2)} {m.group(3)}").strftime("%Y-%m-%d")
            break
    sheet = pd.read_excel(io.BytesIO(blob), sheet_name="quarterly", header=None)
    head_at = sheet.index[sheet[0].astype(str) == "date"][0]
    df = sheet.iloc[head_at + 1:].copy()
    df.columns = [str(c) for c in sheet.iloc[head_at]]
    df = df[df["date"].astype(str).str.fullmatch(r"\d{4}:Q[1-4]")]
    for c in ("dtfp", "dtfp_util", "dLP"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["dtfp", "dtfp_util"]).reset_index(drop=True)
    df["y"] = df["date"].str[:4].astype(int)
    df["q"] = df["date"].str[-1].astype(int)
    pos = {(y, q): i for i, (y, q) in enumerate(zip(df["y"], df["q"]))}
    i07, i19, n = pos[(2007, 4)], pos[(2019, 4)], len(df) - 1
    assert n - i19 == (df["y"].iat[-1] - 2019) * 4 + df["q"].iat[-1] - 4, "a quarter is missing after 2019 Q4"

    def level(c):        # log level relative to 2019 Q4, in units of growth/400, then 100 x exp
        g = df[c].to_numpy() / 400
        lv = {i19: 0.0}
        s = 0.0
        for i in range(i19 + 1, n + 1):
            s += g[i]
            lv[i] = s
        s = 0.0
        for i in range(i19, i07, -1):
            s -= g[i]
            lv[i - 1] = s
        return {i: 100 * math.exp(v) for i, v in lv.items()}

    def pace(c, a, b):
        return round(100 * (math.exp(df[c].iloc[a + 1:b + 1].sum() / 100 / (b - a)) - 1), 4)

    t, u = level("dtfp"), level("dtfp_util")
    chart = pd.DataFrame({"date": [qdate(df["y"][i], df["q"][i]) for i in range(i07, n + 1)],
                          "tfp": [round(t[i], 3) for i in range(i07, n + 1)],
                          "tfp_util": [round(u[i], 3) for i in range(i07, n + 1)]})
    chart.to_csv(out / "prod_tfp_quarterly.csv", index=False)
    rates = {}
    for span, (a, b) in (("since_2019q4", (i19, n)), ("pace_2007q4_2019q4", (i07, i19))):
        for c, name in (("dtfp", "tfp"), ("dtfp_util", "tfp_util"), ("dLP", "output_per_hour")):
            rates[f"fernald|{span}|{name}"] = pace(c, a, b)
    return rates, {"tfp_quarterly": qdate(df["y"].iat[-1], df["q"].iat[-1]), "fernald": produced}


# ------------------------------------------------------------------------------ BLS mp files
def mp_files():
    data = econdata.bls_flat("mp", "mp.data.1.AllData")
    data = data[data["period"] == "A01"]
    vals: dict[str, dict[int, float]] = {}
    for s, y, v in zip(data["series_id"], data["year"], pd.to_numeric(data["value"], errors="coerce")):
        if not math.isnan(v):
            vals.setdefault(s, {})[int(y)] = v
    return vals, econdata.bls_flat("mp", "mp.series"), econdata.bls_flat("mp", "mp.sector")


def tfp_annual(out: Path, vals) -> tuple[dict, dict]:
    t, l = vals["MPU4910012"], vals["MPU4910062"]
    last = max(t)
    pd.DataFrame({"date": [f"{y}-01-01" for y in sorted(t) if y >= 2007],
                  "tfp": [round(100 * t[y] / t[2019], 3) for y in sorted(t) if y >= 2007],
                  "lp": [round(100 * l[y] / l[2019], 3) if y in l else None for y in sorted(t) if y >= 2007]}
                 ).to_csv(out / "prod_tfp_annual.csv", index=False)
    rates = {"bls|since_2019|tfp": round(rate(t[2019], t[last], last - 2019), 4),
             "bls|since_2019|output_per_hour": round(rate(l[2019], l[last], last - 2019), 4),
             "bls|pace_2007_2019|tfp": round(rate(t[2007], t[2019], 12), 4),
             "bls|pace_2007_2019|output_per_hour": round(rate(l[2007], l[2019], 12), 4)}
    return rates, {"tfp_annual": str(last)}


# ------------------------------------------------------------------------------ 3. by industry
def naics_codes(name: str) -> list[str] | None:
    """The NAICS codes in a BLS industry name, ranges spelled out: '(NAICS 3364-3369)' -> 3364 ... 3369."""
    m = re.search(r"\(NAICS ([^)]*)\)", name)
    if not m or re.search(r"[A-Za-z]", m.group(1)):
        return None
    codes = []
    for part in (p.strip() for p in m.group(1).split(",")):
        if "-" in part:
            lo, hi = part.split("-")
            hi = lo[:len(lo) - len(hi)] + hi                 # '3364-9' style
            codes += [str(k) for k in range(int(lo), int(hi) + 1)]
        elif part:
            codes.append(part)
    return codes


def pearson(x, y, w=None):
    """(Pearson's r, slope of y on x), weighted when w is given; four decimals."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    w = np.ones(len(x)) if w is None else np.asarray(w, dtype=float)
    mx, my = (w * x).sum() / w.sum(), (w * y).sum() / w.sum()
    sxy, sxx, syy = (w * (x - mx) * (y - my)).sum(), (w * (x - mx) ** 2).sum(), (w * (y - my) ** 2).sum()
    return round(sxy / math.sqrt(sxx * syy), 4), round(sxy / sxx, 4)


def by_industry(out: Path, vals, series, sector) -> dict:
    names = dict(zip(sector["sector_code"], sector["sector_name"]))
    codes = {c: naics_codes(n) for c, n in names.items()}
    codes = {c: v for c, v in codes.items() if v}

    def contains(a, b):          # every code of b lies under some code of a
        return a != b and all(any(cb.startswith(ca) for ca in codes[a]) for cb in codes[b])
    leaves = [c for c in codes if not any(contains(c, o) for o in codes)]
    annual = series[series["duration_code"] == "2"]
    lp_id = dict(zip(annual.loc[annual["measure_code"] == "06", "sector_code"],
                     annual.loc[annual["measure_code"] == "06", "series_id"]))
    tfp_id = dict(zip(annual.loc[annual["measure_code"] == "01", "sector_code"],
                      annual.loc[annual["measure_code"] == "01", "series_id"]))

    def account(naics: str):
        k = naics.split(",")[0]
        k = {"513": "511", "516": "515"}.get(k[:3], k[:3]) + k[3:]
        if k[:2] in ("44", "45"):
            k = "44"
        hits = [(len(p), c) for c in leaves for p in codes[c] if k.startswith(p)]
        return max(hits, key=lambda h: h[0])[1] if hits else None

    J = econdata.published(INDUSTRIES)
    start = pd.Period(J["first"], "M")
    i19 = (pd.Period("2019-01", "M") - start).n
    tech = set(next(g["members"] for g in J["groups"] if g["id"] == "tech"))
    acc: dict[str, dict] = {}
    total = 0.0
    for x in J["ind"]:
        jobs = sum(x["v"][i19:i19 + 12]) / 12 / 10        # thousands; the file holds hundreds
        total += jobs
        c = account(x["k"])
        if c is None or c not in lp_id:
            continue
        a = acc.setdefault(c, {"jobs": 0.0, "g": 0.0, "f": 0.0, "n": 0, "tech": False})
        a["jobs"] += jobs
        a["g"] += x["g"] * jobs
        a["f"] += x["f"] * jobs
        a["n"] += 1
        a["tech"] |= x["c"] in tech
    rows = []
    for c, a in acc.items():
        d, t = vals[lp_id[c]], vals.get(tfp_id.get(c), {})
        last = max(d)
        rows.append({"code": c, "name": re.sub(r"\s*\(NAICS [^)]*\)", "", names[c]),
                     "payroll_industries": a["n"], "jobs_2019": round(a["jobs"], 1),
                     "exposure": round(a["g"] / a["jobs"], 4), "felten": round(a["f"] / a["jobs"], 4),
                     "growth": round(rate(d[2019], d[last], last - 2019), 3),
                     "pace_2007_2019": round(rate(d[2007], d[2019], 12), 3),
                     "tfp_growth": round(rate(t[2019], t[last], last - 2019), 3) if 2019 in t and last in t else None,
                     "computer": int(a["tech"]), "through": last})
    df = pd.DataFrame(rows).sort_values("exposure", ascending=False)
    df.to_csv(out / "prod_industry.csv", index=False)
    assert df["through"].nunique() == 1, "the industries end in different years"

    stats = {}
    for tag, sel in (("all", df), ("without_computer", df[df["computer"] == 0])):
        r, s = pearson(sel["exposure"], sel["growth"])
        rw, sw = pearson(sel["exposure"], sel["growth"], sel["jobs_2019"])
        rc, _ = pearson(sel["exposure"], sel["growth"] - sel["pace_2007_2019"])
        stats.update({f"{tag}|n": len(sel), f"{tag}|r": r, f"{tag}|slope": s, f"{tag}|r_weighted": rw,
                      f"{tag}|slope_weighted": sw, f"{tag}|r_change_in_pace": rc})
    keyed(stats, out, "prod_industry_stats.csv")
    covered = df["jobs_2019"].sum()
    keyed({"payroll_industries": len(J["ind"]), "assigned": int(df["payroll_industries"].sum()),
           "bls_industries": len(df), "share_of_jobs": round(covered / total, 4),
           "computer_share_of_jobs": round(df.loc[df["computer"] == 1, "jobs_2019"].sum() / covered, 4),
           "through": int(df["through"].iat[0])}, out, "prod_industry_summary.csv")
    return {"industry": str(int(df["through"].iat[0]))}


# ------------------------------------------------------------------------------ technology investment
def investment(out: Path) -> None:
    text = econdata.get(BEA_Q, timeout=300).lstrip("﻿")
    want = {"A191RC", "A679RC", "Y034RC", "B935RC", "B985RC", "LA001282"}
    lv: dict[str, dict[str, float]] = {c: {} for c in want}
    for line in text.splitlines():
        code, _, rest = line.partition(",")
        if code in want:
            per, _, v = rest.partition(",")
            lv[code][per] = float(v.strip().strip('"').replace(",", ""))
    gdp = lv["A191RC"]
    qs = sorted(gdp)                                     # "YYYYQn" sorts in time order
    when = lambda q: qdate(int(q[:4]), int(q[5]))        # noqa: E731
    pct = lambda c, q: round(lv[c][q] / gdp[q] * 100, 3)  # noqa: E731
    share = pd.DataFrame({"date": [when(q) for q in qs if q >= "1980Q1"],
                          "tech": [pct("A679RC", q) for q in qs if q >= "1980Q1"]})
    share.to_csv(out / "invest_tech_share.csv", index=False)
    early = share[share["date"] < "2010-01-01"]
    peak = early.loc[early["tech"].idxmax()]
    keyed({"date": peak["date"], "value": peak["tech"]}, out, "invest_peak.csv")
    pq = [q for q in qs if q >= "2019Q1"]
    pd.DataFrame({"date": [when(q) for q in pq],
                  "computers": [pct("B935RC", q) for q in pq],
                  "other_equipment": [round((lv["Y034RC"][q] - lv["B935RC"][q]) / gdp[q] * 100, 3) for q in pq],
                  "software": [pct("B985RC", q) for q in pq],
                  "data_centers": [pct("LA001282", q) if q in lv["LA001282"] else None for q in pq]}
                 ).to_csv(out / "invest_tech_parts.csv", index=False)
    gq = [q for q in qs if q >= "2014Q1"]
    pd.DataFrame({"date": [when(q) for q in gq], "value": [round(gdp[q] / 1000, 1) for q in gq]}
                 ).to_csv(out / "invest_gdp.csv", index=False)
    q = qs[-1]
    bn = lambda c: round(lv[c][q] / 1000, 1)             # noqa: E731
    keyed({"gdp_bn": bn("A191RC"), "tech_bn": bn("A679RC"), "tech_pct": pct("A679RC", q),
           "computers_bn": bn("B935RC"), "software_bn": bn("B985RC"),
           "data_centers_bn": bn("LA001282"), "data_centers_pct": pct("LA001282", q)}, out, "invest_latest.csv")
    keyed({"tech_share": when(q), "tech_parts": when(q), "quarter": q}, out, "invest_labels.csv")


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    labels = output_per_hour(out)
    rates, more = fernald(out)
    labels.update(more)
    vals, series, sector = mp_files()
    r2, more = tfp_annual(out, vals)
    rates.update(r2)
    labels.update(more)
    keyed(rates, out, "prod_tfp_rates.csv")
    labels.update(by_industry(out, vals, series, sector))
    keyed(labels, out, "prod_labels.csv")
    investment(out)


if __name__ == "__main__":
    build(Path(__file__).resolve().parent / "output")
