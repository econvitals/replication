"""AI Monitor, Jobs tab, Unemployment sub-tab: the household-survey measures, from Current Population Survey
microdata (IPUMS CPS). Run by hand: the microdata are requested by each user with their own free IPUMS key.

    python survey.py --pull                      # request the extracts with IPUMS_API_KEY, then build
    python survey.py --microdata <folder>        # build from files already downloaded (parquet or CSV)
    python survey.py --rebuild-crosswalk         # remake inputs/eloundou_occ2010.csv from its two public files

Get a key at https://account.ipums.org/api_keys (free; IPUMS CPS asks you to register and to cite it). --pull
asks IPUMS for one extract a year of the basic monthly samples from 2013 on, waits for them (often an hour or
more for the first run), and keeps them in ~/.cache/econvitals-replication/ipums-cps/ as raw_<year>.parquet
(or .csv.gz without pyarrow); a later --pull fetches only the current and previous year again. Every output
is compared with the page's published file, lab/ai-monitor/jobs.json, and the largest differences printed.

THE MEASURES (people 16 and over; every monthly figure weighted with the final weight WTFINL; every line a
12-month trailing average of the monthly figures):

1. Unemployment rate by AI-exposure fifth (jobs.json: unemp_fifths). Occupations (IPUMS OCC2010, codes 10-9799)
   carry the Eloundou, Manning, Mishkin and Rock (2023) "GPTs are GPTs" exposure score (beta: E1 + 0.5 x E2,
   the mean of the human and GPT-4 ratings), via inputs/eloundou_occ2010.csv. They are ranked by score and cut
   into fifths of calendar-2022 employment (the employed, EMPSTAT 10 or 12, average monthly weighted count):
   an occupation's fifth is ceil(5 x cumulative share), at most 5, and occupations tied on the score at a cut
   go together into the lower fifth. Fixed weights: never re-sorted. A fifth's rate is 100 x unemployed
   (EMPSTAT 20-22) / labor force (LABFORCE 2) among people whose current or LAST occupation is in it; people
   looking for a first job have no occupation and are left out.
2. Recent graduates (recent_grad): the unemployment rate of people 22-27 with a bachelor's degree or more
   (EDUC 110 and up), of people 25-34 with a bachelor's or more, and of everyone in the labor force.
3. The recent-graduate gap (recent_grad_gap): recent graduates' rate minus everyone's.
4. The employment-rate twins (recent_grad_emp, recent_grad_emp_gap): employed / population for recent
   graduates, for 25-34 with a bachelor's or more, and for everyone 25-54; the gap is recent graduates minus
   everyone 25-54.

THE CALENDAR. The survey was not taken in October 2025 (the government shutdown). Months are put on the full
calendar first, so a 12-month average spanning that month averages the 11 months there are (at least 11 are
required), and October 2025 itself has no point.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import io
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from common import econdata  # noqa: E402

CROSSWALK = HERE / "inputs" / "eloundou_occ2010.csv"
PULL_DIR = Path(os.environ.get("ECONVITALS_CPS_DIR", Path.home() / ".cache" / "econvitals-replication" / "ipums-cps"))
PUBLISHED = "lab/ai-monitor/jobs.json"
START_YEAR, BASE_YEAR = 2013, 2022
VARS = ["YEAR", "MONTH", "AGE", "EDUC", "EMPSTAT", "LABFORCE", "OCC2010", "WTFINL"]
EMPLOYED, UNEMPLOYED, BA_PLUS = (10, 12), (20, 21, 22), 110
IPUMS = "https://api.ipums.org"


# ------------------------------------------------------------------------------ the crosswalk
OCC_SOURCE = "https://raw.githubusercontent.com/openai/GPTs-are-GPTs/main/data/occ_level.csv"
XWALK_SOURCE = ("https://www2.census.gov/programs-surveys/demo/guidance/industry-occupation/"
                "2018-occupation-code-list-and-crosswalk.xlsx")


def rebuild_crosswalk() -> pd.DataFrame:
    """The score by OCC2010 from its two public files: Eloundou et al.'s occ_level.csv (O*NET-SOC detail) and the
    Census Bureau's 2010-to-2018 occupation crosswalk workbook. O*NET-SOC scores are averaged to 6-digit 2018 SOC;
    each 2010 Census code takes the mean over the 2018 SOC codes it maps to, a broad SOC code with no score of its
    own (ending in 0) taking the mean of its 5-digit stem; scores rounded to 6 decimals, as the page's file is."""
    occ = pd.read_csv(io.StringIO(econdata.get(OCC_SOURCE)))
    occ["soc2018"] = occ["O*NET-SOC Code"].str[:7]
    occ["beta"] = occ[["dv_rating_beta", "human_rating_beta"]].mean(axis=1)
    soc = occ.groupby("soc2018", as_index=False).agg(exposure=("beta", "mean"))
    xw = pd.read_excel(io.BytesIO(econdata.get(XWALK_SOURCE, binary=True)), sheet_name="2010 to 2018 Crosswalk ",
                       header=3, dtype=str)
    xw.columns = ["soc2010", "occ2010", "title2010", "soc2018", "occ2018", "title2018"]
    xw[["soc2010", "occ2010", "title2010"]] = xw[["soc2010", "occ2010", "title2010"]].ffill()   # a split 2010 code is
    xw = xw.dropna(subset=["occ2010", "soc2018"])                                               # named on its first row
    xw["occ2010"] = pd.to_numeric(xw["occ2010"], errors="coerce")
    xw = xw.dropna(subset=["occ2010"]).astype({"occ2010": int})
    xw["soc6"] = xw["soc2018"].str.strip().str[:7]
    m = xw.merge(soc, left_on="soc6", right_on="soc2018", how="left")
    stem5 = soc.assign(stem=soc.soc2018.str[:6]).groupby("stem").exposure.mean()
    need = m.exposure.isna()
    m.loc[need, "exposure"] = m.loc[need, "soc6"].str[:6].map(stem5)
    out = (m.dropna(subset=["exposure"]).groupby("occ2010", as_index=False)
           .agg(title=("title2010", "first"), eloundou=("exposure", "mean")))
    out["title"] = out["title"].str.strip()
    out["eloundou"] = out["eloundou"].round(6)
    return out


