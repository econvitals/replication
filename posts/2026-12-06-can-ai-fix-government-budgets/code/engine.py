"""
engine.py — the fiscal numbers engine, Python twin of engine.js (the Fiscal Explorer's).

Given a spec (the dial settings) it computes the chart's lines from
`fiscal_data_lr.json` (the full 1901–2056 bundle). Every LINE is a **combo** of
a fiscal assumption and an economic assumption, composed linearly:

  • fiscal piece  ∈ { none, Policy (workbook alternatives), Fixed (X% of GDP),
                      Goal (solve for a debt target) } — varies from CBO's POLICY
                      baseline; constant-economy (dollar deltas don't depend on
                      the economic assumption).
  • economic piece = any of 10 levers — CBO's four (productivity / laborforce /
                      rates / inflation), five on CBO's Budgetary Feedback Model
                      (unemployment / laborshare / healthprices / pricewedge /
                      ratespread) and one Furman rule of thumb (capitalgains) —
                      × a shape (one_time / annual_10yr / annual_full, or a custom
                      year-by-year path) × a magnitude — varies from CBO's ECONOMIC
                      baseline; ONLY this moves nominal GDP (the %GDP denominator).

Composition (per year t, + = bigger deficit):
    d_primary = (d_out_fiscal + d_mand_econ + d_disc_econ) − (d_rev_fiscal + d_rev_econ)
    d_ni      = r·d_debt[t-1]                       (feedback on the COMBINED primary)
              + d_ni_from_rates_econ + d_ni_from_inflation_econ   (direct level effects)
    d_deficit = d_primary + d_ni ;  d_debt = running sum
    GDP       = baseline_gdp + d_nominal_gdp_econ   (economics only)
    %GDP series divide the combined level by this moved GDP — the moving-denominator
    interaction is exact; see reference/econ-conditions-61914/COMBO-DESIGN.md.

The one debt-dynamics identity ΔD[t]=ΔD[t-1]·(1+r)+Δprimary runs the whole horizon
(r = CBO's effective rate on debt), so short-run and long-run charts share an engine;
it reproduces the 10-year debt-service matrix to ~0.03% of GDP. line_breakdown() splits a
line's change by revenue source, program and interest ("where the money goes"; readout
`breakdown`) from the policy pieces' categories and the levers' bd_* rows. This module is the
reference; engine.js — the engine the website runs — mirrors it in lockstep, and
crosscheck/crosscheck.py proves the two agree to exactly 0 on the built Explorer page.
"""
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
_B = None

def bundle():
    global _B
    if _B is None:
        _B = json.loads((HERE.parent / "data" / "fiscal_data_lr.json").read_text())   # replication package: bundle in data/
    return _B

_FALLBACK = {"colors": {"ink": "#262626", "muted": "#808080", "gridline": "#D9D9D9"},
             "series_cycle": ["#4472C4", "#ED7D31", "#8C8C8C", "#C99700", "#70AD47"]}

def style():  return bundle().get("style") or _FALLBACK
def cycle():  return style().get("series_cycle") or _FALLBACK["series_cycle"]
def colors(): return {**_FALLBACK["colors"], **(style().get("colors") or {})}

def cat_label(k):
    for c in bundle()["categories"]:
        if c["key"] == k:
            return c["label"]
    return k

def _proj(): return bundle()["meta"]["proj_start"]
def _sim_years():
    R = bundle().get("rates", {})
    return sorted(int(y) for y in R if int(y) >= _proj())

# --------------------------------------------------------------------------- #
# A fiscal descriptor is one of: {"type":"policy","alts":[...]},
#   {"type":"fixed","pb","timing","outlayShare"}, or
#   {"type":"goal","mode":"match"|"ceiling"|"flat", ...}.
# pb / the solved goal dial are in PRIMARY-DEFICIT terms: + = bigger deficit.
GAP_START = 2027   # fiscal gap = permanent primary change from 2027 that stabilizes debt
def _z(): return {y: 0.0 for y in _sim_years()}

def timing_frac(y, timing):
    """Fraction of the full change active in year y: immediate = full from 2027;
    phased = linear 0 in 2026 → full in 2031, flat after."""
    y = int(y); proj = _proj()
    if timing == "phased": return max(0.0, min(1.0, (y - proj) / 5.0))
    return 1.0 if y >= proj + 1 else 0.0

# ---- endogenous interest-rate premium (r rises with debt) ----------------- #
# A scenario/goal can set `endog_rate_bp` (default 2 when the dial is on): the interest
# rate rises `endog_rate_bp` basis points for every 1 percentage point that the line's
# debt/GDP exceeds CBO's (symmetric — a lower debt path earns a rate BONUS). The premium
# reprices the stock only AS DEBT ROLLS OVER: a fraction 1/M of the stock reprices to the
# new premium each year (M = the ~6-yr average maturity of debt held by the public), so
# the average premium rate on the stock builds in gradually. The debt/GDP gap is taken at
# t-1 (lagged) so the whole thing is one clean forward pass — no within-year recursion.
AVG_MATURITY = 6.0   # years; weighted-avg maturity of federal debt held by the public

def _prem_coef(endog_bp): return (endog_bp or 0.0) / 10000.0   # bp per pp-of-GDP → fraction/pp

def _debt_gap_pp(y, comb_ddebt, dGDP):
    """Line minus CBO debt/GDP at year y, in pp (line uses the economics-moved GDP)."""
    DEBT = bundle()["series"]["debt_held_public"]; GDP = bundle()["gdp"]
    dp = DEBT.get(str(y)); g = GDP.get(str(y))
    if dp is None or not g: return 0.0
    gmov = g + (dGDP.get(y, 0.0) if dGDP else 0.0)
    return (dp + comb_ddebt) / gmov * 100.0 - dp / g * 100.0

def _prem_step(rho, prev_gap, comb_ddebt_prev, y, coef):
    """One year of the geometric-maturity premium. Δr = coef·(prior-year debt/GDP gap);
    the average premium rate on the stock reprices 1/M toward Δr; premium net interest =
    that rate × the line's PRIOR debt stock. Returns (premium_ni, new_rho). t-1 only."""
    phi = 1.0 / AVG_MATURITY
    rho = phi * (coef * prev_gap) + (1 - phi) * rho
    dprev = bundle()["series"]["debt_held_public"].get(str(y - 1))
    return rho * ((dprev or 0.0) + comb_ddebt_prev), rho

# ---- exogenous interest-rate scenario ("what if rates were different") ---- #
# A line can carry `rate_scenario`: a shift to Treasury rates, in basis points, that the
# line pays and CBO's baseline does not. Two shapes, and the grammar is shared VERBATIM
# with `~/Code/fiscal-debt-service/rate_scenario.py`, which answers the same question on
# the marginal debt-service matrix:
#     {"bp": 100, "from": 2027}            +100 bp from FY2027 on
#     {"path": {"2027": 100, "2032": 0}}   bp by year, STEP-HELD to the next named year
# The shock hits two stocks, and they reprice differently — this is the whole model:
#   • CBO's EXISTING debt is termed out, so the average rate on it moves only as the debt
#     rolls over: 1/M of the stock reprices each year (M = AVG_MATURITY), the same
#     geometric repricing the endogenous premium uses.
#   • the line's OWN extra debt is fresh borrowing issued at the shocked rates, so it pays
#     the full shift straight away — it simply borrows at r + Δr. That matches the
#     debt-service engine's financing model, where a dollar issued after the shock carries
#     it on both the short portion (reprices) and the long portion (locked at the shifted
#     10-yr), and it is why the two engines tie out on the marginal dollar.
# Symmetric (a negative bp is a rate cut), uncapped, and the economy is held fixed — this
# is a financing-cost dial, NOT the CBO `rates` econ lever, which is the coupled ±0.5pp
# economic-conditions replication and moves GDP, revenues and outlays too.

def _rate_path(rs):
    """A rate_scenario descriptor → {year: Δr as a decimal}, step-held. None = dial off."""
    if not rs: return None
    yrs = _sim_years()
    path = rs.get("path")
    if path:
        pts = sorted((int(y), float(v or 0)) for y, v in path.items())
    else:
        st = rs.get("from")
        pts = [(int(st) if st is not None else yrs[0], float(rs.get("bp", 0) or 0))]
    if not any(v for _y, v in pts): return None
    out, cur, i = {}, 0.0, 0
    for y in yrs:
        while i < len(pts) and pts[i][0] <= y:
            cur = pts[i][1]; i += 1
        out[y] = cur / 10000.0
    return out

def _rate_step(rho_x, y, dr_y):
    """One year of the shock on CBO's EXISTING debt stock: the average rate paid reprices
    1/M toward the shock, and is charged on CBO's prior-year debt. Returns (ni, new_rho)."""
    phi = 1.0 / AVG_MATURITY
    rho_x = phi * dr_y + (1 - phi) * rho_x
    dprev = bundle()["series"]["debt_held_public"].get(str(y - 1))
    return rho_x * (dprev or 0.0), rho_x

def _close_combined(dRev, dOut, dRevTot, dOutTot, dNIdirect, dGDP=None, endog_bp=0.0, dr=None):
    """primary → net interest → deficit → debt via ΔD[t]=ΔD[t-1]·(1+r)+Δprimary, with any
    DIRECT (economic) net-interest level effects added on top each year — NOT routed through
    the recursion, so the debt-service feedback isn't double-counted — plus the optional
    endogenous rate premium (above), which likewise adds directly and uses only t-1 state,
    and the optional exogenous rate scenario `dr` (which raises the recursion's own rate on
    the line's borrowing and charges the rolled-over shock on CBO's existing stock)."""
    R = bundle().get("rates", {}); yrs = _sim_years()
    dPrim = {y: dOutTot[y] - dRevTot[y] for y in yrs}
    dNI, dDef, dDebt = _z(), _z(), _z(); prev = 0.0
    coef = _prem_coef(endog_bp); rho = 0.0; prev_gap = 0.0; rho_x = 0.0
    for y in yrs:
        prem, rho = _prem_step(rho, prev_gap, prev, y, coef) if endog_bp else (0.0, rho)
        dr_y = dr.get(y, 0.0) if dr else 0.0
        rate_ni, rho_x = _rate_step(rho_x, y, dr_y) if dr else (0.0, rho_x)
        ni = (R.get(str(y), {}).get("r", 0.0) + dr_y) * prev + dNIdirect.get(y, 0.0) + prem + rate_ni
        dNI[y] = ni; dDef[y] = dPrim[y] + ni; prev += dDef[y]; dDebt[y] = prev
        if endog_bp: prev_gap = _debt_gap_pp(y, prev, dGDP)
    return dict(dRev=dRev, dOut=dOut, dRevTot=dRevTot, dOutTot=dOutTot,
                dPrim=dPrim, dNI=dNI, dDef=dDef, dDebt=dDebt,
                dMandEcon=_z(), dDiscEcon=_z(), dGDP=dGDP or _z())

def _close_effect(dRev, dOut, dRevTot, dOutTot):
    """Constant-economy close (no direct net-interest rows, no premium)."""
    return _close_combined(dRev, dOut, dRevTot, dOutTot, _z())

# ---- discretionary spending: CBO's rule, and the policy dials ------------- #
# CBO grows discretionary outlays with inflation through a switch year (2040 in the
# February 2026 Long-Term Budget Outlook — read from the bundle, meta.lr.disc_gdp_from) and
# holds them at a constant share of GDP after it. Two things follow from that, both here:
#   • economics that move GDP carry discretionary spending along after the switch, from
#     the LINE's own switch-year level (_disc_after_switch). A faster-growth line therefore
#     still has a lower share than CBO's: its jump-off was set by inflation, not by its
#     bigger GDP. (Jason, 2026-10-08.)
#   • a Policy piece can carry `disc` dials — per category, a growth rule for each window:
#       {"defense": {"pre": "gdp", "post": "gdp"},
#        "nondefense": {"pre": "inflation", "post": "inflation_population"}}
#     pre (through the switch): inflation (CBO) | inflation_population | gdp
#     post (after it):          gdp (CBO) | inflation | inflation_population
#     "inflation" before the switch IS CBO's own path; inflation + population multiplies it
#     by population growth since the base year; GDP holds the line's base-year share of its
#     own GDP. After the switch each rule grows the line's switch-year level by its own
#     index (the line's GDP; the GDP price index, moved by any inflation lever; population).
DISC_CATS = ("defense", "nondefense")
DISC_PRE = ("inflation", "inflation_population", "gdp")
DISC_POST = ("gdp", "inflation", "inflation_population")
DISC_RULE_LABEL = {"inflation": "inflation", "inflation_population": "inflation + population",
                   "gdp": "GDP"}

