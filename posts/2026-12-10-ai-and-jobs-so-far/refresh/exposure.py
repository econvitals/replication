#!/usr/bin/env python3
"""exposure.py: rebuild data/exposure.csv, the two AI-exposure scores for the industries (never run by run_all.py).

Port of the original exposure.py and exposure_gpt.py. Needs openpyxl and four downloads (about 33 MB) in one folder:
  lm.xlsx         Felten, Raj and Seamans, Language Modeling AIOE and AIIE
                  https://raw.githubusercontent.com/AIOE-Data/AIOE/main/Language%20Modeling%20AIOE%20and%20AIIE.xlsx
  occ_level.csv   Eloundou, Manning, Mishkin and Rock, occupation-level exposure
                  https://raw.githubusercontent.com/openai/GPTs-are-GPTs/main/data/occ_level.csv
  oews/oesm24in4/ BLS OEWS May 2024 national industry-specific estimates, unzipped
                  https://www.bls.gov/oes/special-requests/oesm24in4.zip

    python refresh/exposure.py --ext DIR [--out FILE]      # default: writes output/exposure_rebuilt.csv and compares
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import frozen  # noqa: E402

# NAICS 2022 renumbered retail and information; Felten, Raj and Seamans use the 2012 codes
NAICS22_TO_12 = {"4491": "4421", "4492": "4431", "4551": "4521", "4552": "4529", "4561": "4461", "4571": "4471", "4572": "4543",
                 "4581": "4481", "4582": "4482", "4583": "4483", "4591": "4511", "4592": "4512", "4593": "4531", "4594": "4532",
                 "4595": "4533", "4599": "4539", "5131": "5111", "5132": "5112", "5161": "5151", "5162": "5152", "5180": "5182", "5192": "5191"}


def felten(t, ext):
    """Language-modeling AI industry exposure (LM AIIE) at four-digit NAICS, falling back to the three-digit average."""
    lm = pd.read_excel(ext / "lm.xlsx", sheet_name="LM AIIE")
    lm["n4"] = lm.NAICS.astype(str).str[:4]
    m4 = lm.groupby("n4")["Language Modeling AIIE"].mean()
    m3 = lm.assign(n3=lm.n4.str[:3]).groupby("n3")["Language Modeling AIIE"].mean()

    def n4(code):
        m = re.search(r"\d{3,6}", code) if isinstance(code, str) else None
        return m.group(0)[:4] if m else None
    t["n4"] = t.naics_code.map(n4).map(lambda x: NAICS22_TO_12.get(x, x))
    t["lm_aiie"] = t.n4.map(m4)
    t["exposure_3digit_fallback"] = t.lm_aiie.isna()
    t["lm_aiie"] = t.lm_aiie.fillna(t.n4.str[:3].map(m3))
    return t


def gpt(t, ext):
    """GPT exposure 'beta' (E1 + 0.5 x E2, GPT-4 rated) by occupation, averaged over each industry's occupations with OEWS
    2024 employment; an industry without its own OEWS row takes its nearest published parent."""
    occ = pd.read_csv(ext / "occ_level.csv")
    occ["soc"] = occ["O*NET-SOC Code"].str[:7]
    occ = occ.groupby("soc")[["dv_rating_beta"]].mean()
    frames = []
    for f in ["nat3d_M2024_dl.xlsx", "nat4d_M2024_dl.xlsx", "nat5d_6d_M2024_dl.xlsx"]:
        x = pd.read_excel(ext / "oews" / "oesm24in4" / f, usecols=["NAICS", "OCC_CODE", "O_GROUP", "TOT_EMP"], dtype={"NAICS": str})
        frames.append(x[x.O_GROUP == "detailed"])
    o = pd.concat(frames)
    o["TOT_EMP"] = pd.to_numeric(o.TOT_EMP, errors="coerce")
    o = o.dropna(subset=["TOT_EMP"]).join(occ, on="OCC_CODE").dropna(subset=["dv_rating_beta"])
    o = o.groupby(["NAICS", "OCC_CODE"], as_index=False).agg(TOT_EMP=("TOT_EMP", "sum"), gpt=("dv_rating_beta", "first"))
    o["x"] = o.gpt * o.TOT_EMP
    ind = o.groupby("NAICS")[["x", "TOT_EMP"]].sum()
    ind = ind.x / ind.TOT_EMP

    def lookup(code):
        m = re.search(r"\d{3,6}", code) if isinstance(code, str) else None
        if not m:
            return (None, None)
        tok = m.group(0)
        while len(tok) >= 3:
            k = tok.ljust(6, "0")
            if k in ind.index:
                return (ind[k], k)
            tok = tok[:-1]
        return (None, None)
    r = t.naics_code.map(lookup)
    t["gpt_beta"] = [a for a, _ in r]
    t["oews_naics"] = [b for _, b in r]
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ext", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "output" / "exposure_rebuilt.csv")
    a = ap.parse_args()
    ind = pd.read_csv(frozen.DATA / "ces_industries.csv", dtype=str)
    leaf = frozen.leaf_codes(ind)
    t = ind.set_index("industry_code").loc[leaf, ["industry_name", "naics_code"]].copy()
    t = gpt(felten(t, a.ext), a.ext)
    a.out.parent.mkdir(exist_ok=True)
    t.reset_index()[["industry_code", "industry_name", "naics_code", "gpt_beta", "lm_aiie", "oews_naics", "n4", "exposure_3digit_fallback"]] \
        .to_csv(a.out, index=False)
    old = pd.read_csv(frozen.DATA / "exposure.csv", dtype={"industry_code": str}).set_index("industry_code")
    for c in ("gpt_beta", "lm_aiie"):
        print(f"{c}: largest difference from data/exposure.csv {float((t[c] - old.loc[t.index, c]).abs().max()):.2e}")


if __name__ == "__main__":
    main()
