"""AI Monitor, Jobs tab: the three industry figures from Jason Furman's Occasional Post on AI and jobs
(December 2026), as the page draws them.

    python industries.py          # or: python replicate.py industries

The page computes these in the reader's browser from one data file, tools/trend-gaps/industries.json in the
public data repository: monthly jobs, NOT seasonally adjusted, in 542 detailed private industries and in
total private (BLS Current Employment Statistics), with the post's lists of AI-exposed industries. That file
is a recorded input here (it is rebuilt from the BLS flat files by Econvitals' own builder after each jobs
report; that rebuild is not this folder's job). The frozen older-classification stretch of Figure 6 is
lab/ai-monitor/booms-sic.json. This script is a fresh implementation of the arithmetic:

1. THE TREND. For each industry and for total private, log(jobs) is regressed by least squares on a constant,
   a linear time trend (months since the window's first month) and eleven calendar-month dummies (January
   is the base) over March 2015-February 2020, and the fitted line, month effects included, is carried to
   every month.
2. THE GAP is log(jobs) minus that trend, averaged over the latest three months, minus the same three-month
   gap for total private jobs (both in logs).
3. A GROUP's gap is the jobs-weighted mean of its industries' log gaps; the weights are each industry's
   average jobs over the 12 months ending at the latest month. A gap x is shown as 100 x (exp(x) - 1).

Figure 1 (ind_groups.csv): six groups, monthly from January 2016 - the 55 heavily AI exposed (top tenth on
   the Eloundou et al. GPT measure), the 5 extremely exposed, the 57 heavily exposed on the Felten et al.
   measure, Goldman Sachs's 14 industries, the 9 computer and software industries among the 55, and the
   other 46.
Figure 2 (ind_sectors.csv): at the latest three months, the 55 by sector (NAICS prefixes: computer and
   software 5132, 5415, 518, 51929, 3341; banking, credit and investment 521, 522, 523; insurance 524;
   accounting, tax and payroll 5412; office support and call centers 561; publishing and media 5131, 5161,
   5162), sorted from the lowest, plus all 55 and the other 46.
Figure 6 (ind_booms.csv): how many of the 542 industries are at least 25 percent above trend (booms) or
   below it (busts), every month from September 2001, each month measured against a ROLLING trend: the same
   regression fit to the 60 months ending 81 months earlier, projected to the month (the three-month
   average of the projection is compared with the three-month average of log jobs), relative to total
   private's gap measured the same way. Beside it, 1983-2003 from the older (SIC) list of 277 industries:
   the frozen shares in booms-sic.json times 542 / 100.

Then site_ind.mjs runs the site's own engine (industries-engine.js, fetched from econvitals.org) on the same
data file and writes output/site_ind_*.csv, the numbers the page shows, which check.json compares with ours.
That step needs Node.js 18 or later; without it, this script still writes its own numbers and says so.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from common import econdata  # noqa: E402

DATA = "tools/trend-gaps/industries.json"
SIC = "lab/ai-monitor/booms-sic.json"
FIT = ("2015-03", "2020-02")
FROM1 = "2016-01"
GROUPS = ["gpt10", "gpt5", "fel10", "goldman", "tech", "rest"]          # Figure 1, in the post's order
SECTORS = [
    (("5132", "5415", "518", "51929", "3341"), "Computer and software"),
    (("521", "522", "523"), "Banking, credit and investment"),
    (("524",), "Insurance"),
    (("5412",), "Accounting, tax and payroll"),
    (("561",), "Office support and call centers"),
    (("5131", "5161", "5162"), "Publishing and media"),
]
ROLL_FIT, ROLL_HORIZON, CUTOFF = 60, 81, 25.0


def pct(x):
    return 100.0 * (np.exp(x) - 1.0)


class Panel:
    """The data file as arrays: log jobs (thousands) by industry and month, and for total private."""

    def __init__(self, D: dict):
        self.first, self.last, self.T = D["first"], D["last"], D["months"]
        y0, m0 = int(self.first[:4]), int(self.first[5:7]) - 1
        self.y0, self.m0 = y0, m0
        self.moy = np.array([(m0 + i) % 12 for i in range(self.T)])          # 0 = January
        conv = lambda v: np.array([np.nan if x is None else x / 10.0 for x in v], dtype=float)
        self.ind = D["ind"]
        self.N = len(self.ind)
        self.e = np.vstack([conv(r["v"]) for r in self.ind])                # jobs, thousands
        with np.errstate(divide="ignore", invalid="ignore"):
            self.y = np.log(self.e)
            self.ytot = np.log(conv(D["total"]["v"]))
        self.col = {r["c"]: j for j, r in enumerate(self.ind)}

    def idx(self, iso: str) -> int:
        return (int(iso[:4]) - self.y0) * 12 + int(iso[5:7]) - 1 - self.m0

    def iso(self, i: int) -> str:
        k = self.m0 + i
        return f"{self.y0 + k // 12}-{k % 12 + 1:02d}"


def design(n: int, m: int, start: int = 0, length: int | None = None) -> np.ndarray:
    """Rows of [1, t, Feb..Dec dummies] for months start..start+length-1 of a window that begins in calendar
    month m (0 = January), t counted from the window's first month."""
    length = n if length is None else length
    X = np.zeros((length, 13))
    for r in range(length):
        i = start + r
        X[r, 0], X[r, 1] = 1.0, i
        mo = (m + i) % 12
        if mo:
            X[r, 1 + mo] = 1.0
    return X