def _disc_switch():
    return int(bundle()["meta"].get("lr", {}).get("disc_gdp_from", 2040))

def disc_rules(d):
    """One category's dial → (pre, post). Two combinations are never offered, because no one
    would want them, and are coerced rather than rejected: a path that grows with inflation +
    population, or with GDP, before the switch keeps that rule after it — no stepping down
    to inflation, or up to GDP, at the switch year (Jason, 2026-10-08)."""
    d = d or {}
    pre = d.get("pre") if d.get("pre") in DISC_PRE else "inflation"
    post = d.get("post") if d.get("post") in DISC_POST else "gdp"
    if pre != "inflation": post = pre
    return pre, post

def _disc_after_switch(dDisc, dGDP):
    """CBO's after-the-switch rule on an economy the levers moved: discretionary grows with
    THIS line's GDP from THIS line's switch-year level, replacing the levers' own rows past
    the switch. Exactly zero when nothing moved."""
    Y = _disc_switch(); D = bundle()["series"]["discretionary"]; G = bundle()["gdp"]
    d0 = D.get(str(Y)); g0 = G.get(str(Y))
    if not d0 or not g0 or Y not in dDisc: return
    k = (d0 + dDisc[Y]) / d0; m = (g0 + dGDP[Y]) / g0
    for y in _sim_years():
        if y <= Y: continue
        dv = D.get(str(y)); g = G.get(str(y))
        if dv is None or not g: continue
        dDisc[y] = dv * (k * ((g + dGDP[y]) / g) / m - 1.0)

def _disc_cat_base(c, y):
    """CBO's path for one category, as its share of TOTAL discretionary. The shares, not CBO's
    category dollars: the total is free of CBO's payment-timing shifts and the category detail
    is not (they differ by up to $7bn in 2028-29 and 2033-35), and the dials must add up to
    the total. CBO splits the categories only through 2036; past that each keeps its 2036 share."""
    S = bundle()["series"]; df, nd = S["defense"], S["nondefense"]
    last = min(max(int(k) for k in df), max(int(k) for k in nd))
    a = str(min(y, last))
    return S["discretionary"][str(y)] * S[c][a] / (df[a] + nd[a])

def _disc_effect(disc, ec, dOut, dOutTot):
    """Add the discretionary dials' change (target path − the line's CBO-rule path) into
    dOut[category] / dOutTot, from the first policy year (proj+1). `ec` = the line's
    economics (None = CBO's economy)."""
    B = bundle(); G = B["gdp"]; Dt = B["series"]["discretionary"]
    IX = B.get("indexes", {}); P = IX.get("gdp_price", {}); N = IX.get("population", {})
    yrs = _sim_years(); proj = _proj(); Y = _disc_switch()
    dDisc = ec["dDisc"] if ec else {}; dGDP = ec["dGDP"] if ec else {}
    dGi = (ec.get("dGDPinf") or {}) if ec else {}
    def gm(y): return G[str(y)] + dGDP.get(y, 0.0)
    def pm(y): return P[str(y)] * (1.0 + dGi.get(y, 0.0) / G[str(y)])
    def n(y): return N[str(y)]
    for c in DISC_CATS:
        pre, post = disc_rules(disc.get(c))
        if (pre, post) == ("inflation", "gdp"): continue
        def cbo(y, c=c):
            b = _disc_cat_base(c, y)
            return b + dDisc.get(y, 0.0) * b / Dt[str(y)]
        tgt = {}
        for y in yrs:
            if y <= proj: continue
            if y <= Y:
                if pre == "inflation": v = cbo(y)
                elif pre == "inflation_population": v = cbo(y) * n(y) / n(proj)
                else: v = cbo(proj) / gm(proj) * gm(y)
            else:
                x = tgt[Y]
                if post == "gdp": v = x * gm(y) / gm(Y)
                elif post == "inflation": v = x * pm(y) / pm(Y)
                else: v = x * pm(y) / pm(Y) * n(y) / n(Y)
            tgt[y] = v
        dOut.setdefault(c, _z())
        for y in yrs:
            if y not in tgt: continue
            dv = tgt[y] - cbo(y)
            dOut[c][y] += dv; dOutTot[y] += dv

def alt_weight(wts, k):
    """An alternative's strength (1 = full; 0.5 = half), from a policy's `weights`."""
    w = (wts or {}).get(k)
    return 1.0 if w is None else float(w)

def policy_effect(desc, ec=None):
    """Additive workbook alternatives, plus any discretionary dials → change-from-baseline
    series ($bn). `desc` is a policy descriptor ({"alts": [...], "weights": {...},
    "disc": {...}}) or, as before, a bare list of alternative keys. `weights` scales an
    alternative ({"tariffs_expire": 0.5} = half the tariffs end); a key absent from it, or
    an alternative not in `alts`, is ignored / taken at full strength (Jason, 2026-10-09). `ec` = the line's economic effect, which the
    discretionary dials are measured on (None = CBO's economy); the workbook alternatives
    are fixed dollar amounts and ignore it."""
    if isinstance(desc, dict):
        alt_keys, disc, wts = desc.get("alts") or [], desc.get("disc"), desc.get("weights") or {}
    else: alt_keys, disc, wts = desc or [], None, {}
    SC = bundle()["scenarios"]
    dRev, dOut, dRevTot, dOutTot = {}, {}, _z(), _z()
    for k in alt_keys:
        A = SC.get(k)
        if not A: continue
        w = alt_weight(wts, k)
        for cat, m in A.get("revenue", {}).items():
            dRev.setdefault(cat, _z())
            for y, v in m.items():
                iy = int(y)
                if iy in dRevTot: v = w * v; dRev[cat][iy] += v; dRevTot[iy] += v
        for cat, m in A.get("outlay", {}).items():
            dOut.setdefault(cat, _z())
            for y, v in m.items():
                iy = int(y)
                if iy in dOutTot: v = w * v; dOut[cat][iy] += v; dOutTot[iy] += v
    if disc: _disc_effect(disc, ec, dOut, dOutTot)
    return _close_effect(dRev, dOut, dRevTot, dOutTot)

def fixed_effect(desc):
    """A set primary-DEFICIT change of pb% of GDP (+ = bigger deficit), split
    between outlays (share f) and revenue, timed immediate or phased. Constant
    economy → measured against BASELINE GDP."""
    GDP = bundle()["gdp"]
    pb = float(desc.get("pb", 0) or 0)
    f = 1.0 if desc.get("outlayShare") is None else float(desc["outlayShare"])
    tim = desc.get("timing", "immediate")
    dRevTot, dOutTot = _z(), _z()
    for y in _sim_years():
        g = GDP.get(str(y))
        if g is None: continue
        amt = timing_frac(y, tim) * pb / 100.0 * g
        dOutTot[y] = f * amt; dRevTot[y] = -(1 - f) * amt
    return _close_effect({}, {}, dRevTot, dOutTot)

# ---- economic levers (the `econ` block) ----------------------------------- #
def _nsum(xs):
    """Plain left-to-right addition, as engine.js adds. Python's sum() has used compensated
    summation since 3.12, which differs from JavaScript's in the last bits — enough to land a
    three-decimal readout figure on the other side of a rounding tie (crosscheck, 2026-11-15)."""
    s = 0
    for x in xs: s += x
    return s

def _econ(): return bundle().get("econ", {})
def econ_levers(): return _econ().get("levers", {})
def _bd_cats():
    """(revenue, mandatory) category lists behind the levers' bd_<category> rows."""
    m = _econ().get("meta", {}).get("breakdown") or {}
    return list(m.get("revenue") or []), list(m.get("mandatory") or [])
def _econ_years(): return _econ().get("meta", {}).get("years") or list(range(2026, 2057))

def econ_basis(lever, shape):
    """Per-1-unit basis for a lever/shape as {row: {year: value}}, or None.
    Rows: d_revenues, d_mandatory, d_discretionary, d_ni_from_rates,
    d_ni_from_inflation, d_nominal_gdp_fy (+ convenience d_primary_deficit)."""
    L = econ_levers().get(lever)
    if not L: return None
    sh = L.get("shapes", {}).get(shape)
    if not sh: return None
    yrs = _econ_years()
    rows = {row: {yrs[i]: vals[i] for i in range(min(len(yrs), len(vals)))}
            for row, vals in sh.items()}
    return _comp_apply(lever, rows, shape)

# ---- wage-linked programs follow COMPENSATION (the `comp` block; Jason 2026-12-06) ------ #
# A program indexed to wages follows the wage LEVEL with a lag: a new retiree's benefit is set by
# the average wage when they turn 60 and then rises only with prices. The bundle's `comp` block
# (reference/compensation-kernels/comp_kernels.py) holds lag weights W[group][year][lag]:
#     change in a program, share of its baseline dollars, year t = sum_a W[t][a] * c[t - a]
# with c = compensation above baseline (a fraction). Productivity: c = the lever's nominal-GDP
# change / baseline GDP (labor share unchanged); its Social Security, Medicare, Medicaid and other
# mandatory rows keep CBO's 10-year rule through 2036 and follow the weights from 2037, the 2036
# gap fading out in a straight line over `fade` years. Labor share: c = the lever's wages change
# (points of GDP) / baseline wages and salaries (% of GDP); its Social Security follows the
# weights in every year, replacing the BFM's one-year response. Both on one line: econ_effect adds
# Social Security's response to the product of the two. Twin: compApply etc. in engine.js.
def _comp(): return _econ().get("comp") or {}

def _comp_ws():
    """Baseline wages and salaries, percent of GDP — the Productivity scenarios' own inputs
    (labor share 60.8 x national income / GDP 0.837 x wages / compensation 0.82)."""
    A = bundle().get("ai") or {}
    return float(A.get("labor_share_now", 60.8)) * float(A.get("ni_gdp", 0.837)) * float(A.get("ws_comp", 0.82))

def _comp_kern(key, c, y):
    """Group `key`'s response in year y to a compensation path c ({year: fraction})."""
    W = ((_comp().get("weights") or {}).get(key) or {}).get(str(y))
    if not W: return 0.0
    return _nsum(W[a] * c.get(y - a, 0.0) for a in range(len(W)))

def _comp_level(shape, y, path=None):
    """A LEVEL lever's level in year y per unit, by shape (bfm_levers._x_full); a custom path
    is the level in each year it names, none in the others."""
    cfg = _comp(); first = cfg["years"][0]; seam = cfg["seam"]
    if shape == "custom": return float((path or {}).get(y, 0.0))
    if shape == "one_time": return 1.0
    if shape == "annual_10yr": return float(min(y, seam) - (first - 1))
    return float(y - (first - 1))

def _comp_apply(lever, rows, shape, path=None):
    """Make a lever's wage-linked program rows follow compensation (see above). `rows` is a
    per-unit basis or a custom path's scaled rows ({row: {year: $bn}}); returns a new dict with
    the group rows, d_mandatory and d_primary_deficit adjusted and the compensation path the
    weights used as `c_comp`. A lever the block does not name comes back unchanged."""
    cfg = _comp(); L = (cfg.get("levers") or {}).get(lever)
    if not L or not rows: return rows
    S = bundle()["series"]; G = bundle()["gdp"]
    yrs = cfg["years"]; seam = cfg["seam"]; fade = cfg["fade"]; frm = L["from"]
    if L["source"] == "gdp":
        gd = rows.get("d_nominal_gdp_fy") or {}
        c = {y: gd.get(y, 0.0) / G[str(y)] for y in yrs}
    else:
        ws = _comp_ws()
        c = {y: _comp_level(shape, y, path) / ws for y in yrs}
    out = dict(rows)
    for k in ("d_mandatory", "d_primary_deficit"):
        if k in out: out[k] = dict(out[k])
    groups = {g["key"]: g for g in cfg["groups"]}
    for key in L["groups"]:
        g = groups[key]; base = S[g["base"]]
        names = ["bd_" + r for r in g["rows"]]
        src = {b: (rows.get(b) or {}) for b in names}
        for b in names: out[b] = dict(src[b])
        old = {y: _nsum(src[b].get(y, 0.0) for b in names) for y in yrs}
        t36 = old[seam]; n = len(names)
        shares = [(src[b].get(seam, 0.0) / t36 if t36 else (1.0 if i == n - 1 else 0.0))
                  for i, b in enumerate(names)]
        k36 = _comp_kern(key, c, seam); e36 = t36 / base[str(seam)]
        for y in yrs:
            if y < frm: continue
            k = _comp_kern(key, c, y)
            if frm > seam:
                k += (e36 - k36) * max(0.0, 1.0 - (y - seam) / fade)
            new = k * base[str(y)]
            if n == 1:
                out[names[0]][y] = new; tot = new
            else:
                for b, s in zip(names, shares): out[b][y] = new * s
                tot = _nsum(out[b][y] for b in names)
            d = tot - old[y]
            if "d_mandatory" in out: out["d_mandatory"][y] = out["d_mandatory"].get(y, 0.0) + d
            if "d_primary_deficit" in out: out["d_primary_deficit"][y] = out["d_primary_deficit"].get(y, 0.0) + d
    out["c_comp"] = c
    return out

