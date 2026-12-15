"""The AI boom trade deficit post, follow-up (Jason, 2026-12-11): the change in the 2026 trade balance (January-September
average, percent of GDP, without minus actual) from taking out
  (1) the data-center buildout only,
  (2) the buildout and the AI stock-market gain,
  (3) the buildout, the stock gain and the 2025-26 tariffs,
for each Fed assumption (its actual path through 2026Q4, or the inertial, balanced-approach, Taylor (1993) or
first-difference rule responding to the change), with the real dollar free or held on its actual path (fpxr
exogenized), backward-looking (VAR) or forward-looking (mcap+wp, r* learning).

The machinery is the post's own FRB/US runs (~/Code/data-center-boom-replication, main: the split model, 75 percent
imported by type, the stock gain as higher expected earnings fitted to the run's own world, the Board's debt rule on,
tracking residuals from 2023Q1), with the Fed rule generalized. The tariffs are the What If page's tariff case
(econvitals-site engine `tariff.channels`, pinned at 6a08b7a8 via FRBUS_ENGINE; extra duties from
`replay_tariffs.extra_duties`), applied in the same frame; their import channel moves `emoo_aerr` (the split model's
renamed non-oil import equation) instead of `emo_aerr`. Runs with tariffs use the model with the tariff's investment-
price equation (PBFIR_EQUATION); the checks below compare that model with the Board's for case (2).

Usage: FRBUS_ENGINE=<engine> python combo_runs.py OUT.json [--workers 4] [--only var]
"""
import io, json, os, sys, time
from contextlib import redirect_stdout
from pathlib import Path

DC = Path.home() / "Code/data-center-boom-replication"
sys.path.insert(0, str(DC))
sys.path.insert(1, str(Path.home() / "Code/site/scripts/what-if/replays"))

import numpy as np
import pandas as pd
from dcboom import engine as E
from dcboom import paths

PI4 = "(( picxfe + picxfe(-1) + picxfe(-2) + picxfe(-3))/4)"
RULEX = {"inertial": "rffintay", "balanced": "rfftay",
         "taylor93": f"(rstar + {PI4} + 0.5*({PI4} - pitarg) + 0.5*xgap2)",
         "firstdiff": f"(rff(-1) + 0.5*({PI4} - pitarg) + 0.5*(xgap2 - xgap2(-4)))"}
FEDS = ["actual", "inertial", "balanced", "taylor93", "firstdiff"]
PEG_END = pd.Period("2026Q4", freq="Q")
FIT = E.SHOW
JANSEP = [pd.Period(q, freq="Q") for q in ("2026Q1", "2026Q2", "2026Q3")]
_T = None


def tariff_mods():
    global _T
    if _T is None:
        import replays                       # puts the pinned engine (FRBUS_ENGINE) on the path, as build_replays does
        import replay_tariffs as RT
        import tariff as TF
        _T = (RT, TF)
    return _T


_CACHE = {}


def setup(exp, fed, fixfx, capital_price):
    key = (exp, fed, fixfx, capital_price)
    if key in _CACHE:
        return _CACHE[key]
    from pyfrbus.frbus import Frbus
    end = E.MCE_END if exp != "var" else E.VAR_END
    f = Frbus(str(paths.DC_MODEL_XML), mce={"var": None, "mcap": "mcap+wp"}[exp])
    rule = "inertial" if fed == "actual" else fed
    eqs = {"rffrule": f"rffrule - rffrule_aerr = dmpex*rfffix + (1-dmpex)*{RULEX[rule]}"}
    d = E.base_frame(end, rstar=(exp != "var"))
    if capital_price:
        _, TF = tariff_mods()
        eqs["pbfir"] = TF.PBFIR_EQUATION
        d = TF.prepare(d)
    f.append_replace(eqs)
    if fed == "actual":                       # the FOMC's actual path (and the Board's projection) through 2026Q4
        d.loc[E.START:PEG_END, "dmpex"] = 1
    if fixfx:
        f.exogenize(["fpxr"])
    with redirect_stdout(io.StringIO()):
        wa = f.init_trac(E.START, end, d)
    _CACHE[key] = (f, wa, end)
    return _CACHE[key]


def add_tariffs(fr, wa, end, exp):
    RT, TF = tariff_mods()
    e = RT.extra_duties(wa, end)
    before = fr["emo_aerr"].copy()
    TF.channels(fr, wa, e, sign=-1, forward=(exp != "var"))
    moved = fr["emo_aerr"] - before
    fr["emo_aerr"] = before                                  # emo is an identity in the split model:
    fr["emoo_aerr"] = fr["emoo_aerr"] + moved                # the import-price channel goes to the Board's equation