# ------------------------------------------------------------------------------ the microdata
def ipums_key() -> str:
    k = os.environ.get("IPUMS_API_KEY", "").strip()
    if not k:
        raise SystemExit("IPUMS_API_KEY is not set. It is free: https://account.ipums.org/api_keys")
    return k


def ipums_samples(key: str) -> list[str]:
    out, page = [], 1
    while True:
        r = requests.get(f"{IPUMS}/metadata/samples", params={"collection": "cps", "version": 2,
                         "pageNumber": page, "pageSize": 2500}, headers={"Authorization": key}, timeout=60)
        r.raise_for_status()
        d = r.json()
        out += [s["name"] for s in d["data"]]
        if len(out) >= d["totalCount"] or not d["data"]:
            return out
        page += 1


def monthly_samples(names: list[str], year: int) -> list[str]:
    """A year's basic monthly samples (cps2024_01b, cps2025_02s, ...): every cps<year>_ sample but the March
    Annual Social and Economic Supplement (_03s), as Econvitals' pull takes them."""
    return sorted(n for n in names if n.startswith(f"cps{year}_") and not n.endswith("_03s"))


def _read_extract(data: bytes, ddi: str) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data))
    df.columns = [c.upper() for c in df.columns]
    df = df[VARS]
    # IPUMS writes the decimal point in a CSV extract; if a weight came without one, apply the codebook's decimals
    for var, dcml in re.findall(r'<var[^>]*\bname="(\w+)"[^>]*\bdcml="(\d+)"', ddi):
        if var in df and int(dcml) and pd.api.types.is_integer_dtype(df[var]):
            df[var] = df[var] / 10 ** int(dcml)
    return df