def fit_window(P: Panel, s: int, e: int):
    """Coefficients for every industry (rows) and total private over months s..e; NaN where a month is
    missing in the window. Returns (B, btot)."""
    n = e - s + 1
    X = design(n, P.moy[s])
    proj = np.linalg.solve(X.T @ X, X.T)                                     # (X'X)^-1 X', 13 x n
    Y = P.y[:, s:e + 1]
    B = Y @ proj.T                                                           # NaN propagates
    return B, proj @ P.ytot[s:e + 1]


def gap3(y: np.ndarray, b: np.ndarray, s: int, P: Panel) -> np.ndarray:
    """Three-month average of log(y) minus the fitted trend, at every month (NaN for the first two)."""
    X = design(P.T, P.moy[s], start=-s, length=P.T)                          # t = i - s for i = 0..T-1
    g = y - X @ b
    out = np.full(P.T, np.nan)
    out[2:] = (g[2:] + g[1:-1] + g[:-2]) / 3.0
    return out


def gap_table(P: Panel) -> np.ndarray:
    s, e = P.idx(FIT[0]), P.idx(FIT[1])
    B, btot = fit_window(P, s, e)
    t3 = gap3(P.ytot, btot, s, P)
    return np.vstack([gap3(P.y[j], B[j], s, P) for j in range(P.N)]) - t3


def weights(P: Panel, a: int) -> np.ndarray:
    return P.e[:, a - 11:a + 1].sum(axis=1) / 12.0                           # NaN if a month is missing


def group_mean(vals: np.ndarray, w: np.ndarray) -> float:
    ok = ~np.isnan(vals) & ~np.isnan(w)
    return float((vals[ok] * w[ok]).sum() / w[ok].sum()) if w[ok].sum() > 0 else np.nan


def rolling_table(P: Panel) -> np.ndarray:
    """Month t against the trend fit to the ROLL_FIT months ending ROLL_HORIZON months before it, relative to
    total private measured the same way; NaN before the first month that can be measured."""
    out = np.full((P.N, P.T), np.nan)
    L, H = ROLL_FIT, ROLL_HORIZON
    for t in range(L - 1 + H, P.T):
        s = t - H - L + 1
        X = design(L, P.moy[s])
        proj = np.linalg.solve(X.T @ X, X.T)
        # the projection at months t-2, t-1, t (offsets from the window's start), averaged
        Xf = design(L, P.moy[s], start=t - 2 - s, length=3).mean(axis=0)
        w = Xf @ proj                                                        # predicted 3-month mean = w . window
        pred = P.y[:, s:s + L] @ w
        ptot = P.ytot[s:s + L] @ w
        g = P.y[:, t - 2:t + 1].mean(axis=1) - pred
        gt = P.ytot[t - 2:t + 1].mean() - ptot
        out[:, t] = g - gt
    return out