def counterfactual(exp, fed, fixfx, stock, tariffs, capital_price, dc=True, tol=5e-4, maxit=8):
    """E.counterfactual (75 percent imported, earnings stock construction), with the Fed, the dollar and the tariffs."""
    f, wa, end = setup(exp, fed, fixfx, capital_price)
    fr = wa.copy()
    q = pd.period_range(E.START, end, freq="Q")
    if dc:
        s = E.PATHS["build"]("build").loc[q].values / 100.0
        mshare, *_ = E.import_share_series(0.75, "build")
        ngdp = wa.loc[q, "xgdpn"].values
        fr.loc[q, "edc"] = -s * ngdp / (0.01 * wa.loc[q, "pbfir"].values * wa.loc[q, "pxp"].values)
        fr.loc[q, "emdc"] = -(mshare.loc[q].values / 100.0) * ngdp / (0.01 * wa.loc[q, "pmo"].values)
    if tariffs:
        add_tariffs(fr, wa, end, exp)
    endo = [v for v in f.endo_names if v in fr.columns and v != "fpxr"]
    info = {}
    cf = E.solve(f, end, fr, exp)
    if stock:
        fcut = E.stock_cut().loc[q]
        target_w = np.log(E.stock_base(cf, wa, q, "earnings") * (1 - fcut.values))
        x = np.zeros(len(q)); hist = []; nS = len(FIT)
        step = E._earnings_step(f, exp, len(q), nS)
        for _ in range(maxit):
            gap = target_w - np.log(cf.loc[q, "wpsn"].values)
            err = float(np.max(np.abs(gap[:nS]))); hist.append(round(err, 6))
            if err < tol:
                break
            x[:nS] = x[:nS] + step(gap[:nS]); x[nS:] = x[nS - 1]
            fr.loc[q, "zdivgr_aerr"] = wa.loc[q, "zdivgr_aerr"].values + x
            if exp != "var":
                fr.loc[q, endo] = cf.loc[q, endo].values
            cf = E.solve(f, end, fr, exp)
        else:
            gap = target_w - np.log(cf.loc[q, "wpsn"].values)
            err = float(np.max(np.abs(gap[:nS]))); hist.append(round(err, 6))
        info.update(stock_iterations=hist, stock_converged=bool(err < tol))
    return cf, wa, info


def run(job):
    t0 = time.time()
    try:
        cf, wa, info = counterfactual(job["exp"], job["fed"], job["fixfx"], job["stock"], job["tariffs"],
                                      job["capital_price"], dc=job.get("dc", True))
        ok = bool(np.isfinite(cf.loc[JANSEP, "xgdpn"].values).all()) and info.get("stock_converged", True)
        sh = lambda df: 100 * (df["exn"] - df["emn"]) / df["xgdpn"]
        d = (sh(cf) - sh(wa)).loc[JANSEP]                    # without minus actual
        out = dict(job=job, ok=ok, info=info, secs=round(time.time() - t0, 1),
                   tradebal=float(d.mean()),
                   exports=float((100 * cf["exn"] / cf["xgdpn"] - 100 * wa["exn"] / wa["xgdpn"]).loc[JANSEP].mean()),
                   imports=float((100 * cf["emn"] / cf["xgdpn"] - 100 * wa["emn"] / wa["xgdpn"]).loc[JANSEP].mean()),
                   dollar=float((100 * (cf["fpxr"] / wa["fpxr"] - 1)).loc[JANSEP].mean()),
                   gdp=float((100 * (cf["xgdp"] / wa["xgdp"] - 1)).loc[JANSEP].mean()),
                   ffr=float((cf["rff"] - wa["rff"]).loc[JANSEP].mean()))
    except Exception as ex:
        out = dict(job=job, ok=False, error=repr(ex)[:300], secs=round(time.time() - t0, 1))
    print(time.strftime("%H:%M:%S"), job, "ok" if out["ok"] else "FAILED", out.get("tradebal"), out["secs"], flush=True)
    return out


def jobs():
    J = []
    for exp in ("mcap", "var"):                              # the slow forward-looking ones first
        for case in (3, 2, 1):
            for fed in FEDS:
                for fixfx in (False, True):
                    J.append(dict(case=case, exp=exp, fed=fed, fixfx=fixfx, stock=case >= 2, tariffs=case == 3,
                                  capital_price=case == 3))
        # checks: case 2 on the tariff model; the tariffs alone in this machinery
        J.append(dict(case="2 on tariff model", exp=exp, fed="inertial", fixfx=False, stock=True, tariffs=False, capital_price=True))
        J.append(dict(case="tariffs only", exp=exp, fed="inertial", fixfx=False, stock=False, tariffs=True, capital_price=True, dc=False))
        J.append(dict(case="tariffs only", exp=exp, fed="actual", fixfx=False, stock=False, tariffs=True, capital_price=True, dc=False))
    return J


if __name__ == "__main__":
    import argparse, multiprocessing as mp
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only"); a = ap.parse_args()
    J = [j for j in jobs() if not a.only or j["exp"] == a.only]
    with mp.get_context("spawn").Pool(a.workers) as pool:
        res = pool.map(run, J, chunksize=1)
    json.dump(res, open(a.out, "w"), default=str, indent=1)
    print("wrote", a.out)
