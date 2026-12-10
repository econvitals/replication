"""The frozen inputs, and the rules that pick the industries out of them.

Everything here reads data/ only. The leaf rule and the SIC panel rule are ports of the original analysis
(gaps.py and dispersion.sic_panel); refresh/freeze_data.py uses the same functions to cut data/ from the BLS files.
"""
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
AGG = "05000000"                       # CES total private
SUPERSECTORS = ["50000000", "55000000", "65000000", "65620000"]   # information, financial activities, private education
                                                                  # and health services, health care and social assistance
SIC_AGG = "005000"                     # older (SIC) CES total private, series EEU00500001
TECH_PREFIX = ("5132", "5415", "518", "51929", "3341")            # software publishers, computer systems design, computing
                                                                  # infrastructure and hosting, web search portals, computers
NOT_PRIVATE = ("90", "00", "05", "06", "07", "08")                # government and the aggregate supersectors
LAST = pd.Timestamp("2026-10-01")      # the detailed industries run one month behind the headline (November 2026)


def tok(c):
    """The NAICS code as a digit string, or None for 'part' codes, aggregates and '-'."""
    if not isinstance(c, str) or "part" in c or c.strip() == "-":
        return None
    m = re.match(r"\s*(\d+)", c)
    return m.group(1) if m else None


def leaf_codes(ind):
    """A leaf is the most detailed NAICS-based industry: it has a clean NAICS code and no other published industry
    refines that code. This drops BLS's residential/nonresidential splits ('part 238') and alternative aggregates
    such as 'Health care' (621,2,3). Private industries only."""
    t = ind.naics_code.map(tok)
    toks = [x for x in t.dropna()]
    leaf = t.map(lambda x: x is not None and not any(o != x and o.startswith(x) for o in toks))
    ss = ind.industry_code.str[:2]
    return [c for c in ind.industry_code[leaf & ~ss.isin(NOT_PRIVATE)].tolist() if c not in OVERLAP_DROP]


# Composite BLS series whose pieces are also leaves (a multi-code NAICS label such as "3361,2,3" is read by its
# first code, so the rule above cannot see that its other codes are refined elsewhere). Each is dropped, so the
# industries do not overlap and no job counts twice: motor vehicles and parts (3361,2,3); manufactured home dealers
# and all other miscellaneous retailers (45993,9); repossession, court reporting, stenotype and other business
# support services and credit bureaus (56145,9); private language schools and all other private schools (61163,9).
OVERLAP_DROP = ["31336001", "42459990", "60561490", "65611690"]
N_LEAF = 542


def tech_prefix_codes(ind, leaf):
    t = ind.set_index("industry_code").naics_code.map(tok)
    return [c for c in leaf if str(t[c]).startswith(TECH_PREFIX)]


def sic_leaf_1972(t):
    """Port of dispersion.sic_panel(): private SIC industries (SIC 01-89) with a clean 2- to 4-digit code that no other
    published code refines, kept if their all-employee series starts by January 1972 (277 industries)."""
    def stok(s):
        if not isinstance(s, str):
            return None
        m = re.fullmatch(r"\d{2,4}", s.strip())
        return m.group(0) if m else None
    toks = {c: stok(s) for c, s in zip(t.industry_code, t.SIC_code)}
    toks = {c: x for c, x in toks.items() if x and int(x[:2]) < 90}
    allt = list(toks.values())
    first = dict(zip(t.industry_code, t["first"]))
    leaf = [c for c, x in toks.items() if not any(o != x and o.startswith(x) for o in allt)]
    return [c for c in leaf if first[c] <= "1972-01"]


def _read_panel(name):
    df = pd.read_csv(DATA / name, index_col=0, dtype={"date": str})
    df.index = pd.to_datetime(df.index + "-01")
    df.columns = [str(c) for c in df.columns]
    return df


@lru_cache(None)
def load():
    """Return a dict with every frozen input, checked."""
    ind = pd.read_csv(DATA / "ces_industries.csv", dtype=str)
    leaf = leaf_codes(ind)
    nsa = _read_panel("ces_nsa.csv.gz")
    sa = _read_panel("ces_sa.csv.gz")
    exp = pd.read_csv(DATA / "exposure.csv", dtype={"industry_code": str, "naics_code": str}).set_index("industry_code")
    sic_ind = pd.read_csv(DATA / "sic_industries.csv", dtype=str)
    sic_codes = sic_leaf_1972(sic_ind)
    sic = _read_panel("sic_nsa.csv.gz")
    u = pd.read_csv(DATA / "unemployment_rate.csv", dtype={"date": str})
    u.index = pd.to_datetime(u.date + "-01")
    assert len(leaf) == N_LEAF and set(leaf) <= set(nsa.columns) and set(leaf) <= set(exp.index)
    assert len(sic_codes) == 277 and set(sic_codes) | {SIC_AGG} == set(sic.columns)
    return {"ind": ind.set_index("industry_code"), "leaf": leaf, "nsa": nsa, "sa": sa, "exp": exp.loc[leaf],
            "sic_ind": sic_ind.set_index("industry_code"), "sic_codes": sic_codes, "sic": sic, "unrate": u.rate.astype(float)}