def _comp_cross_ss(cP, cW, y):
    """Social Security's response in year y, $bn, to the product of a line's productivity and
    labor-share compensation paths (the term neither lever carries alone)."""
    cfg = _comp()
    if not cfg: return 0.0
    g = next(x for x in cfg["groups"] if x["key"] == "social_security")
    cx = {s: cP.get(s, 0.0) * cW.get(s, 0.0) for s in cfg["years"]}
    return _comp_kern("social_security", cx, y) * bundle()["series"][g["base"]][str(y)]

def econ_operator_effect(lever, path):
    """The 'custom' shape: path = {year: pp} for any of 2026-2036 (sparse — omitted years
    are 0; not a per-unit basis, already fully scaled). Built from the per-shock-year
    impulse-response operator harvested in impulse-harvest/ (see BUILD-NOTES there):
        response[t] = sum_s path[s] * operator[s][row][t]              (exact, 2026-2036)
    For 2037-2056, each shocked year's own contribution continues via this lever's matured
    impulse_pct template (the SAME shift-invariant superposition annual_10yr/annual_full
    already use — extend_2056.py), anchored so the value is continuous at 2036. Net interest
    rides the debt path, not superposition (mirrors extend_ni_row() exactly): rates' rate-NI
    reverts over ~7yr once the shock stops being specified; every other row persists, scaled
    by debt/GDP. Returns None if this lever has no harvested operator or `path` is empty."""
    ops = _econ().get("operators", {}).get(lever)
    path = {int(y): float(pp) for y, pp in (path or {}).items() if pp}
    if not ops or not path:
        return None
    meta = econ_levers().get(lever) or {}
    impulse = meta.get("impulse_pct") or {}
    GDP = bundle()["gdp"]; DEBT = bundle()["series"]["debt_held_public"]
    gdp_rows = ["d_revenues", "d_mandatory", "d_discretionary", "d_nominal_gdp_fy"]
    ni_rows = ["d_ni_from_rates", "d_ni_from_inflation"]
    rc, mc = _bd_cats(); first = next(iter(ops.values()))
    bd_rows = [("bd_" + c, "d_revenues") for c in rc if "bd_" + c in first] + \
              [("bd_" + c, "d_mandatory") for c in mc if "bd_" + c in first]
    out = {r: {} for r in gdp_rows + ni_rows + [b for b, _ in bd_rows]}

    for y in range(2026, 2037):  # exact in-window, straight from the harvested operator
        for r in out:
            out[r][y] = _nsum(pp * ops[str(sy)][r][y - 2026]
                             for sy, pp in path.items() if str(sy) in ops)

    gdp36 = GDP["2036"]; debt36 = DEBT["2036"]
    for r in gdp_rows:  # 2037-2056: superpose each shock-year's matured %GDP tail
        imp = impulse.get(r)
        if not imp:
            continue
        exact36_pct = out[r][2036] / gdp36 * 100.0

        def sup(y, imp=imp):
            return _nsum(pp * imp[y - sy] for sy, pp in path.items() if 0 <= y - sy < len(imp))

        sup36 = sup(2036)
        for y in range(2037, 2057):
            out[r][y] = (exact36_pct + (sup(y) - sup36)) / 100.0 * GDP.get(str(y), gdp36)

    for r in ni_rows:  # 2037-2056: net interest rides the debt path, not superposition
        v36_pct = out[r][2036] / gdp36 * 100.0
        reverts = ((lever == "rates" or meta.get("ni_reverts")) and r == "d_ni_from_rates")
        for y in range(2037, 2057):
            g = GDP.get(str(y), gdp36)
            if reverts:
                out[r][y] = v36_pct * max(0.0, 1.0 - (y - 2036) / 7.0) / 100.0 * g
            else:
                dg_y = DEBT.get(str(y), debt36) / g if g else 0.0
                dg_36 = debt36 / gdp36
                out[r][y] = v36_pct * (dg_y / dg_36) / 100.0 * g

    sh36 = meta.get("bd_share36") or {}
    for b, grp in bd_rows:  # 2037-2056: each category keeps the lever's 2036 share of its group
        k = sh36.get(b[3:], 0.0)
        for y in range(2037, 2057):
            out[b][y] = out[grp][y] * k
    return _comp_apply(lever, out, "custom", path)


def econ_effect(levspecs):
    """Sum a list of economic levers → aggregate dollar deltas + the GDP move.
    A levspec = {'lever','shape','pp'}; pp scales linearly (per +1pp / +1%). shape='custom'
    instead carries {'lever','shape':'custom','path':{year:pp}} — an explicit year-by-year
    path (see econ_operator_effect), already fully scaled — no separate `pp`."""
    yrs = _sim_years()
    dRev, dMand, dDisc, dNIdirect, dGDP, dGDPinf = _z(), _z(), _z(), _z(), _z(), _z()
    rc, mc = _bd_cats(); cats = rc + mc
    dBd = {c: _z() for c in cats}
    cP, cW, hasP, hasW = _z(), _z(), False, False
    for ls in (levspecs or []):
        shape = ls.get("shape", "annual_full")
        if shape == "custom":
            basis = econ_operator_effect(ls.get("lever"), ls.get("path"))
            scale = 1.0
        else:
            basis = econ_basis(ls.get("lever"), shape)
            scale = float(ls.get("pp", 0) or 0)
        if not basis or not scale:
            continue
        rev = basis.get("d_revenues", {}); man = basis.get("d_mandatory", {})
        dis = basis.get("d_discretionary", {})
        nir = basis.get("d_ni_from_rates", {}); nii = basis.get("d_ni_from_inflation", {})
        gdp = basis.get("d_nominal_gdp_fy", {})
        for y in yrs:
            dRev[y]      += scale * rev.get(y, 0.0)
            dMand[y]     += scale * man.get(y, 0.0)
            dDisc[y]     += scale * dis.get(y, 0.0)
            dNIdirect[y] += scale * (nir.get(y, 0.0) + nii.get(y, 0.0))
            dGDP[y]      += scale * gdp.get(y, 0.0)
            if ls.get("lever") == "inflation":   # the price-level move, for the disc dials
                dGDPinf[y] += scale * gdp.get(y, 0.0)
        for c in cats:   # revenue by source, mandatory by program (bd_* rows)
            row = basis.get("bd_" + c)
            if not row: continue
            acc = dBd[c]
            for y in yrs: acc[y] += scale * row.get(y, 0.0)
        cc = basis.get("c_comp")   # the compensation path behind the lever's wage-linked rows
        if cc:
            src = ((_comp().get("levers") or {}).get(ls.get("lever")) or {}).get("source")
            acc = cP if src == "gdp" else cW
            for y in yrs: acc[y] += scale * cc.get(y, 0.0)
            if src == "gdp": hasP = True
            else: hasW = True
    if hasP and hasW and "social_security" in dBd:   # productivity x labor share, Social Security
        for y in yrs:
            v = _comp_cross_ss(cP, cW, y)
            dBd["social_security"][y] += v; dMand[y] += v
    _disc_after_switch(dDisc, dGDP)
    return dict(dRev=dRev, dMand=dMand, dDisc=dDisc, dNIdirect=dNIdirect, dGDP=dGDP,
                dGDPinf=dGDPinf, dBd=dBd)

def econ_closed(levspecs, dr=None):
    """The economic piece as a standalone closed effect (its own debt path + GDP move).
    Used for the baseline line and inside the goal solve. `dr` carries the line's rate
    scenario, which is part of the no-fiscal-dial path just as economics is."""
    ec = econ_effect(levspecs)
    yrs = _sim_years()
    dOut = {y: ec["dMand"][y] + ec["dDisc"][y] for y in yrs}
    eff = _close_combined({}, {}, ec["dRev"], dOut, ec["dNIdirect"], None, 0.0, dr)
    eff["dMandEcon"] = ec["dMand"]; eff["dDiscEcon"] = ec["dDisc"]; eff["dGDP"] = ec["dGDP"]
    return eff

# --------------------------------------------------------------------------- #
# scaling & goal solving (constant-economy fiscal core; goals become
# economy-aware through _goal_solve, below)
def _scale_effect(e, s):
    yrs = _sim_years()
    o = {"dRev": {}, "dOut": {}}
    for k in ("dRevTot", "dOutTot", "dPrim", "dNI", "dDef", "dDebt"):
        o[k] = {y: e[k][y] * s for y in yrs}
    o["dMandEcon"] = _z(); o["dDiscEcon"] = _z(); o["dGDP"] = _z()
    return o

def goal_target(desc, ctx=None):
    """A goal target %-of-GDP. Two kinds, and only one of them may see the baseline:

    • ABSOLUTE (`targetKind` 'amount' — "debt = 100%"): the number itself. The selected
      baseline has no business entering an absolute target; the solver then measures it
      against the GOAL LINE's own economy-adjusted path (`cur_pct` / `_line_debt_pct_at`),
      which is what "get debt to 100%" means.
    • RELATIVE (`targetKind` 'refYear' — "the 2025 level"): a reference year's debt on the
      SELECTED baseline (CBO when ctx is None). Referencing the baseline IS the point here.

    A MISSING `targetKind` reads as ABSOLUTE, matching the UI, which has always drawn a
    blank key as the "a set %" pill over an editable amount box (the retired Chart Maker's builder.template.html's
    `desc.targetKind == null ? 'amount'`) while both engines silently resolved it as
    `bpct(refYear)` — an absolute target answered off the baseline's path (audit
    2026-07-11, HANDOFF-F second opinion; fixed 2026-08-29)."""
    if desc.get("targetKind") != "refYear": return float(desc.get("amount", 0) or 0)
    bpct = ctx["debt_pct"] if ctx else base_debt_pct
    return bpct(int(desc["refYear"]))

def _unit_goal(tim):
    """Unit fiscal run: +1%/yr of BASELINE GDP bigger deficit (all on outlays)."""
    GDP = bundle()["gdp"]; dOutTot = _z()
    for y in _sim_years():
        g = GDP.get(str(y))
        if g is not None: dOutTot[y] = timing_frac(y, tim) * 1 / 100.0 * g
    return _close_effect({}, {}, _z(), dOutTot)

def _avg_primary_pct(dOutTot):
    """Average fiscal primary change (%GDP) over 2027–2036 — the goal readout dial."""
    GDP = bundle()["gdp"]; s = n = 0.0
    for y in range(2027, 2037):
        g = GDP.get(str(y))
        if g: s += dOutTot[y] / g * 100.0; n += 1
    return s / n if n else 0.0