def submit(key: str, samples: list[str], description: str) -> int:
    """Ask IPUMS for one extract (CSV, one row per person) of VARS in these samples; returns its number."""
    body = {"description": description, "dataFormat": "csv", "dataStructure": {"rectangular": {"on": "P"}},
            "samples": {s: {} for s in samples}, "variables": {v: {} for v in VARS if v != "YEAR"}}
    r = requests.post(f"{IPUMS}/extracts", params={"collection": "cps", "version": 2}, json=body,
                      headers={"Authorization": key}, timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"IPUMS refused the extract: {r.status_code} {r.text[:300]}")
    return r.json()["number"]


def fetch(key: str, num: int) -> pd.DataFrame | None:
    """The extract as a DataFrame once IPUMS has finished it; None while it is still being made."""
    r = requests.get(f"{IPUMS}/extracts/{num}", params={"collection": "cps", "version": 2},
                     headers={"Authorization": key}, timeout=60)
    r.raise_for_status()
    d = r.json()
    if d.get("status") in ("failed", "canceled"):
        raise RuntimeError(f"IPUMS extract {num} {d['status']}: {d.get('errors')}")
    if d.get("status") != "completed":
        return None
    links = d["downloadLinks"]
    get = lambda u: requests.get(u, headers={"Authorization": key}, timeout=1800).content
    return _read_extract(get(links["data"]["url"]), get(links["ddiCodebook"]["url"]).decode("utf-8", "replace"))


def pull(dest: Path = PULL_DIR, start: int = START_YEAR) -> Path:
    """Request one extract a year from IPUMS (basic monthly samples, VARS), wait, download, keep raw_<year>."""
    key = ipums_key()
    dest.mkdir(parents=True, exist_ok=True)
    names = ipums_samples(key)
    this_year = dt.date.today().year
    pending = {}
    for year in range(start, this_year + 1):
        samples = monthly_samples(names, year)
        if not samples:
            continue
        have = sorted(dest.glob(f"raw_{year}.*"))
        if have and year < this_year - 1:
            print(f"[survey] {year}: have {have[0].name}")
            continue
        pending[year] = submit(key, samples, f"econvitals-replication ai-monitor survey {year}")
        print(f"[survey] {year}: requested extract {pending[year]} ({len(samples)} samples)")
    while pending:
        time.sleep(60)
        for year, num in list(pending.items()):
            df = fetch(key, num)
            if df is None:
                continue
            for old in dest.glob(f"raw_{year}.*"):
                old.unlink()
            try:
                df.to_parquet(dest / f"raw_{year}.parquet", index=False)
            except ImportError:
                df.to_csv(dest / f"raw_{year}.csv.gz", index=False)
            print(f"[survey] {year}: {len(df):,} people-months saved")
            del pending[year]
    return dest


def load(folder: Path) -> pd.DataFrame:
    """Every parquet or CSV file in the folder, with at least VARS (YEAR may instead be the 4-digit year in the
    file's name, as in raw_2024.parquet). Weights are made floating-point before any arithmetic."""
    files = sorted(p for p in folder.iterdir() if p.suffix == ".parquet" or p.name.endswith((".csv", ".csv.gz")))
    if not files:
        raise SystemExit(f"no parquet or CSV files in {folder}: run `python survey.py --pull` or pass --microdata")
    parts = []
    for f in files:
        d = pd.read_parquet(f) if f.suffix == ".parquet" else pd.read_csv(f)
        d.columns = [c.upper() for c in d.columns]
        if "YEAR" not in d:
            m = re.search(r"(19|20)\d\d", f.stem)
            if not m:
                raise SystemExit(f"{f.name}: no YEAR column and no year in the file name")
            d["YEAR"] = int(m.group(0))
        missing = [v for v in VARS if v not in d]
        if missing:
            raise SystemExit(f"{f.name}: missing {missing}")
        parts.append(d[VARS])
    df = pd.concat(parts, ignore_index=True)
    df["WTFINL"] = df["WTFINL"].astype("float64")
    return df[df.AGE >= 16]