def compute(D: dict, sic: dict | None):
    P = Panel(D)
    a = P.idx(P.last)
    tab = gap_table(P)
    w = weights(P, a)
    mem = {g["id"]: [P.col[c] for c in g["members"] if c in P.col] for g in D["groups"]}

    # Figure 1
    rows = []
    for i in range(P.idx(FROM1), a + 1):
        r = {"date": P.iso(i) + "-01"}
        for gid in GROUPS:
            if gid in mem:
                r[gid] = pct(group_mean(tab[mem[gid], i], w[mem[gid]]))
        rows.append(r)
    fig1 = pd.DataFrame(rows)

    # Figure 2
    def sector_of(j):
        k = str(P.ind[j]["k"])
        for pre, name in SECTORS:
            if any(k.startswith(p) for p in pre):
                return name
        return None

    g55, rest = mem.get("gpt10", []), mem.get("rest", [])
    avg = lambda js: pct(group_mean(tab[js, a], w[js])) if js else np.nan
    rows = [{"group": "all", "label": f"All {len(g55)} heavily AI exposed", "pct": avg(g55), "n": len(g55),
             "jobs_thousands": float(w[g55].sum())},
            {"group": "other", "label": f"The other {len(rest)} (all but computer and software)", "pct": avg(rest),
             "n": len(rest), "jobs_thousands": float(w[rest].sum())}]
    secs = []
    for _, name in SECTORS:
        js = [j for j in g55 if sector_of(j) == name]
        if js:
            secs.append({"group": name, "label": name, "pct": avg(js), "n": len(js), "jobs_thousands": float(w[js].sum())})
    rows += sorted(secs, key=lambda r: r["pct"])
    none = [j for j in g55 if sector_of(j) is None]
    rows.append({"group": "in no sector", "label": "Not shown: in none of the six sectors", "pct": np.nan,
                 "n": len(none), "jobs_thousands": float(w[none].sum())})
    fig2 = pd.DataFrame(rows)
    fig2.insert(1, "months", f"{P.iso(a - 2)} to {P.last}")

    # Figure 6
    roll = rolling_table(P)
    p = pct(roll)
    n = (~np.isnan(roll)).sum(axis=0)
    with np.errstate(invalid="ignore"):
        above = (p >= CUTOFF).sum(axis=0)
        below = (p <= -CUTOFF).sum(axis=0)
    by = {}
    if sic and isinstance(sic.get("rows"), list):
        for m, up, dn in sic["rows"]:
            by[m] = {"date": m + "-01", "booms_sic": up * P.N / 100.0, "busts_sic": dn * P.N / 100.0}
    for i in range(a + 1):
        if n[i] > 0:
            m = P.iso(i)
            by.setdefault(m, {"date": m + "-01"}).update(booms=int(above[i]), busts=int(below[i]), industries=int(n[i]))
    fig6 = pd.DataFrame(sorted(by.values(), key=lambda r: r["date"]))
    for c in ("booms", "busts", "industries"):
        fig6[c] = fig6[c].astype("Int64")
    return fig1, fig2, fig6[["date", "booms", "busts", "industries", "booms_sic", "busts_sic"]]


def site_numbers(out: Path, D: dict, sic: dict | None) -> bool:
    """Run the site's own engine (site_ind.mjs) on the same data; False if Node.js is not available."""
    node = shutil.which("node")
    if not node:
        print("[industries] Node.js not found: output/site_ind_*.csv not refreshed (install Node 18+ to compare)")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        dp, sp = Path(tmp) / "industries.json", Path(tmp) / "booms-sic.json"
        dp.write_text(json.dumps(D))
        sp.write_text(json.dumps(sic or {}))
        cmd = [node, str(HERE / "site_ind.mjs"), str(dp), str(sp), str(out)]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError("site_ind.mjs failed: " + (p.stderr or p.stdout).strip()[-500:])
    print("[industries] " + p.stdout.strip())
    return True


def build(out: Path) -> None:
    out.mkdir(exist_ok=True)
    D = econdata.published(DATA)
    try:
        sic = econdata.published(SIC)
    except Exception as e:                                                   # the page draws Figure 6 without it too
        print(f"[industries] {SIC} could not be read ({e}); Figure 6 starts in 2001")
        sic = None
    fig1, fig2, fig6 = compute(D, sic)
    fig1.to_csv(out / "ind_groups.csv", index=False, float_format="%.6f")
    fig2.to_csv(out / "ind_sectors.csv", index=False, float_format="%.6f")
    fig6.to_csv(out / "ind_booms.csv", index=False, float_format="%.6f")
    print(f"[industries] data through {D['last']}, {len(D['ind'])} industries; latest booms "
          f"{fig6['booms'].iloc[-1]}, busts {fig6['busts'].iloc[-1]}")
    site_numbers(out, D, sic)


if __name__ == "__main__":
    build(HERE / "output")