def _forward_target_solve(kind, target_fn, econ, endog, dr=None):
    """Forward-solve the fiscal primary so the LINE hits a per-year %GDP target on the
    economy-adjusted, premium-aware path. kind ∈ {'debt','primary','deficit'};
    target_fn(y) → target %GDP (used for y≥2027). Runs the SAME recursion as _close_combined
    (shared _prem_step / _debt_gap_pp), so re-closing the returned fiscal primary reproduces
    the path exactly. Returns dOutTot (the fiscal primary)."""
    ec = econ_effect(econ); yrs = _sim_years(); proj = _proj()
    econ_prim = {y: ec["dMand"][y] + ec["dDisc"][y] - ec["dRev"][y] for y in yrs}
    dGDP = ec["dGDP"]; directNI = ec["dNIdirect"]
    R = bundle().get("rates", {}); GDP = bundle()["gdp"]
    CBOd = bundle()["series"]["debt_held_public"]
    CBOp = bundle()["series"].get("primary_deficit", {})
    CBOf = bundle()["series"].get("deficit", {})
    coef = _prem_coef(endog)
    dOutTot = _z(); comb = 0.0; rho = 0.0; prev_gap = 0.0; rho_x = 0.0
    for y in yrs:
        g = GDP.get(str(y)); gmov = (g + dGDP.get(y, 0.0)) if g else None
        prem, rho = _prem_step(rho, prev_gap, comb, y, coef) if endog else (0.0, rho)
        dr_y = dr.get(y, 0.0) if dr else 0.0
        rate_ni, rho_x = _rate_step(rho_x, y, dr_y) if dr else (0.0, rho_x)
        ni_prior = ((R.get(str(y), {}).get("r", 0.0) + dr_y) * comb
                    + directNI.get(y, 0.0) + prem + rate_ni)
        if y < proj + 1:                              # 2026: economics act, no fiscal dial
            comb += econ_prim.get(y, 0.0) + ni_prior
        else:
            tp = target_fn(y)
            if tp is None or gmov is None:
                comb_prim = econ_prim.get(y, 0.0); comb_def = comb_prim + ni_prior
            elif kind == "primary":
                comb_prim = tp / 100.0 * gmov - CBOp.get(str(y), 0.0); comb_def = comb_prim + ni_prior
            elif kind == "deficit":
                comb_def = tp / 100.0 * gmov - CBOf.get(str(y), 0.0); comb_prim = comb_def - ni_prior
            else:                                     # debt
                comb_def = (tp / 100.0 * gmov - CBOd.get(str(y), 0.0)) - comb
                comb_prim = comb_def - ni_prior
            dOutTot[y] = comb_prim - econ_prim.get(y, 0.0)   # back out the fiscal primary
            comb += comb_def
        if endog: prev_gap = _debt_gap_pp(y, comb, dGDP)
    return dOutTot

def _line_debt_pct_at(tau, tim, econ, endog, y, dr=None):
    """Debt/GDP (%) at year y for a line = τ·(unit fiscal) + economics, closed WITH the
    premium. Monotone increasing in τ → used for bisection when the premium is on."""
    unit = _unit_goal(tim); ec = econ_effect(econ); yrs = _sim_years()
    dOutTot = {yy: tau * unit["dOutTot"][yy] + ec["dMand"][yy] + ec["dDisc"][yy] for yy in yrs}
    eff = _close_combined({}, {}, dict(ec["dRev"]), dOutTot, ec["dNIdirect"], ec["dGDP"], endog, dr)
    d = bundle()["series"]["debt_held_public"].get(str(y)); g = bundle()["gdp"].get(str(y))
    if d is None or not g: return None
    return (d + eff["dDebt"].get(y, 0.0)) / (g + ec["dGDP"].get(y, 0.0)) * 100.0

def _bisect_tau(f, target, lo=-40.0, hi=40.0, it=80):
    """τ in [lo,hi] with f(τ)=target; f monotone increasing (returns None → give up)."""
    if f(lo) is None or f(hi) is None: return 0.0
    for _ in range(it):
        mid = (lo + hi) / 2.0; fm = f(mid)
        if fm is None: return mid
        if fm < target: lo = mid
        else: hi = mid
    return (lo + hi) / 2.0

def _goal_solve(desc, econ, ctx, endog=0.0, dr=None):
    """Solve a Goal on the economy-adjusted, premium-aware path (HANDOFF-F + the endogenous
    rate dial). Returns (fiscal_effect_pieces, solved); line_effect() combines the fiscal
    primary with economics and closes once (reproducing this solve). Reduces EXACTLY to the
    constant-economy CBO solve when econ=[], endog=0, ctx=CBO.

    • flat / primary_deficit / deficit  → forward per-year solve (premium included naturally,
      since it only uses t-1 debt).
    • match / ceiling (one scalar τ)    → analytic when endog=0; when the premium is on it
      makes debt mildly nonlinear in τ, but debt/GDP stays monotone, so a bounded bisection
      is exact."""
    tim = desc.get("timing", "immediate"); mode = desc.get("mode", "match"); proj = _proj()

    if mode == "flat":                                   # hold debt/GDP at the LINE's OWN 2026 level
        # "Hold debt flat" means hold THIS line's debt/GDP at ITS starting value. Anchoring to
        # the selected baseline's 2026 share instead forced a one-year kink on any goal line
        # carrying its own economics (measured: 100.13% in 2026 jumping to CBO's 100.61% in
        # 2027, a +0.48pp step absorbed by a distorted 2027 dial). tau does not act until
        # proj+1, so tau=0 gives the line's own share at proj exactly.
        Dstar = _line_debt_pct_at(0.0, tim, econ, endog, proj, dr)
        if Dstar is None: Dstar = (ctx["debt_pct"] if ctx else base_debt_pct)(proj)
        dOutTot = _forward_target_solve("debt", (lambda y: Dstar), econ, endog, dr)
        return ({}, {}, _z(), dOutTot), dict(mode="flat", avg=_avg_primary_pct(dOutTot), Dstar=Dstar)

    if mode in ("primary_deficit", "deficit"):
        return _goal_level_target(desc, mode, tim, econ, endog, dr)

    if mode == "hold_at":                                # glide debt/GDP to a level by a year, then hold it there
        L = float(desc.get("amount", 0) or 0)
        by_year = int(desc.get("byYear", 2036) or 2036)
        # Same anchor rule as `flat`: the glide starts from the LINE's own share, not the
        # selected baseline's. The anchor YEAR stays proj-1 (history, so the two agree today)
        # — moving it would re-slope every existing hold_at chart, which this fix is not.
        start_pct = _line_debt_pct_at(0.0, tim, econ, endog, proj - 1, dr)
        if start_pct is None: start_pct = (ctx["debt_pct"] if ctx else base_debt_pct)(proj - 1)
        def _gp(y):
            if start_pct is None or y >= by_year: return L
            return start_pct + (L - start_pct) * (y - (proj - 1)) / (by_year - (proj - 1))
        dOutTot = _forward_target_solve("debt", _gp, econ, endog, dr)
        return ({}, {}, _z(), dOutTot), dict(mode="hold_at", L=L, byYear=by_year, avg=_avg_primary_pct(dOutTot))

    # ---- scalar-τ goals: match a level / stay below a ceiling ----
    ecl = econ_closed(econ, dr); GDP = bundle()["gdp"]; DEBT = bundle()["series"]["debt_held_public"]
    dGDP = ecl["dGDP"]
    def gmoved(y): g = GDP.get(str(y)); return (g + dGDP.get(y, 0.0)) if g is not None else None
    def cur_pct(y):
        d = DEBT.get(str(y)); g = gmoved(y)
        return (d + ecl["dDebt"].get(y, 0.0)) / g * 100.0 if (d is not None and g) else None
    def unit_k(y):
        g = gmoved(y); return _unit_goal(tim)["dDebt"][y] / g * 100.0 if g else 0.0

    solved = dict(mode=mode)
    if mode == "ceiling":
        T = int(desc["throughYear"]); ceil = goal_target(desc, ctx)
        if (endog or dr) and ceil is not None:            # smallest tightening: PEAK debt/GDP == ceiling
            win = [y for y in range(proj + 1, T + 1) if gmoved(y)]
            peak = lambda tau: max(_line_debt_pct_at(tau, tim, econ, endog, y, dr) for y in win)
            tau = _bisect_tau(peak, ceil)
            if tau > 0.0:                                # a ceiling is a limit, not a target: never loosen to reach a non-binding ceiling
                tau, bind = 0.0, None
            else:
                bind = max(win, key=lambda y: _line_debt_pct_at(tau, tim, econ, endog, y, dr)) if win else None
        else:
            tau, bind = 0.0, None
            if ceil is not None:
                for y in range(proj + 1, T + 1):
                    c = cur_pct(y); k = unit_k(y)
                    if c is None or k == 0: continue
                    ty = (ceil - c) / k
                    if ty < tau: tau = ty; bind = y      # deepest tightening (most negative)
        solved.update(tau=tau, ceil=ceil, T=T, bind=bind)
    else:  # match
        XX = int(desc["matchYear"]); tgt = goal_target(desc, ctx)
        if (endog or dr) and tgt is not None:
            tau = _bisect_tau((lambda t: _line_debt_pct_at(t, tim, econ, endog, XX, dr)), tgt)
            solved.update(tau=tau, XX=XX, tgt=tgt, cur=cur_pct(XX))
        else:
            c = cur_pct(XX); k = unit_k(XX)
            tau = (tgt - c) / k if (k and c is not None and tgt is not None) else 0.0
            solved.update(tau=tau, XX=XX, tgt=tgt, cur=c)

    unit = _unit_goal(tim)
    dOutTot = {y: tau * unit["dOutTot"][y] for y in _sim_years()}
    return ({}, {}, _z(), dOutTot), solved

def _goal_level_target(desc, mode, tim, econ, endog, dr=None):
    """Goals that target a FLOW as a %-of-GDP LEVEL: the primary deficit (mode
    'primary_deficit', default 0 = primary balance) or the total deficit (mode 'deficit',
    default 3). timing 'immediate' = target from 2027; 'phased' = a straight-line %GDP glide
    from the line's 2026 value to the target by 2031, then held. Forward-solved on the
    economy-adjusted, premium-aware path (the total-deficit case carries the net-interest
    feedback so it lands exactly). Reduces to constant-economy when econ=[] and endog=0."""
    proj = _proj(); kind = "primary" if mode == "primary_deficit" else "deficit"
    T = float(desc.get("target", 0 if kind == "primary" else 3) or 0)
    GDP = bundle()["gdp"]; ecl = econ_closed(econ, dr)
    CBO = bundle()["series"].get("primary_deficit" if kind == "primary" else "deficit", {})
    lvl = ecl["dPrim"] if kind == "primary" else ecl["dDef"]
    g0 = GDP.get(str(proj)); gmov0 = (g0 + ecl["dGDP"].get(proj, 0.0)) if g0 else None
    anchor = ((CBO.get(str(proj), 0.0) + lvl.get(proj, 0.0)) / gmov0 * 100.0) if gmov0 else T
    def gpath(y):
        if tim != "phased": return T
        if y >= proj + 5: return T
        return anchor + ((y - proj) / 5.0) * (T - anchor)
    dOutTot = _forward_target_solve(kind, gpath, econ, endog, dr)
    return ({}, {}, _z(), dOutTot), dict(mode=mode, target=T, timing=tim, avg=_avg_primary_pct(dOutTot))

GOAL_OUTLAY_SHARE = 0.5  # a Goal splits its solved primary change 50/50 revenue /
                         # non-interest outlays (aggregates only — no program/tax-
                         # category detail; matches Fixed's own 50/50 default).

def _split_goal_primary(dOutTot):
    """_goal_solve returns the solved primary change entirely as `dOutTot` (its
    internal convention); split it 50/50 into (dRevTot, dOutTot) so the goal's
    debt/deficit path is unchanged (dPrim = dOutTot − dRevTot is preserved) but it
    shows as half revenue / half non-interest outlays rather than all outlays."""
    f = GOAL_OUTLAY_SHARE
    dRevTot = {y: -(1 - f) * v for y, v in dOutTot.items()}
    dOutTot = {y: f * v for y, v in dOutTot.items()}
    return dRevTot, dOutTot

def effect_of(desc):
    """Pure-fiscal dispatch (constant economy, CBO baseline). Used for the fiscal
    gap and anywhere economics/baseline don't apply. Goals here use the CBO baseline."""
    if not desc: return None, None
    t = desc.get("type", "policy")
    if t == "fixed": return fixed_effect(desc), None
    if t == "goal":
        (dRev, dOut, dRevTot, dOutTot), solved = _goal_solve(desc, [], None)
        dRevTot, dOutTot = _split_goal_primary(dOutTot)
        return _close_effect(dRev, dOut, dRevTot, dOutTot), solved
    return policy_effect(desc), None

# --------------------------------------------------------------------------- #
# a LINE = a fiscal piece + an economic piece, combined
def _norm_line(item):
    """Normalize a scenario/baseline entry to {'fiscal','econ','endog','rate','label'}.
    `endog` = the endogenous-rate premium coefficient in bp per pp of debt/GDP gap (0 = dial
    off); `rate` = the exogenous rate scenario (see _rate_path), None = dial off.
    Back-compat: a bare fiscal descriptor (has 'type') → fiscal-only, no economics."""
    if not item: return {"fiscal": None, "econ": [], "endog": 0.0, "rate": None, "label": None}
    if "fiscal" in item or "econ" in item or "endog_rate_bp" in item or "rate_scenario" in item:
        return {"fiscal": item.get("fiscal"), "econ": item.get("econ") or [],
                "endog": float(item.get("endog_rate_bp", 0) or 0),
                "rate": item.get("rate_scenario") or None, "label": item.get("label")}
    return {"fiscal": item, "econ": [], "endog": 0.0, "rate": None, "label": item.get("label")}