# ------------------------------------------------------------------------------ the arithmetic
def mm12(s: pd.Series) -> pd.Series:
    """12-month trailing average on the full monthly calendar (a missing month is a hole, not a step)."""
    s = s.reindex(pd.period_range(s.index.min(), s.index.max(), freq="M"))
    return s.rolling(12, min_periods=11).mean().where(s.notna())


def monthly_rate(num: pd.Series, den: pd.Series) -> pd.Series:
    r = 100 * num / den
    if ((r < 0) | (r > 100)).any():
        raise SystemExit("a monthly rate outside 0-100: the weights wrapped or a denominator is wrong")
    return r


def fifths(score: pd.Series, emp: pd.Series) -> pd.Series:
    t = pd.DataFrame({"s": score, "e": emp}).dropna()
    t = t[t.e > 0].sort_values("s", kind="mergesort")
    t["q"] = np.minimum(np.ceil(t.e.cumsum() / t.e.sum() * 5), 5).astype(int)
    t["q"] = t.groupby("s").q.transform("min")                      # ties at a cut go to the lower fifth
    return t.q


def compute(df: pd.DataFrame, score: pd.Series):
    df = df.assign(ym=pd.PeriodIndex.from_fields(year=df.YEAR, month=df.MONTH, freq="M"))
    in_occ = df.OCC2010.between(10, 9799)
    employed = df.EMPSTAT.isin(EMPLOYED)
    base = df[employed & in_occ & (df.YEAR == BASE_YEAR)].groupby("OCC2010").WTFINL.sum() / 12
    q = fifths(score, base)

    # 1. unemployment by fifth of the current or last job
    lf = df[(df.LABFORCE == 2) & in_occ].copy()
    lf["q"] = lf.OCC2010.map(q)
    lf = lf.dropna(subset=["q"])
    lf["wu"] = lf.WTFINL * lf.EMPSTAT.isin(UNEMPLOYED)
    g = lf.groupby(["ym", "q"])[["wu", "WTFINL"]].sum()
    rate = monthly_rate(g.wu, g.WTFINL).unstack()
    fifth = pd.DataFrame({f"q{int(c)}": mm12(rate[c]) for c in sorted(rate.columns)})

    # 2-3. recent graduates' unemployment
    lfa = df[df.LABFORCE == 2]
    lfa = lfa.assign(wu=lfa.WTFINL * lfa.EMPSTAT.isin(UNEMPLOYED))
    ba = lfa.EDUC >= BA_PLUS

    def urate(sel):
        s = lfa[sel].groupby("ym")[["wu", "WTFINL"]].sum()
        return mm12(monthly_rate(s.wu, s.WTFINL))

    grad = pd.DataFrame({"grads": urate(lfa.AGE.between(22, 27) & ba), "mid": urate(lfa.AGE.between(25, 34) & ba),
                         "all": urate(pd.Series(True, index=lfa.index))})
    grad["gap"] = grad.grads - grad["all"]

    # 4. employment rates
    pop = df.assign(we=df.WTFINL * employed)
    bap = pop.EDUC >= BA_PLUS

    def erate(sel):
        s = pop[sel].groupby("ym")[["we", "WTFINL"]].sum()
        return mm12(monthly_rate(s.we, s.WTFINL))

    emp = pd.DataFrame({"grads": erate(pop.AGE.between(22, 27) & bap), "mid": erate(pop.AGE.between(25, 34) & bap),
                        "prime": erate(pop.AGE.between(25, 54))})
    emp["gap"] = emp.grads - emp.prime

    occ = pd.DataFrame({"eloundou": score, "employment_2022": base, "fifth": q}).dropna(subset=["employment_2022"])
    occ.index.name = "occ2010"
    occ["fifth"] = occ.fifth.astype("Int64")
    return fifth, grad, emp, occ


