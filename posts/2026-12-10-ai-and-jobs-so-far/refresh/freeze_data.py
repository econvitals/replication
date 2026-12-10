#!/usr/bin/env python3
"""freeze_data.py: rebuild data/ from the BLS flat files (never run by run_all.py).

This is how the frozen inputs in data/ were made, from files downloaded from BLS on December 4, 2026
(the release of the November 2026 Employment Situation). The full flat files are about 100 MB, so the
package ships only what the post uses. To redo it, download the files listed in data/SOURCES.md and run

    python refresh/freeze_data.py --ce DIR_WITH_ce.*  --ee DIR_WITH_ee.*  --exposure exposure.csv  --unrate unrate.csv

Later BLS files will include revisions and newer months, so the numbers will drift from the post's.
Writes data/ces_industries.csv, data/ces_nsa.csv.gz, data/ces_sa.csv.gz, data/sic_industries.csv,
data/sic_nsa.csv.gz, data/exposure.csv and data/unemployment_rate.csv.
"""
import argparse
import glob
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "code"))


def read_tab(f):
    df = pd.read_csv(f, sep="\t", dtype=str)
    df.columns = [c.strip() for c in df.columns]
    return df.apply(lambda c: c.str.strip())


def ces(d):
    """Port of build_panel.py: CES all-employee counts (data type 01), NSA and SA, every industry."""
    ind = read_tab(d / "ce.industry")
    ind["display_level"] = ind["display_level"].astype(int)
    ind["sort_sequence"] = ind["sort_sequence"].astype(int)
    ind = ind.sort_values("sort_sequence").reset_index(drop=True)
    frames = []
    for f in sorted(glob.glob(str(d / "ce.data.*Employment"))):
        df = read_tab(f)
        df = df[(df.series_id.str[11:13] == "01") & df.period.str.match(r"M(0[1-9]|1[0-2])")]
        frames.append(df)
    raw = pd.concat(frames).drop_duplicates(["series_id", "year", "period"])
    raw["date"] = pd.to_datetime(raw.year + "-" + raw.period.str[1:] + "-01")
    raw["value"] = pd.to_numeric(raw.value, errors="coerce")
    raw["seasonal"] = raw.series_id.str[2]
    raw["industry_code"] = raw.series_id.str[3:11]
    ind = ind[ind.industry_code.isin(set(raw.industry_code))].reset_index(drop=True)
    ind["supersector"] = ind.industry_code.str[:2]

    def wide(code):
        return raw[raw.seasonal == code].pivot_table(index="date", columns="industry_code", values="value")
    return ind, wide("U"), wide("S")


def sic(d):
    """Port of dispersion.sic_panel(): the older SIC-based CES, NSA all employees, private leaf industries."""
    ind = pd.read_csv(d / "ee.industry", sep="\t", dtype=str, header=None, skiprows=1,
                      names=["industry_code", "SIC_code", "publishing_status", "industry_name", "level", "sel", "sort"])
    ind = ind.dropna(subset=["industry_code"]).apply(lambda c: c.str.strip())
    frames = [read_tab(f) for f in sorted(d.glob("ee.data.*AE*"))]
    raw = pd.concat(frames).drop_duplicates(["series_id", "year", "period"])
    raw = raw[raw.series_id.str.startswith("EEU") & (raw.series_id.str[-2:] == "01") & raw.period.str.match(r"M(0[1-9]|1[0-2])")]
    raw["date"] = pd.to_datetime(raw.year + "-" + raw.period.str[1:] + "-01")
    raw["value"] = pd.to_numeric(raw.value, errors="coerce")
    raw["code"] = raw.series_id.str[3:9]
    P = raw.pivot_table(index="date", columns="code", values="value")
    first = P.apply(lambda x: x.first_valid_index())
    last = P.apply(lambda x: x.last_valid_index())
    t = ind[ind.industry_code.isin(P.columns)][["industry_code", "SIC_code", "industry_name"]].copy()
    t["first"] = t.industry_code.map(first).dt.strftime("%Y-%m")
    t["last"] = t.industry_code.map(last).dt.strftime("%Y-%m")
    return t, P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ce", required=True, type=Path)
    ap.add_argument("--ee", required=True, type=Path)
    ap.add_argument("--exposure", required=True, type=Path)
    ap.add_argument("--unrate", required=True, type=Path)
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True)

    ind, nsa, sa = ces(a.ce)
    ind[["industry_code", "naics_code", "publishing_status", "industry_name", "display_level", "sort_sequence", "supersector"]] \
        .to_csv(DATA / "ces_industries.csv", index=False)
    import frozen                                       # the leaf rule, applied to the list just written
    leaf = frozen.leaf_codes(pd.read_csv(DATA / "ces_industries.csv", dtype=str))
    assert len(leaf) == frozen.N_LEAF, len(leaf)
    keep = leaf + [frozen.AGG] + frozen.SUPERSECTORS
    nsa[keep].to_csv(DATA / "ces_nsa.csv.gz", index_label="date", date_format="%Y-%m")
    tech = frozen.tech_prefix_codes(pd.read_csv(DATA / "ces_industries.csv", dtype=str), leaf)
    sa[[c for c in tech + [frozen.AGG] if c in sa.columns]].to_csv(DATA / "ces_sa.csv.gz", index_label="date", date_format="%Y-%m")

    t, P = sic(a.ee)
    t.to_csv(DATA / "sic_industries.csv", index=False)
    codes = frozen.sic_leaf_1972(pd.read_csv(DATA / "sic_industries.csv", dtype=str))
    assert len(codes) == 277, len(codes)
    S = P[codes].loc["1972-01-01":]
    S[frozen.SIC_AGG] = P[frozen.SIC_AGG].reindex(S.index)
    S.to_csv(DATA / "sic_nsa.csv.gz", index_label="date", date_format="%Y-%m")

    e = pd.read_csv(a.exposure, dtype={"industry_code": str, "naics_code": str, "n4": str, "oews_naics": str})
    e = e.set_index("industry_code").loc[leaf].reset_index()
    e[["industry_code", "industry_name", "naics_code", "gpt_beta", "lm_aiie", "oews_naics", "n4", "exposure_3digit_fallback"]] \
        .to_csv(DATA / "exposure.csv", index=False)

    u = pd.read_csv(a.unrate, parse_dates=["date"])
    u["date"] = u.date.dt.strftime("%Y-%m")
    u.to_csv(DATA / "unemployment_rate.csv", index=False)
    print("froze", len(leaf), "CES leaves,", len(codes), "SIC leaves")


if __name__ == "__main__":
    main()