def line_effect(line, ctx=None):
    """Compute a line's combined effect. Returns (effect, solved, dGDP).
    `ctx` supplies the SELECTED baseline's debt/GDP for a Goal target."""
    L = _norm_line(line)
    fisc, econ, endog = L["fiscal"], L["econ"], L["endog"]
    dr = _rate_path(L["rate"])
    ec = econ_effect(econ)
    solved = None
    if fisc and fisc.get("type") == "goal":
        (fdRev, fdOut, fRevTot, fOutTot), solved = _goal_solve(fisc, econ, ctx, endog, dr)
        fRevTot, fOutTot = _split_goal_primary(fOutTot)
    elif fisc:
        fe = policy_effect(fisc, ec) if fisc.get("type", "policy") == "policy" else effect_of(fisc)[0]
        fdRev, fdOut, fRevTot, fOutTot = fe["dRev"], fe["dOut"], fe["dRevTot"], fe["dOutTot"]
    else:
        fdRev, fdOut, fRevTot, fOutTot = {}, {}, _z(), _z()
    yrs = _sim_years()
    dRevTot = {y: fRevTot[y] + ec["dRev"][y] for y in yrs}
    dOutTot = {y: fOutTot[y] + ec["dMand"][y] + ec["dDisc"][y] for y in yrs}
    eff = _close_combined(fdRev, fdOut, dRevTot, dOutTot, ec["dNIdirect"], ec["dGDP"], endog, dr)
    eff["dMandEcon"] = ec["dMand"]; eff["dDiscEcon"] = ec["dDisc"]; eff["dGDP"] = ec["dGDP"]
    eff["fRevTot"] = fRevTot; eff["fOutTot"] = fOutTot      # for line_breakdown
    eff["dBdEcon"] = ec["dBd"]; eff["dNIdirect"] = ec["dNIdirect"]
    if solved is not None:
        _attach_goal_deficit(eff, ec["dGDP"], solved)
    return eff, solved, ec["dGDP"]

def _attach_goal_deficit(eff, dGDP, solved):
    """Report the goal's RESULTING deficit (%GDP) on the economy-adjusted path, per
    df18656 (show both the solved dial and the resulting deficit)."""
    GDP = bundle()["gdp"]; DEF = bundle()["series"].get("deficit", {})
    def dpct(y):
        g = GDP.get(str(y)); b = DEF.get(str(y))
        if g is None or b is None: return None
        return (b + eff["dDef"].get(y, 0.0)) / (g + dGDP.get(y, 0.0)) * 100.0
    if solved.get("mode") in ("flat", "hold_at", "primary_deficit", "deficit"):
        s = n = 0.0
        for y in range(2027, 2037):
            v = dpct(y)
            if v is not None: s += v; n += 1
        solved["deficit_avg"] = (s / n if n else None)
    else:
        yr = solved.get("XX") or solved.get("bind") or solved.get("T")
        solved["deficit_year"] = yr
        solved["deficit_terminal"] = dpct(yr) if yr else None

# --------------------------------------------------------------------------- #
def _g(o, y): return o.get(y, 0.0) if o else 0.0

# The economic levers' revenue-source and program rows (bd_*) behind each plotted variable
# (2026-12-05), so a chart of Social Security or payroll taxes moves with the economics exactly as
# the readout's rows do (line_breakdown). The aggregates already carry the economics (dRevTot,
# dMandEcon, dDiscEcon) and are left alone. other_revenue includes Federal Reserve remittances;
# other_mandatory includes the refundable tax credits. CHIP, the Social Security trust funds and
# Medicaid/CHIP/subsidies have no row of their own and stay unavailable on a line with economics.
# The twin is ECON_BD_VAR in engine.js.
ECON_BD_VAR = {
    "individual_income_tax": ("individual_income_tax",), "payroll_tax": ("payroll_tax",),
    "corporate_income_tax": ("corporate_income_tax",), "customs_duties": ("customs_duties",),
    "other_revenue": ("other_revenue", "fed_remittances"),
    "social_security": ("social_security",), "medicare_net": ("medicare",),
    "medicare_gross": ("medicare",), "medicaid": ("medicaid",),
    "unemployment_comp": ("unemployment_comp",), "snap": ("snap",),
    "other_mandatory": ("other_mandatory", "tax_credits"), "major_health": ("medicare", "medicaid"),
}

def econ_for_var(v, e, y):
    """The economic levers' part of a plotted variable's change (0 for one with none)."""
    if v in ECON_BD_VAR:
        bd = e.get("dBdEcon") or {}
        return _nsum(_g(bd.get(c), y) for c in ECON_BD_VAR[v])
    if v in ("defense", "nondefense"):
        return _g(e.get("dDiscEcon"), y) * _disc_share(v, y)
    return 0.0

def delta_for_var(v, e, y):
    D = bundle(); PIE = D.get("expected_inflation", {}); ROLL = D.get("rollup", {})
    if v == "revenues_total": return _g(e["dRevTot"], y)
    if v in ("individual_income_tax", "payroll_tax", "corporate_income_tax",
             "customs_duties", "other_revenue"): return _g(e["dRev"].get(v, {}), y) + econ_for_var(v, e, y)
    if v == "outlays_total": return _g(e["dOutTot"], y) + _g(e["dNI"], y)
    if v == "primary_outlays": return _g(e["dOutTot"], y)
    if v == "net_interest": return _g(e["dNI"], y)
    if v == "real_net_interest":
        # THIS year's expected inflation against LAST year's debt — the same
        # construction build_data.py uses for the baseline series it is added to
        # (`rni[y] = ni[y] - pie[y] * debt[y-1]`). Reaching for PIE[y-1] here made
        # the drawn line half one definition and half another.
        return _g(e["dNI"], y) - PIE.get(str(y), 0.0) * _g(e["dDebt"], y - 1)
    if v == "deficit": return _g(e["dDef"], y)
    if v == "primary_deficit": return _g(e["dPrim"], y)
    if v == "debt_held_public": return _g(e["dDebt"], y)
    if v == "mandatory":
        return _nsum(_g(e["dOut"].get(l, {}), y) for l in ROLL.get("mandatory", [])) + _g(e.get("dMandEcon"), y)
    if v == "discretionary":
        return _nsum(_g(e["dOut"].get(l, {}), y) for l in ROLL.get("discretionary", [])) + _g(e.get("dDiscEcon"), y)
    if v in ROLL: return _nsum(_g(e["dOut"].get(leaf, {}), y) for leaf in ROLL[v]) + econ_for_var(v, e, y)
    return _g(e["dOut"].get(v, {}), y) + econ_for_var(v, e, y)

# CBO's mandatory-outlay timing-shift deltas apply to these series when the
# "include CBO timing shifts" toggle is on (Table 3-2 rows 71-76; forecast-only).
TIMING_SHIFT_MAP = {
    "medicare_gross": "timing_shift_medicare", "medicare_net": "timing_shift_medicare",
    "mandatory": "timing_shift_total", "outlays_total": "timing_shift_total",
    "primary_outlays": "timing_shift_total", "deficit": "timing_shift_total",
    "primary_deficit": "timing_shift_total",
}

def series_for_eff(v, eff, dGDP, start, end, tf, proj, timing_shift=False):
    """A plotted series from a precomputed line effect + its GDP move (moved denominator)."""
    D = bundle(); base = D["series"].get(v, {}); GDP = D["gdp"]
    shift = D["series"].get(TIMING_SHIFT_MAP.get(v, ""), {}) if timing_shift else {}
    out = []
    for y in range(start, end + 1):
        k = str(y)
        if k not in base: continue
        val = base[k]
        if shift and k in shift: val += shift[k]
        if eff and y >= proj: val += delta_for_var(v, eff, y)
        if tf == "pct_gdp":
            g = GDP.get(k)
            if g is None: continue
            g += (dGDP.get(y, 0.0) if (dGDP and y >= proj) else 0.0)   # economics move the denominator
            val = val / g * 100.0
        out.append((y, val, y >= proj))
    return out

def series_for(v, desc, start, end, tf, proj):
    """Back-compat: a single fiscal descriptor, constant economy, CBO baseline."""
    eff = effect_of(desc)[0] if desc else None
    return series_for_eff(v, eff, None, start, end, tf, proj)

def _rh(x, nd=1, shift=0):
    """The house rounding, the twin of the site's EVNUM.roundNum that engine.js labels use (and of
    chartbook render/numfmt.round_half): half away from zero on the DECIMAL value, never a
    negative zero. `shift` moves the decimal point first, on the decimal value (EVNUM.shiftDec:
    a share to percent without 0.145 * 100 = 14.499999999999998)."""
    d = Decimal(repr(float(x))).scaleb(shift).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)
    return float(d) + 0.0

def _r1(x):
    r = _rh(x, 1)
    return int(r) if r == int(r) else r

def scen_name(desc):
    """Fallback label (the spec normally carries the label the builder showed)."""
    L = _norm_line(desc); fisc = L["fiscal"]
    parts = [p for p in (_fiscal_name(fisc), _econ_name(L["econ"]), _rate_name(L["rate"])) if p]
    return " + ".join(parts) if parts else "Baseline"

def _rate_name(rs):
    """Legend text for an exogenous rate scenario — matches describe() in
    fiscal-debt-service/rate_scenario.py, which speaks the same grammar."""
    if not _rate_path(rs): return ""
    def bpw(v): return f"{'+' if v >= 0 else '−'}{_r1(abs(v))}bp"
    path = rs.get("path")
    if path:
        pts = sorted((int(y), float(v or 0)) for y, v in path.items())
        return "Rates " + ", ".join(f"{bpw(v)} {y}" for y, v in pts)
    st = rs.get("from")
    return f"Rates {bpw(float(rs.get('bp', 0) or 0))}" + (f" from {int(st)}" if st is not None else "")

def _fiscal_name(desc):
    if not desc: return ""
    t = desc.get("type", "policy")
    if t == "fixed":
        pb = float(desc.get("pb", 0) or 0)
        f = 1.0 if desc.get("outlayShare") is None else float(desc["outlayShare"])
        sgn = "+" if pb >= 0 else "−"
        tim = "phased" if desc.get("timing") == "phased" else "immediate"
        return f"{sgn}{_r1(abs(pb))}% of GDP ({int(_rh(f, 0, shift=2))}% outlays, {tim})"
    if t == "goal":
        m = desc.get("mode"); ph = " (to 2031)" if desc.get("timing") == "phased" else ""
        if m == "primary_deficit":
            return f"Primary deficit {_r1(float(desc.get('target', 0) or 0))}% of GDP{ph}"
        if m == "deficit":
            return f"Deficit {_r1(float(desc.get('target', 3) or 0))}% of GDP{ph}"
        if m == "hold_at":
            return f"Debt to {_r1(float(desc.get('amount', 0) or 0))}% by {desc.get('byYear', 2036)}, held"
        if m == "flat": return f"Debt flat after {_proj()}"
        tgt = f"{desc.get('refYear')} level" if desc.get("targetKind") == "refYear" \
              else f"{_r1(float(desc.get('amount', 0) or 0))}%"
        if m == "ceiling": return f"Debt ≤ {tgt} thru {desc.get('throughYear')}"
        return f"Debt {desc.get('matchYear')} = {tgt}"
    alts = desc.get("alts") or []
    SC = bundle()["scenarios"]
    wts = desc.get("weights") or {}
    parts = [SC[a]["label"] + ("" if alt_weight(wts, a) == 1.0 else f" ({_r1(alt_weight(wts, a) * 100)}%)")
             for a in alts if a in SC]
    dn = _disc_name(desc.get("disc"))
    if dn: parts.append(dn)
    return " + ".join(parts)