# ------------------------------------------------------------------------------ against the page
def compare(frames: dict[str, pd.DataFrame]) -> float:
    """Each output, rounded to the page's two decimals, against jobs.json; prints the largest difference."""
    pub = econdata.published(PUBLISHED)["charts"]
    worst = 0.0
    print("\n  against lab/ai-monitor/jobs.json (each value rounded to 2 decimals, as published):")
    for chart, frame in frames.items():
        rows = {r["date"]: r for r in pub[chart]["data"]}
        cols = [c["col"] for c in pub[chart]["series"]]
        n, d, at = 0, 0.0, None
        for date, r in rows.items():
            p = pd.Period(date[:7], freq="M")
            if p not in frame.index:
                continue
            for c in cols:
                ours = frame.at[p, c]
                if r.get(c) is None or pd.isna(ours):
                    if (r.get(c) is None) != pd.isna(ours):
                        print(f"    {chart}.{c} {date}: one side empty (here {ours}, page {r.get(c)})")
                        d = max(d, np.inf)
                    continue
                n += 1
                diff = abs(round(float(ours), 2) - r[c])
                if diff > d:
                    d, at = diff, f"{c} {date[:7]}"
        worst = max(worst, d)
        print(f"    {chart:22} {n:5d} values  max difference {d:.2f}" + (f" (at {at})" if d else ""))
    return worst


def save(frames, occ, out: Path) -> None:
    out.mkdir(exist_ok=True)
    for name, f in frames.items():
        g = f.copy()
        g.index = g.index.strftime("%Y-%m-01")
        g.index.name = "date"
        g.dropna(how="all").to_csv(out / f"survey_{name}.csv", float_format="%.6f")
    occ.to_csv(out / "survey_occupation_fifths.csv", float_format="%.6f")


def build(out: Path, microdata: Path | None = None, check: bool = True) -> None:
    folder = Path(microdata) if microdata else PULL_DIR
    if not folder.exists():
        raise SystemExit(f"{folder} does not exist: run `python survey.py --pull` or pass --microdata <folder>")
    score = pd.read_csv(CROSSWALK).set_index("occ2010").eloundou
    df = load(folder)
    fifth, grad, emp, occ = compute(df, score)
    frames = {"unemp_fifths": fifth, "recent_grad": grad[["grads", "mid", "all"]], "recent_grad_gap": grad[["gap"]],
              "recent_grad_emp": emp[["grads", "mid", "prime"]], "recent_grad_emp_gap": emp[["gap"]]}
    save(frames, occ, out)
    last = df.YEAR.max(), df[df.YEAR == df.YEAR.max()].MONTH.max()
    print(f"[survey] microdata {df.YEAR.min()}-{last[0]}-{last[1]:02d}, {len(df):,} people-months 16+; "
          f"wrote output/survey_*.csv")
    if check:
        worst = compare(frames)
        print(f"  largest difference anywhere: {worst:.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--microdata", help="a folder of parquet or CSV files already downloaded")
    ap.add_argument("--pull", action="store_true", help="request the extracts from IPUMS first (IPUMS_API_KEY)")
    ap.add_argument("--no-compare", action="store_true", help="do not compare with the published file")
    ap.add_argument("--rebuild-crosswalk", action="store_true",
                    help="remake inputs/eloundou_occ2010.csv from Eloundou et al.'s file and the Census crosswalk")
    a = ap.parse_args()
    if a.rebuild_crosswalk:
        new = rebuild_crosswalk()
        if CROSSWALK.exists():
            old = pd.read_csv(CROSSWALK).set_index("occ2010").eloundou
            both = new.set_index("occ2010").eloundou
            same = old.index.equals(both.index) and bool((old - both).abs().max() < 5e-7)
            print(f"rebuilt {len(new)} scores; {'identical to' if same else 'DIFFERENT from'} {CROSSWALK.name}")
        new.to_csv(CROSSWALK, index=False)
        sys.exit(0)
    folder = pull() if a.pull else (Path(a.microdata).expanduser() if a.microdata else None)
    build(HERE / "output", folder, check=not a.no_compare)
