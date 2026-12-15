"""The FRB/US set for the post (Jason, 2026-12-12): one model — the central specification (buildout plus the AI stock gain,
75 percent imported, dollar free) — under five Fed assumptions × backward- or forward-looking expectations, in two
versions: Base (the model's own wealth effect, about 1 cent) and Larger wealth effect (three times the AI stock gain
removed from household wealth, about a 3 cent effect). Both with the dollar free and held fixed (Jason, 2026-12-12). Base reuses the tariff thread's case-2 runs; this script runs the
larger-wealth-effect set with the same machinery (combo_runs.py, with the stock cut multiplied).
Usage: ~/.venvs/frbus/bin/python -I wealth_runs.py OUT.json [--workers 5]
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import combo_runs as CR

WEALTH = 3.0
_orig_cut = CR.E.stock_cut
def _cut():
    return (WEALTH * _orig_cut()).clip(upper=0.95)
CR.E.stock_cut = _cut

def run(job):
    out = CR.run(job); out["wealth"] = WEALTH; return out

if __name__ == "__main__":
    import argparse, multiprocessing as mp
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--fixed-only", action="store_true", help="only the dollar-fixed runs"); a = ap.parse_args()
    ap2 = a.fixfx if hasattr(a, "fixfx") else False
    J = [dict(case="2 wealth x3", exp=exp, fed=fed, fixfx=fx, stock=True, tariffs=False, capital_price=False)
         for fx in ([True] if a.fixed_only else [False, True]) for exp in ("mcap", "var") for fed in CR.FEDS]
    with mp.get_context("fork").Pool(a.workers) as pool:
        res = pool.map(run, J, chunksize=1)
    json.dump(res, open(a.out, "w"), default=str, indent=1)
    print("wrote", a.out)