def _disc_name(disc):
    """Legend text for the discretionary dials ("" when every category follows CBO)."""
    if not disc: return ""
    Y = _disc_switch(); cbo = ("inflation", "gdp")
    r = {c: disc_rules(disc.get(c)) for c in DISC_CATS}
    def phrase(pre, post):
        if pre == post: return f"grows with {DISC_RULE_LABEL[pre]}"
        return f"grows with {DISC_RULE_LABEL[pre]} to {Y}, then {DISC_RULE_LABEL[post]}"
    if r["defense"] == r["nondefense"]:
        return "" if r["defense"] == cbo else "Discretionary " + phrase(*r["defense"])
    return "; ".join(f"{nm} {phrase(*r[c])}" for c, nm in (("defense", "Defense"), ("nondefense", "Nondefense"))
                     if r[c] != cbo)

def _econ_name(econ):
    L = econ_levers(); out = []
    for ls in (econ or []):
        meta = L.get(ls.get("lever"), {}); lab = meta.get("label", ls.get("lever"))
        if ls.get("shape") == "custom":
            n = len([1 for v in (ls.get("path") or {}).values() if v])
            out.append(f"{lab} (custom path, {n} yr{'s' if n != 1 else ''})")
            continue
        unit = meta.get("unit", "pp"); pp = _r1(float(ls.get("pp", 0) or 0))
        sgn = "+" if pp >= 0 else "−"
        out.append(f"{lab} {sgn}{abs(pp)}{unit}")
    return ", ".join(out)

# ---- fiscal gap & baseline debt/GDP --------------------------------------- #
def base_debt_pct(y):
    """CBO baseline debt/GDP (%)."""
    D = bundle(); d = D["series"].get("debt_held_public", {}).get(str(y)); g = D["gdp"].get(str(y))
    return d / g * 100.0 if (d is not None and g) else None

def make_base_ctx(baseline_line):
    """Resolve the SELECTED baseline into a context: its economy-adjusted debt/GDP
    (the reference for Goals and the delta display) + its effect + its GDP move.
    baseline_line is a line (fiscal none/Policy/Fixed + economics) or None=CBO."""
    L = _norm_line(baseline_line)
    if not L["fiscal"] and not L["econ"] and not _rate_path(L["rate"]):
        z = _close_effect({}, {}, _z(), _z())
        return {"debt_pct": base_debt_pct, "eff": z, "dGDP": _z(), "line": None}
    eff, _s, dGDP = line_effect(baseline_line, None)     # baseline carries no Goal
    D = bundle(); DEBT = D["series"]["debt_held_public"]; GDP = D["gdp"]
    def bpct(y):
        d = DEBT.get(str(y)); g = GDP.get(str(y))
        if d is None or g is None: return None
        return (d + eff["dDebt"].get(y, 0.0)) / (g + dGDP.get(y, 0.0)) * 100.0
    return {"debt_pct": bpct, "eff": eff, "dGDP": dGDP, "line": baseline_line}

def scen_debt_pct(line, y, ctx=None):
    """A line's economy-adjusted debt/GDP (%)."""
    eff, _s, dGDP = line_effect(line, ctx)
    d = bundle()["series"]["debt_held_public"].get(str(y)); g = bundle()["gdp"].get(str(y))
    if d is None or g is None: return None
    return (d + eff["dDebt"].get(y, 0.0)) / (g + dGDP.get(y, 0.0)) * 100.0

def annuity(start, T):
    R = bundle().get("rates", {}); tot = 0.0
    for t in range(start, T + 1):
        A = 1.0
        for s in range(t + 1, T + 1):
            r = R.get(str(s))
            if r: A *= (1 + r["r"]) / (1 + r["g"])
        tot += A
    return tot

def gap_target_pct(spec=None):
    return base_debt_pct(_proj() - 1)      # the fiscal gap always holds debt at the current level

def _gap_word(g):
    return f"{_rh(abs(g), 2):.2f}pp " + ("tightening" if g >= 0 else "loosening")

def fiscal_gap(spec, line=None, ctx=None):
    """Permanent primary change from 2027 that holds a line's (economy-adjusted)
    debt/GDP at the current level through the end year."""
    end = spec["end"]; start = GAP_START
    if end < start: return None
    dEnd = scen_debt_pct(line, end, ctx) if line else base_debt_pct(end)
    tgt = gap_target_pct(spec)
    if dEnd is None or tgt is None: return None
    den = annuity(start, end)
    if den <= 0: return None
    return dict(gap=(dEnd - tgt) / den, dEnd=dEnd, tgt=tgt, start=start, T=end)

def gap_closed_path(spec, ctx=None):
    base_eff = ctx["eff"] if ctx else None
    base_dgdp = ctx["dGDP"] if ctx else None
    fg = fiscal_gap(spec, ctx["line"] if ctx else None, ctx)
    if not fg: return None
    tau = fg["gap"]; R = bundle().get("rates", {}); GDP = bundle()["gdp"]; proj = _proj()
    DEBT = bundle()["series"]["debt_held_public"]
    prev = 0.0; out = []
    for y in range(spec["start"], spec["end"] + 1):
        base = base_debt_pct(y)
        if base is None: continue
        # the line the path stabilizes = the selected baseline (CBO if none)
        d0 = DEBT.get(str(y)); g = GDP.get(str(y))
        gm = (g + (base_dgdp.get(y, 0.0) if (base_dgdp and y >= proj) else 0.0)) if g else None
        start_pct = ((d0 + (base_eff["dDebt"].get(y, 0.0) if (base_eff and y >= proj) else 0.0)) / gm * 100.0
                     if (d0 is not None and gm) else base)
        if y < proj: out.append((y, start_pct, False)); continue
        r = R.get(str(y), {}).get("r", 0.0)
        dpd = (-tau / 100.0 * gm) if (y >= fg["start"] and gm) else 0.0
        prev += dpd + r * prev
        out.append((y, start_pct + (prev / gm * 100.0 if gm else 0.0), True))
    return out

# --------------------------------------------------------------------------- #
def _apply_delta(lines, ink):
    """Subtract each variable's baseline pointwise; collapse baselines to one zero line."""
    base_by_var = {L["varKey"]: {y: v for (y, v, p) in L["pts"]} for L in lines if L.get("base")}
    out, zero_done = [], False
    for L in lines:
        bm = base_by_var.get(L["varKey"], {})
        pts = [(y, v - bm.get(y, 0.0), p) for (y, v, p) in L["pts"]]
        if L.get("base"):
            if not zero_done:
                out.append(dict(label="Baseline", color=ink, scen=False, base=True,
                                varKey=L["varKey"], pts=pts))
                zero_done = True
        else:
            L2 = dict(L); L2["pts"] = pts; out.append(L2)
    return out

# difference bars — {unordered varkey pair} → (label, minuend_key, subtrahend_key)
_NAMED_DIFF = {
    frozenset({"revenues_total", "outlays_total"}):   ("Deficit", "outlays_total", "revenues_total"),
    frozenset({"revenues_total", "primary_outlays"}): ("Primary deficit", "primary_outlays", "revenues_total"),
}

def _diff_line(la, lb, gray):
    """Grey difference bars between two drawn lines. Named the deficit / primary deficit when the
    pair is {revenues, outlays} / {revenues, primary outlays} (oriented outlays − revenues);
    otherwise 'Difference' = second line − first line."""
    key = frozenset({la.get("varKey"), lb.get("varKey")})
    named = _NAMED_DIFF.get(key)
    if named:
        label, mk, _sk = named
        minuend, subtr = (la, lb) if la.get("varKey") == mk else (lb, la)
    else:
        label, minuend, subtr = "Difference", lb, la
    bm = {y: v for (y, v, p) in subtr["pts"]}
    bp = {y: p for (y, v, p) in subtr["pts"]}
    pts = [(y, v - bm[y], (p or bp.get(y, False))) for (y, v, p) in minuend["pts"] if y in bm]
    if not pts:
        return None
    return dict(label=label, color=gray, scen=False, base=False, bars=True, varKey="__diff__", pts=pts)

def build_lines(spec):
    """Return list of {label,color,scen,pts:[(year,value,proj)]} for a spec.

    spec keys: variables, scenarios (each a line: bare fiscal desc OR {fiscal,econ,label}),
    start, end, transform, proj_start, delta, fiscal_gap, show_diff, and an optional `baseline`
    (a line — none/Policy/Fixed + economics — that Goals reference and delta subtracts)."""
    D = bundle()
    vs = spec["variables"]; descs = spec.get("scenarios", [])
    start, end, proj = spec["start"], spec["end"], spec.get("proj_start", D["meta"]["proj_start"])
    tf = spec.get("transform", "pct_gdp")
    multi = len(vs) > 1; has_scen = len(descs) > 0
    cyc, ink = cycle(), colors()["ink"]
    ctx = make_base_ctx(spec.get("baseline"))
    base_eff, base_dgdp = ctx["eff"], ctx["dGDP"]
    ts = bool(spec.get("timing_shift"))
    lines = []
    for iv, v in enumerate(vs):
        base_color = cyc[iv % len(cyc)] if multi else ink
        lines.append(dict(label=cat_label(v) if (multi or not has_scen) else (spec.get("baseline_label") or "Baseline"),
                          color=base_color, scen=False, base=True, varKey=v,
                          pts=series_for_eff(v, base_eff, base_dgdp, start, end, tf, proj, ts)))
        for i_s, desc in enumerate(descs):
            eff, _solved, dGDP = line_effect(desc, ctx)
            col = cyc[iv % len(cyc)] if multi else cyc[i_s % len(cyc)]
            lbl = (cat_label(v) + " — " if multi else "") + (_norm_line(desc).get("label") or scen_name(desc))
            lines.append(dict(label=lbl, color=col, scen=True, base=False, varKey=v,
                             pts=series_for_eff(v, eff, dGDP, start, end, tf, proj, ts)))
    # optional: the debt-stabilizing path (drawn when the Display toggle asks)
    fg_spec = spec.get("fiscal_gap") or {}
    if (fg_spec.get("draw") and tf == "pct_gdp"
            and "debt_held_public" in vs and end >= GAP_START):
        gp = gap_closed_path(spec, ctx); fg = fiscal_gap(spec, ctx["line"], ctx)
        if gp and fg:
            lines.append(dict(label=f"Held at {int(_rh(fg['tgt'], 0))}% ({_gap_word(fg['gap'])})",
                             color=colors().get("green", "#70AD47"), scen=True, base=False,
                             varKey="debt_held_public", pts=gp))
    if spec.get("delta"): lines = _apply_delta(lines, ink)
    # difference bars: when exactly two value-lines are shown, draw their gap in grey
    if spec.get("show_diff"):
        vlines = [L for L in lines if not L.get("bars")]
        if len(vlines) == 2:
            dl = _diff_line(vlines[0], vlines[1], colors().get("gray", "#8C8C8C"))
            if dl: lines.append(dl)
    return lines

# ---- where the money goes: a line's change by revenue source, program and interest ----- #
BD_ROWS = [  # (group, key, label) — display order; the twin is BD_ROWS in engine.js
    ("revenue", "individual_income_tax", "Individual income taxes"),
    ("revenue", "payroll_tax", "Payroll taxes"),
    ("revenue", "corporate_income_tax", "Corporate income taxes"),
    ("revenue", "customs_duties", "Customs duties"),
    ("revenue", "fed_remittances", "Federal Reserve remittances"),
    ("revenue", "other_revenue", "Other revenues"),
    ("revenue", "revenue_unspecified", "Not assigned to a source"),
    ("outlays", "social_security", "Social Security"),
    ("outlays", "medicare", "Medicare"),
    ("outlays", "medicaid", "Medicaid"),
    ("outlays", "unemployment_comp", "Unemployment compensation"),
    ("outlays", "snap", "SNAP and child nutrition"),
    ("outlays", "tax_credits", "Refundable tax credits"),
    ("outlays", "other_mandatory", "Other mandatory programs"),
    ("outlays", "defense", "Defense (discretionary)"),
    ("outlays", "nondefense", "Nondefense (discretionary)"),
    ("outlays", "outlays_unspecified", "Not assigned to a program"),
    ("interest", "ni_direct", "Interest: rates and inflation on existing debt"),
    ("interest", "ni_debt", "Interest on the added debt"),
]
BD_FROM, BD_TO = 2027, 2036
_BD_REV_KEYS = ("individual_income_tax", "payroll_tax", "corporate_income_tax", "customs_duties",
                "other_revenue")
_BD_OUT_MAP = {"social_security": "social_security", "social_security_oasi": "social_security",
               "social_security_di": "social_security", "medicare_net": "medicare",
               "medicare_gross": "medicare", "medicaid": "medicaid",
               "unemployment_comp": "unemployment_comp", "snap": "snap",
               "defense": "defense", "nondefense": "nondefense"}

