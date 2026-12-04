#!/usr/bin/env python3
"""Optional: rebuild data/adb_mrio_2024_c14_origin_shares.csv from the Asian Development Bank's own
file. Never run by run_all.py. Downloads the ADB Multiregional Input-Output Table for 2024 (62
economies plus the rest of the world, 35 sectors, current prices; about 70 MB) from
kidb.adb.org/globalization/current, then computes, for each exporting economy k, the share of a
dollar of k's output of sector c14 (electrical and optical equipment) that is value added in each
economy j, in any of j's industries:

    share(j <- k) = sum over j's sectors s of  v[j,s] * L[(j,s), (k,c14)]

where v is value added per dollar of output and L = (I - A)^-1 is the Leontief inverse. Shares are
normalized to sum to one (the rest is net taxes on products and international transport margins).

    pip install numpy openpyxl requests
    python refresh/adb_origin_shares.py
"""
from pathlib import Path

import numpy as np
import openpyxl
import requests

ROOT = Path(__file__).resolve().parents[1]
URL = "https://kidb.adb.org/download/mrio-file/469"     # the 62-economy table for 2024
N_SECT, SECTOR = 35, 13                                  # sector c14, zero-based
CACHE = Path.home() / ".cache" / "econvitals-replication" / "adb_mrio62_2024.xlsx"


def main():
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=900)
        r.raise_for_status()
        CACHE.write_bytes(r.content)
    ws = [s for s in openpyxl.load_workbook(CACHE, read_only=True).worksheets
          if s.title.startswith("ADB MRIO")][0]
    cols = list(zip(*ws.iter_rows(min_row=5, max_row=7, values_only=True)))[4:]
    ind = [i for i, c in enumerate(cols) if c[2] and str(c[2]).startswith("c")]
    fdc = [i for i, c in enumerate(cols) if c[2] and str(c[2]).startswith("F")]
    n = len(ind)
    ctry = [cols[i][1] for i in ind[::N_SECT]]
    Z, F, va, r = np.zeros((n, n)), np.zeros((n, len(fdc))), None, 0
    for row in ws.iter_rows(min_row=8, values_only=True):
        code, vals = row[3], row[4:]
        if r < n:
            assert code == f"c{r % N_SECT + 1}", (r, code)
            Z[r] = [float(vals[i] or 0) for i in ind]
            F[r] = [float(vals[i] or 0) for i in fdc]
            r += 1
        elif code == "r64":                               # value added at basic prices
            va = np.array([float(vals[i] or 0) for i in ind]); break
    x = Z.sum(1) + F.sum(1); xs = np.where(x > 0, x, 1.0)
    L = np.linalg.inv(np.eye(n) - Z / xs[None, :])
    v = np.where(x > 0, va / xs, 0.0)
    out = ROOT / "data" / "adb_mrio_2024_c14_origin_shares.csv"
    with open(out, "w") as f:
        f.write("exporter," + ",".join(ctry) + "\n")
        for ki, k in enumerate(ctry):
            by = (v * L[:, ki * N_SECT + SECTOR]).reshape(len(ctry), N_SECT).sum(1)
            sh = by / by.sum() if by.sum() > 0 else np.array([float(c == k) for c in ctry])
            f.write(k + "," + ",".join(f"{s:.10f}" for s in sh) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
