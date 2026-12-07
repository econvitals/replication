"""
prototype_engine.py — validation prototype for CBO's economic-conditions tool (pub 61914).

Goal: confirm we can reproduce CBO's rules-of-thumb tool for adding ECONOMIC-forecast
scenarios (productivity / labor force / interest rates / inflation) to the Fiscal Chart
Maker. This is a VALIDATION prototype, not the integrated engine.

What is exact here (validated against CBO's own exports, in validation/):
  1. Net interest from an interest-rate path  =  ratepath ⊗ interestMatrix   (CBO constant)
     — reproduces CBO to ~0.001 on flat + every single-year impulse.
  2. Permanent (flat) shock of any size, per lever, per budget line — the flat 0.5pp export
     scaled. Scalable to ~1-3% (mild CBO nonlinearity between 0.1 and 0.5pp).
  3. The %-of-GDP denominator moves: nominal-FY-GDP deviation is carried per scenario, so
     both numerator and denominator respond (matches CBO's %GDP lines to machine precision).

Not yet exact: arbitrary year-by-year PATHS for the growth/inflation levers. The operator
is time-varying (a 2030 shock != a shifted 2026 shock, because the debt/GDP base grows), so
3 sampled impulse years can't reconstruct it (tested: ~20-40% on reconstruction). Full
any-path exactness needs the 11 single-year impulses per lever (a 44-run browser harvest),
which yields the exact operator columns directly. See README.

Sign convention (matches the exports): "Increase(-)/decrease in deficit" is POSITIVE when the
deficit SHRINKS. Revenue up / outlays down are positive.
"""
import csv, pathlib
HERE = pathlib.Path(__file__).resolve().parent.parent / "data" / "cbo_61914"   # replication package: CBO's files live in data/cbo_61914
LEVERS = ["productivity"]   # replication package: only the productivity lever is used and shipped
FILE_STEM = {"inflation": "inflationAndRates"}   # HANDOFF-D: inflation-only, file kept its old name
YEARS = list(range(2026, 2037)); N = 11

def _num(x):
    try: return float(x)
    except: return 0.0
def _load(p):
    d = {}
    for r in [row for row in csv.reader(open(p)) if row]:
        d[r[0]] = [_num(v) for v in r[1:]]
    return d
def _K(d, sub, n=N):
    for k in d:
        if sub.lower() in k.lower(): return d[k][:n]
    return None

# ---- CBO constants: the exact interest & debt-service matrices ------------------- #
def _matrices():
    ICM = {}; DSM = {}
    for r in [row for row in csv.reader(open(HERE/"61914-constants.csv")) if row][1:]:
        r = (r + [""]*15)[:15]; role = r[13]
        vals = [_num(v) for v in r[1:13]]            # 2025..2036
        if role == "interestMatrix":
            ICM[int("".join(c for c in r[0] if c.isdigit()))] = vals
        elif role == "debtMatrix":
            DSM[int("".join(c for c in r[0] if c.isdigit()))] = vals
    # to [s][t] over 2026..2036 (vals index t+1 since idx0=2025)
    A = lambda M: [[M[s][t+1] for t in range(N)] for s in range(N)]
    return A(ICM), A(DSM)
ICM, DSM = _matrices()

def net_interest_from_rate(ratepath):
    """EXACT: net interest ($bn) from a 10yr-rate deviation path (pp), via CBO's interestMatrix."""
    return [sum(ICM[s][t]*ratepath[s] for s in range(t+1)) for t in range(N)]

def debt_service(primary_change):
    """EXACT: added debt service ($bn) from a primary-deficit change path, via CBO's debtMatrix.
    Same role as ~/Code/fiscal-debt-service — lets economic scenarios compose with policy ones."""
    return [sum(DSM[s][t]*primary_change[s] for s in range(t+1)) for t in range(N)]

# ---- per-lever permanent-shock basis (flat 0.5pp export ÷ 0.5 = per 1pp) --------- #
def _basis(lever):
    stem = FILE_STEM.get(lever, lever)
    b = _load(HERE/f"{stem}_flat_budget.csv")
    e = _load(HERE/f"{stem}_flat_econ.csv")
    def per1pp(row): return [v/0.5 for v in (row or [0]*N)]
    nb = _K(e, "Nominal GDP in February 2026 baseline (billions of dollars, by fiscal")
    ns = _K(e, "Nominal GDP in user-specified scenario (billions of dollars, by fiscal")
    ngdev = [(ns[i]-nb[i])/0.5 for i in range(N)] if nb and ns else [0.0]*N
    # HANDOFF-D: two DIRECT net-interest rows (level effects CBO already computed), added
    # straight into net interest — NOT the "Debt service" row, which the shared debt-service
    # matrix recomputes as the feedback of the combined primary change.
    d_ni_from_rates = per1pp(_K(b, "from changes in interest rates"))
    d_ni_from_inflation = per1pp(_K(b, "from changes in inflation"))
    return dict(
        rev = per1pp(_K(b, "Changes in revenues")),
        mand = per1pp(_K(b, "mandatory outlays")),
        disc = per1pp(_K(b, "discretionary outlays")),
        d_ni_from_rates = d_ni_from_rates,
        d_ni_from_inflation = d_ni_from_inflation,
        ni = [d_ni_from_rates[t] + d_ni_from_inflation[t] for t in range(N)],
        deficit = per1pp(_K(b, "decrease in the deficit")),
        ngdev = ngdev,
    )
BASIS = {L: _basis(L) for L in LEVERS}

# ---- baseline levels (for %GDP) ------------------------------------------------- #
_BL = _load(HERE/"61914-baseline.csv")   # index 0=2025 .. 11=2036 ; slice [1:12] for 2026..2036
def _bl(name):                            # EXACT series-name match, then take 2026..2036
    return (_BL[name][1:12] if name in _BL else [0.0]*N)
GDP_FY = _bl("Nominal GDP (billions of dollars by fiscal year)")
DEF_BASE = _bl("Deficit (-) or surplus")             # negative = deficit
DEBT_BASE = _bl("Debt held by the public")

def scenario(lever, pp):
    """Permanent `pp` shock to `lever`. Returns levels & %GDP with the moving denominator."""
    B = BASIS[lever]; f = pp
    rev = [f*B["rev"][t] for t in range(N)]
    outlays = [f*(B["mand"][t]+B["disc"][t]+B["ni"][t]) for t in range(N)]
    ddeficit = [f*B["deficit"][t] for t in range(N)]        # + = deficit shrinks
    ngdev = [f*B["ngdev"][t] for t in range(N)]
    def_level = [DEF_BASE[t] + ddeficit[t] for t in range(N)]  # neg=deficit; +ddeficit less negative
    # debt: cumulative worsening = -(ddeficit) added
    debt = []; run = 0.0
    for t in range(N):
        run += -ddeficit[t]; debt.append(DEBT_BASE[t] + run)
    gdp = [GDP_FY[t] + ngdev[t] for t in range(N)]
    return dict(years=YEARS, d_revenues=rev, d_deficit=ddeficit, ngdev=ngdev,
                deficit_level=def_level, debt_level=debt, gdp_scen=gdp,
                deficit_pct=[def_level[t]/gdp[t]*100 for t in range(N)],
                debt_pct=[debt[t]/gdp[t]*100 for t in range(N)],
                last_year={"year":YEARS[-1],"deficit_%GDP":def_level[-1]/gdp[-1]*100,
                           "debt_%GDP":debt[-1]/gdp[-1]*100,"Δdeficit_$bn":ddeficit[-1]})

# --------------------------------------------------------------------------------- #
# (the original file's validation printout against CBO's other exports is left out of this package)