def _disc_share(c, y):
    """A discretionary category's share of the total (CBO's split; its 2036 share after)."""
    S = bundle()["series"]; df, nd = S["defense"], S["nondefense"]
    last = min(max(int(k) for k in df), max(int(k) for k in nd))
    a = str(min(y, last))
    return S[c][a] / (df[a] + nd[a])

def line_breakdown(eff, dGDP, end, annual=False):
    """A line's change from CBO's baseline split by revenue source, program and net interest.
    Policy pieces keep their own categories; a Fixed or Goal piece has no source or program
    ("no source given"); economics come from the levers' bd_* rows (BFM levers: the BFM's own
    split; CBO's levers: CBO's totals in the BFM's proportions); discretionary economics are
    split defense/nondefense in CBO's proportions. Each row: the 2027-2036 sum and the end-year
    value ($bn) and the end year as % of the line's GDP; `annual` adds every year's value
    (`years`, $bn — the Explorer's spreadsheet). Rows add to the line's totals."""
    yrs = _sim_years(); acc = {k: _z() for _, k, _ in BD_ROWS}
    fR, fO = eff.get("dRev") or {}, eff.get("dOut") or {}
    for k in sorted(fR):
        t = acc[k if k in _BD_REV_KEYS else "other_revenue"]
        for y in yrs: t[y] += fR[k].get(y, 0.0)
    for k in sorted(fO):
        t = acc[_BD_OUT_MAP.get(k, "other_mandatory")]
        for y in yrs: t[y] += fO[k].get(y, 0.0)
    fRT, fOT = eff.get("fRevTot") or {}, eff.get("fOutTot") or {}
    for y in yrs:
        r = fRT.get(y, 0.0); o = fOT.get(y, 0.0)
        for k in sorted(fR): r -= fR[k].get(y, 0.0)
        for k in sorted(fO): o -= fO[k].get(y, 0.0)
        acc["revenue_unspecified"][y] += r; acc["outlays_unspecified"][y] += o
    bd = eff.get("dBdEcon") or {}
    for c, m in bd.items():
        if c not in acc: continue
        t = acc[c]
        for y in yrs: t[y] += m[y]
    dd = eff.get("dDiscEcon") or {}
    for c in DISC_CATS:
        t = acc[c]
        for y in yrs: t[y] += dd.get(y, 0.0) * _disc_share(c, y)
    nid = eff.get("dNIdirect") or {}
    for y in yrs:
        acc["ni_direct"][y] += nid.get(y, 0.0)
        acc["ni_debt"][y] += eff["dNI"][y] - nid.get(y, 0.0)
    G = bundle()["gdp"]; gend = G.get(str(end))
    if gend is not None: gend += (dGDP or {}).get(end, 0.0)
    rows = []
    for grp, k, lab in BD_ROWS:
        a = acc[k]; s = 0.0
        for y in range(BD_FROM, BD_TO + 1): s += a.get(y, 0.0)
        e = a.get(end)
        row = {"key": k, "group": grp, "label": lab, "sum": _rh(s, 3),
               "end": None if e is None else _rh(e, 3),
               "end_pct": None if (e is None or not gend) else _rh(e / gend * 100.0, 3)}
        if annual: row["years"] = {y: _rh(a[y], 3) for y in yrs}
        rows.append(row)
    return {"from": BD_FROM, "to": BD_TO, "end": end, "rows": rows}

def readout(spec):
    """Off-chart numbers (triple-duty item 2): each line's goal solve + resulting
    deficit, the fiscal gap for the baseline and each line, and end-year values."""
    ctx = make_base_ctx(spec.get("baseline"))
    end = spec["end"]
    ts = bool(spec.get("timing_shift"))
    out = {"baseline_gap": fiscal_gap(spec, ctx["line"], ctx), "lines": []}
    for desc in spec.get("scenarios", []):
        eff, solved, dGDP = line_effect(desc, ctx)
        rec = {"label": _norm_line(desc).get("label") or scen_name(desc),
               "solved": solved, "gap": fiscal_gap(spec, desc, ctx),
               "end_values": {}, "breakdown": line_breakdown(eff, dGDP, end)}
        for v in spec["variables"]:
            pts = series_for_eff(v, eff, dGDP, end, end, spec.get("transform", "pct_gdp"),
                                 spec.get("proj_start", _proj()), ts)
            if pts: rec["end_values"][v] = _rh(pts[-1][1], 3)
        out["lines"].append(rec)
    return out


def goal_vs_baseline(spec):
    """The Simple view's goal card ("Savings needed"): a goal measured against the SELECTED
    baseline. A goal is solved in absolute terms and `readout` reports its primary-deficit change
    against CBO's baseline (The Works says so on screen); the card describes the baseline the
    reader picked, so on current policy it takes off what that baseline already adds to the
    primary deficit — 2027–36 average, the engine's own denominator (CBO GDP).
    spec = {start, end, baseline (None = CBO), goal (a line)}.

    Until 2026-11-25 this arithmetic lived only in the page, where no check reached it; the card
    read 2.01% for "hold debt at 100%" on current policy where 3.66% is right until a reader
    caught it (fixed 2026-11-23). Twin: engine.js goalVsBaseline; fingerprint/ pins its numbers."""
    bl = spec.get("baseline") or None
    ro = readout({"variables": ["debt_held_public"], "start": spec.get("start"), "end": spec["end"],
                  "proj_start": _proj(), "transform": "pct_gdp", "baseline": bl,
                  "scenarios": [spec["goal"]], "fiscal_gap": {}})
    rec = ro["lines"][0] if ro["lines"] else None
    sv = rec["solved"] if rec else None
    is_flow = sv is not None and sv.get("mode") in ("flat", "hold_at", "primary_deficit", "deficit")
    dial = (sv.get("avg") if is_flow else sv.get("tau")) if sv is not None else None
    if is_flow and bl and dial is not None:
        ref = make_base_ctx(bl); GDP = bundle()["gdp"]; s = 0.0; n = 0
        for y in range(2027, 2037):
            g = GDP.get(str(y))
            if g:
                s += (ref["eff"]["dPrim"].get(y, 0.0) or 0.0) / g * 100.0; n += 1
        if n: dial -= s / n
    return {"solved": sv, "dial": dial, "is_flow": is_flow,
            "debt_end": rec["end_values"].get("debt_held_public") if rec else None}


# --------------------------------------------------------------------------- #
# Productivity scenarios (the AI cases) — the Explorer's "Productivity scenarios" tab, the
# Static chart `debt-gdp-ai-scenarios` (ai_scenarios.py) and the United States on the Global
# Fiscal Explorer. Twin: the ai* functions in engine.js; crosscheck and the fingerprint cover both.
#
# One line = a STARTING POINT + CBO's productivity lever + three assumptions about what comes
# with faster growth. Fixed inputs are the bundle's `ai` block (build_lr_data.attach_ai).
#   start     "cbo"        CBO's baseline
#             "realistic"  + policy_share (half) of each of the four current-policy alternatives
#             "fixed"      + a primary deficit `pb` percent of CBO's GDP bigger, every year from 2027
#   endog_bp  rates rise this many basis points per point that debt/GDP exceeds CBO's (2; 0 = off)
#   tfp       CBO's productivity lever, points a year (growth-rate change, 30 years). FY2026 is
#             closed, so the response is moved one year later: it starts in FY2027. The reader's
#             dial is extra REAL GDP GROWTH from productivity; ai_tfp_for_gdp maps it to this.
#   rate_pct  CBO's rule raises interest rates with productivity growth (about one for one with the
#             extra GDP growth by 2036). This is the percent of that response kept: 100 = CBO's
#             rule, 0 = rates do not move with growth.
#   rate_flat a change in rates, in points by 2036, whatever happens to growth, phased in as CBO
#             phases in the response to productivity (rate_per_tfp points per point of TFP).
#   disc      discretionary spending: "cbo" = CBO's rule (inflation to the switch year, GDP after);
#             "real" = inflation only, through the end; a year Y = held at its share of GDP from Y.
#   labor     the labor-market shock, as a multiple of the bad case's (0 = none): unemployment up
#             to u_end by u_full_from and the labor share down to labor_share_end by the end.
#             GDP is unchanged — the shock is about who gets the income. Unemployment: ONLY the
#             lever's outlay rows (its revenue rows assume output falls with Okun's rule). Labor
#             share: revenue and wage-indexed programs. Both superposed from one-time responses.
#   u_end, u_year     the reader's own unemployment path: the rate moves in a straight line from
#             CBO's path to u_end percent in u_year and stays there (None = `labor` decides).
#   ls_end, ls_year   the reader's own labor share: it moves in a straight line from
#             labor_share_now to ls_end percent in ls_year and stays there (None = `labor` decides).
#             A dial that is set replaces that half of the `labor` shock; the other half follows
#             `labor` (so u_end alone, with labor 0, is an unemployment shock and nothing else).
#   tight     a permanent primary tightening from GAP_START, percent of the line's GDP (the gap solve).
AI_CASES = {"good": {"rate_pct": 0.0, "disc": "real", "labor": 0.0},
            "base": {"rate_pct": 100.0, "disc": "share", "labor": 0.0},
            "bad":  {"rate_pct": 100.0, "disc": "share", "labor": 1.0}}

def _ai(): return bundle().get("ai") or {}

def ai_case_spec(case, tfp=0.0, common=None):
    """The spec of a named case ("none" | "good" | "base" | "bad") at a TFP shock, on `common`'s
    starting point and debt feedback."""
    c = dict(common or {})
    spec = {"start": c.get("start", "realistic"), "pb": c.get("pb", 1.0), "endog_bp": c.get("endog_bp", 2.0)}
    if case == "none": return spec
    d = AI_CASES[case]
    spec.update(tfp=tfp, rate_pct=d["rate_pct"], rate_flat=0.0, labor=d["labor"],
                disc=(int(_ai().get("base_disc_from", _proj() + 5)) if d["disc"] == "share" else d["disc"]))
    return spec

def _ai_start_tot(start, pb):
    """The starting point's policy as (dRevTot, dOutTot), $bn."""
    SC = bundle()["scenarios"]; A = _ai(); GDP = bundle()["gdp"]
    dRevTot, dOutTot = _z(), _z()
    if start == "realistic":
        w = float(A.get("policy_share", 0.5))
        half = {"revenue": {}, "outlay": {}}
        for k in A.get("dials", []):
            for kind in ("revenue", "outlay"):
                for cat, m in (SC.get(k) or {}).get(kind, {}).items():
                    tgt = half[kind].setdefault(cat, {})
                    for y, v in m.items():
                        tgt[y] = tgt.get(y, 0.0) + w * v
        for cat, m in half["revenue"].items():
            for y, v in m.items():
                iy = int(y)
                if iy in dRevTot: dRevTot[iy] += v
        for cat, m in half["outlay"].items():
            for y, v in m.items():
                iy = int(y)
                if iy in dOutTot: dOutTot[iy] += v
    elif start == "fixed":
        for y in _sim_years():
            g = GDP.get(str(y))
            if g is None: continue
            dOutTot[y] = timing_frac(y, "immediate") * float(pb or 0) / 100.0 * g
    return dRevTot, dOutTot

def _ai_econ(tfp, rate_pct, rate_flat):
    """CBO's productivity lever at `tfp` with the interest-rate link scaled, one year later."""
    yrs = _sim_years(); G = bundle()["gdp"]
    ec = econ_effect([{"lever": "productivity", "shape": "annual_full", "pp": tfp}] if tfp else [])
    basis = econ_basis("productivity", "annual_full") or {}
    nir = basis.get("d_ni_from_rates", {}); nii = basis.get("d_ni_from_inflation", {})
    k = float(rate_pct) / 100.0
    fl = float(rate_flat or 0.0) / float(_ai().get("rate_per_tfp", 1.2))
    ni = {}
    for y in yrs:
        v = tfp * (k * nir.get(y, 0.0) + nii.get(y, 0.0)) if tfp else 0.0
        if fl: v += fl * nir.get(y, 0.0)
        ni[y] = v
    ec = dict(ec); ec["dNIdirect"] = ni
    out = dict(ec)
    for key in ("dRev", "dMand", "dDisc", "dNIdirect", "dGDP"):
        out[key] = {y: (ec[key][y - 1] / G[str(y - 1)] * G[str(y)] if y > yrs[0] else 0.0) for y in yrs}
    return out

def _ai_year(v, default):
    """A dial's year, kept inside the projection after its first year."""
    yrs = _sim_years()
    return min(max(int(default if v is None else v), yrs[0] + 1), yrs[-1])

def _ai_u_gap(mult, end=None, year=None):
    """Unemployment above CBO's path, points, by year: a straight line to `end` percent in
    `year`, held after (defaults: the bad case's)."""
    A = _ai(); yrs = _sim_years(); U = A.get("cbo_unemployment", {})
    last = U[str(max(int(y) for y in U))]; full = _ai_year(year, A.get("u_full_from", 2036))
    end = float(A.get("u_end", 15.0) if end is None else end)
    return {y: min(1.0, max(0.0, (y - yrs[0]) / (full - yrs[0]))) * (end - U.get(str(y), last)) * mult
            for y in yrs}

def _ai_ws_gap(mult, end=None, year=None):
    """Wages and salaries against baseline, percent of GDP, by year (negative = lower): the labor
    share in a straight line to `end` percent in `year`, held after (defaults: the bad case's)."""
    A = _ai(); yrs = _sim_years(); full = _ai_year(year, yrs[-1])
    drop = (float(A.get("labor_share_now", 60.8)) - float(A.get("labor_share_end", 50.0) if end is None else end)) \
        * float(A.get("ni_gdp", 0.837)) * float(A.get("ws_comp", 0.82))
    return {y: -drop * min(max(0, y - yrs[0]), full - yrs[0]) / (full - yrs[0]) * mult for y in yrs}

def _ai_superpose(lever, row, level, minus=None):
    """Percent-of-GDP response to a level path, from the lever's one-time response by lag
    (less the `minus` row, when given)."""
    yrs = _sim_years(); G = bundle()["gdp"]
    bas = econ_basis(lever, "one_time"); b = bas[row]
    m = (bas.get(minus) or {}) if minus else {}
    R = {y - yrs[0]: (b[y] - m.get(y, 0.0)) / G[str(y)] * 100 for y in yrs}
    prev, out, inc = 0.0, {}, {}
    for y in yrs:
        inc[y] = level[y] - prev; prev = level[y]
    for y in yrs:
        out[y] = _nsum(inc[s] * R[y - s] for s in yrs if s <= y)
    return out

def _ai_ls_outlays(wg, dGDP, gm):
    """(The labor-share shock's mandatory outlays, its Social Security part), percent of the line's GDP: every program but
    Social Security by the lever's one-time response by lag; Social Security through the
    compensation weights on wages (wg / baseline wages and salaries), plus the product of that
    with the line's productivity gain (see _comp_apply)."""
    yrs = _sim_years(); G = bundle()["gdp"]; S = bundle()["series"]
    rest = _ai_superpose("laborshare", "d_mandatory", wg, minus="bd_social_security")
    ws = _comp_ws()
    cW = {y: wg[y] / ws for y in yrs}
    cP = {y: dGDP[y] / G[str(y)] for y in yrs}
    out, ssp = {}, {}
    for y in yrs:
        ss = _comp_kern("social_security", cW, y) * S["social_security"][str(y)] + _comp_cross_ss(cP, cW, y)
        ssp[y] = ss / gm[y] * 100
        out[y] = rest[y] + ssp[y]
    return out, ssp

def ai_case(spec=None):
    """One productivity-scenario line. Returns debt, deficit, primary deficit and net interest
    as percent of the line's GDP by fiscal year (the two years before the projection included),
    the line's GDP, discretionary spending as a share of it, the labor-shock parts and `eff`."""
    spec = spec or {}
    B = bundle(); S = B["series"]; G = B["gdp"]; P = B["indexes"]["gdp_price"]
    yrs = _sim_years()
    tfp = float(spec.get("tfp") or 0.0)
    ec = _ai_econ(tfp, spec.get("rate_pct", 100.0), spec.get("rate_flat", 0.0))
    fRev, fOut = _ai_start_tot(spec.get("start", "realistic"), spec.get("pb", 1.0))
    gm = {y: G[str(y)] + ec["dGDP"][y] for y in yrs}
    D = {y: S["discretionary"][str(y)] for y in yrs}
    disc = spec.get("disc", "cbo")
    if disc == "cbo":
        T = {y: D[y] + ec["dDisc"][y] for y in yrs}
    elif disc == "real":
        sw = _disc_switch()
        T = {y: (D[y] if y <= sw else D[sw] * P[str(y)] / P[str(sw)]) for y in yrs}
    else:
        Y = min(max(int(disc), yrs[0]), yrs[-1])
        T = {y: (D[y] if y < Y else D[Y] / gm[Y] * gm[y]) for y in yrs}
    dRev = {y: fRev[y] + ec["dRev"][y] for y in yrs}
    dOut = {y: fOut[y] + ec["dMand"][y] + (T[y] - D[y]) for y in yrs}
    labor = float(spec.get("labor") or 0.0); parts = {}
    u_end, ls_end = spec.get("u_end"), spec.get("ls_end")
    ug = (_ai_u_gap(1.0, u_end, spec.get("u_year")) if u_end is not None
          else _ai_u_gap(labor) if labor else None)
    wg = (_ai_ws_gap(1.0, ls_end, spec.get("ls_year")) if ls_end is not None
          else _ai_ws_gap(labor) if labor else None)
    if ug is not None or wg is not None:
        parts = dict(unemp_outlays=_ai_superpose("unemployment", "d_mandatory", ug) if ug is not None else _z(),
                     ls_revenue=_ai_superpose("laborshare", "d_revenues", wg) if wg is not None else _z(),
                     ls_outlays=_z(), ls_ss=_z())
        if wg is not None:   # ls_ss: the Social Security part of ls_outlays (the Global Fiscal Explorer reads it)
            parts["ls_outlays"], parts["ls_ss"] = _ai_ls_outlays(wg, ec["dGDP"], gm)
        for y in yrs:
            dOut[y] += (parts["unemp_outlays"][y] + parts["ls_outlays"][y]) / 100 * gm[y]
            dRev[y] += parts["ls_revenue"][y] / 100 * gm[y]
    tight = float(spec.get("tight") or 0.0)
    if tight:
        dOut = {y: dOut[y] - (tight / 100.0 * (G[str(y)] + ec["dGDP"][y]) if y >= GAP_START else 0.0)
                for y in yrs}
    dr = _rate_path(spec.get("rate_scenario"))
    eff = _close_combined({}, {}, dRev, dOut, ec["dNIdirect"], ec["dGDP"],
                          float(spec.get("endog_bp", 2.0) or 0.0), dr)
    out = {"debt": {}, "deficit": {}, "primary": {}, "net_interest": {}}
    for y in (yrs[0] - 2, yrs[0] - 1):
        g = G[str(y)]
        out["debt"][y] = S["debt_held_public"][str(y)] / g * 100
        out["deficit"][y] = S["deficit"][str(y)] / g * 100
        out["primary"][y] = S["primary_deficit"][str(y)] / g * 100
        out["net_interest"][y] = S["net_interest"][str(y)] / g * 100
    for y in yrs:
        out["debt"][y] = (S["debt_held_public"][str(y)] + eff["dDebt"][y]) / gm[y] * 100
        out["deficit"][y] = (S["deficit"][str(y)] + eff["dDef"][y]) / gm[y] * 100
        out["primary"][y] = (S["primary_deficit"][str(y)] + eff["dPrim"][y]) / gm[y] * 100
        out["net_interest"][y] = (S["net_interest"][str(y)] + eff["dNI"][y]) / gm[y] * 100
    out.update(gdp=gm, disc={y: T[y] / gm[y] * 100 for y in yrs}, parts=parts, eff=eff)
    return out

def _ai_root(r, n):
    """The n-th root of r by Newton's method on multiplication alone — the same operations in
    the same order as engine.js, so both engines give the same last digit (a library power
    function need not)."""
    x = 1.0 + (r - 1.0) / n
    for _ in range(12):
        p = 1.0
        for _i in range(n - 1): p *= x
        x = x - (p * x - r) / (n * p)
    return x

def ai_gdp_gain(tfp):
    """Average extra real GDP growth a year over the projection, points, from a TFP shock."""
    yrs = _sim_years(); G = bundle()["gdp"]; end = yrs[-1]
    b = (econ_basis("productivity", "annual_full") or {}).get("d_nominal_gdp_fy", {})
    d = (tfp * b.get(end - 1, 0.0)) / G[str(end - 1)] * G[str(end)]
    return (_ai_root((G[str(end)] + d) / G[str(end)], end - yrs[0]) - 1) * 100

def ai_tfp_for_gdp(g):
    """The TFP shock that adds `g` points a year to real GDP growth (bisection; four decimals)."""
    if not g: return 0.0
    lo, hi = 0.0, 3.0
    for _ in range(40):
        m = (lo + hi) / 2
        if ai_gdp_gain(m) < g: lo = m
        else: hi = m
    return math.floor((lo + hi) / 2 * 1e4 + 0.5) / 1e4

def ai_target(spec=None):
    """Sustainability target: the starting point's debt in the first projection year (FY2026),
    percent of GDP. A line is sustainable when its debt is back there in the last year."""
    return ai_case(ai_case_spec("none", common=spec))["debt"][_proj()]

def ai_gap(spec, target=None):
    """The fiscal gap of a line: the permanent increase in the primary balance from GAP_START,
    percent of the line's GDP, that brings its debt in the last year back to `target`."""
    if target is None: target = ai_target(spec)
    end = _sim_years()[-1]; lo, hi = -10.0, 15.0
    for _ in range(50):
        m = (lo + hi) / 2
        if ai_case(dict(spec, tight=m))["debt"][end] > target: lo = m
        else: hi = m
    return (lo + hi) / 2

def ai_needed(spec, target=None):
    """The TFP shock at which the line's own assumptions bring debt back to `target` by the last
    year with no policy change: None if more than 5 points, 0.0 if none is needed."""
    if target is None: target = ai_target(spec)
    end = _sim_years()[-1]
    f = lambda t: ai_case(dict(spec, tfp=t))["debt"][end]
    lo, hi = 0.0, 5.0
    if f(hi) > target: return None
    if f(lo) <= target: return 0.0
    for _ in range(40):
        m = (lo + hi) / 2
        if f(m) > target: lo = m
        else: hi = m
    return (lo + hi) / 2

def ai_panel(spec=None):
    """Everything the Productivity scenarios tab shows. spec = {gdp_pp, start, pb, endog_bp,
    yours: {rate_pct | rate_flat, disc, labor, u_end, u_year, ls_end, ls_year} or None}. Lines: No AI, Good, Base, Bad and,
    when `yours` is given, the reader's own case. Each carries its paths, its fiscal gap and the
    extra GDP growth from productivity that would close the gap with no policy change."""
    spec = spec or {}
    g = float(spec.get("gdp_pp", 0.5) or 0.0)
    tfp = ai_tfp_for_gdp(g)
    target = ai_target(spec)
    lines = []
    def add(key, s, with_needed=True):
        r = ai_case(s)
        rec = {"key": key, "spec": s, "gap": ai_gap(s, target)}
        for k in ("debt", "deficit", "primary", "net_interest", "gdp", "disc"): rec[k] = r[k]
        if with_needed:
            t = ai_needed(s, target)
            rec["needed_tfp"] = t
            rec["needed"] = None if t is None else (0.0 if t == 0 else ai_gdp_gain(t))
        lines.append(rec)
    add("none", ai_case_spec("none", common=spec), with_needed=False)
    for c in ("good", "base", "bad"):
        add(c, ai_case_spec(c, tfp, spec))
    y = spec.get("yours")
    if y:
        s = ai_case_spec("none", common=spec)
        s.update(tfp=tfp, rate_pct=float(y.get("rate_pct", 0.0) or 0.0), rate_flat=float(y.get("rate_flat", 0.0) or 0.0),
                 disc=y.get("disc", "real"), labor=float(y.get("labor", 0.0) or 0.0))
        for k in ("u_end", "ls_end"):
            if y.get(k) is not None: s[k] = float(y[k])
        for k in ("u_year", "ls_year"):
            if y.get(k) is not None: s[k] = int(y[k])
        add("yours", s)
    return {"gdp_pp": g, "tfp": tfp, "target": target, "years": [_proj() - 2, _proj() - 1] + _sim_years(),
            "lines": lines}
