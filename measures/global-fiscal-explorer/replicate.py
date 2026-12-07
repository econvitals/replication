"""Global Fiscal Explorer — rebuilds the arithmetic of econvitals.org's Global Fiscal Explorer.

    python replicate.py        # no keys; two downloads from econvitals.org

The page carries the published debt projections of eleven advanced economies, extends each to 2056 and
simulates it under faster or slower productivity growth and higher or lower interest rates. Its inputs
are the projections themselves, typed or read from the publishers' tables and PDFs (the IMF, the European
Commission, Bruegel, CBO, the OBR and nine other national agencies); they are read here from the page's
own data file, `data/fiscal.json`, which records each one with its source, table and link. What this
script rebuilds, from those inputs alone and sharing no code with the page, is everything the page
computes from them:

1. THE REPRODUCTION. With no change in growth or rates, every baseline's own debt path, year by year to
   2056, for every country and every baseline the page carries. Debt follows

       d_t = d_{t-1} (1 + i_t) / (1 + n_t) - pb_t + sfa_t

   with i the effective interest rate on the debt (the source's own net interest over last year's debt),
   n nominal GDP growth, pb the primary balance and sfa the source's other debt flows, defined as what is
   left over, so this step checks the recursion and the reading of each source rather than any judgment.

2. THE PRODUCTIVITY SCENARIOS of the Occasional Post "Can AI Fix Government Budgets?" (December 6, 2026),
   for the ten countries the page runs on its own engine: the extra productivity growth, in percentage
   points a year from 2027, that brings each country's debt in 2056 back to its 2026 level in the good,
   base and bad cases, and the fiscal gap with no AI (the permanent change in the primary balance from
   2027 that does the same). The definitions, every one of them, follow; they are the page's About tab
   in symbols. The United States' numbers under these cases come from the U.S. Fiscal Explorer's engine
   on CBO's rules, rebuilt in ../fiscal-explorer/, not from this one.

EXTENDING A BASELINE. After its last year, real growth and inflation keep their last values; the other
debt flows continue at their average over the source's last three years; the effective rate holds at the
source's last-year rate; and the primary balance holds its last value under the rule "flat" and, under
every other rule, falls by the further rise in age-related spending (the country's `ageing` path,
interpolated in straight lines). A source that leaves aging out (`includes_ageing` false) gets it from
its first year under every rule but "flat".

A CHANGE IN GROWTH, dg points of real growth a year from 2027, raises the level of real GDP against the
baseline by the index W_t = W_{t-1} (1 + (g_t + dg)/100) / (1 + g_t/100), W_2026 = 1, and moves the
primary balance, under the rule "drag" that the cases use, by the sum of
    pensions x (1 - R)          R = 1/W for price-indexed pensions ("price_full"), the mean of W over the
                                last K + 1 years divided by W for price indexation with a lag ("price"),
                                a mix of the two for Canada ("mixed_can"), and 1 (no gain) for wage-linked
    fixed x (1 - 1/W_min(t,h))  spending fixed in cash or real terms for h years, then a constant share
    health x s x (1 - 1/W)      s = 0 in the cases (health grows with GDP)
    revenue x (W^drag - 1)      bracket creep
each share taken in its year where the country carries a path. The interest rate on the debt moves by
    di_t = (1 - a) di_{t-1} + a phi rho dg / 100            a = the share of the debt repriced in a year,
    df_t = (1 - a_h) df_{t-1} + a_h phi beta (d_{t-1} - ref_{t-1}) / 10000
with a counting central-bank holdings as short-term debt, a_h not counting them, phi net over gross debt
for the IMF's gross-debt lines (1 otherwise), beta = 2 basis points per point of debt, and ref the same
country's path with no change in growth (with the bad case's shock, for the bad case).

THE CASES. Baseline "preferred" (the national official projection; the IMF's net-debt line for
Germany); rule "drag"; good: rho = 0 and fixed spending held fixed through 2056 (h = 30); base: rho = 1
and h = 5; bad: the base case plus, each year 2027-2056, the labor-market shock of `data/ai_cases.json`
(`hit`, percent of GDP) added to the primary balance, with its U.S. Social Security piece (`hit_pension`)
replaced by the country's own pension response to the lower wages (`wage_gap`; pension_shock, Jason 2026-12-06). The growth needed is found by bisection on 0-5
points (40 halvings; 0 when the path already ends at or below its 2026 level); the fiscal gap by
bisection on -15 to +15 percent of GDP (50 halvings).

Writes output/reproduction.csv (key "country|baseline|year" by position in the page's data file, as the
nightly check reads it), output/cases.csv, and output/case_paths.csv (debt in every year of each case at
0.5 point of extra growth, the post's default; for reading, not compared).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.econdata import published, save  # noqa: E402

DATA = "site:tools/global-fiscal-explorer/data/fiscal.json"
CASES = "site:tools/global-fiscal-explorer/data/ai_cases.json"
Y0, YEND = 2026, 2056
T = YEND - Y0
PREFERRED = {"DEU": "imf_net"}
CASE_S = dict(cons=True, lr="hold", fb=2, fbRef="base", health="gdp", sfa="carry", start=2027, phase=0,
              defense="none", nfhold=False)


def nn(a, b):
    """JavaScript's a ?? b: b only when a is missing or null."""
    return a if a is not None else b


def case_spec(cs: str) -> dict:
    rho = 0 if cs in ("good", "none") else 1
    return {"base": "preferred", "rule": "drag", "rho": rho,
            "S": {**CASE_S, "fixedH": 30 if cs == "good" else 5, "shock": 1 if cs == "bad" else 0}}


def ageing_at(c: dict, y: int) -> float:
    A = c.get("ageing")
    if not A or not A["years"]:
        return 0
    yrs, ch = A["years"], A["change"]
    if y <= yrs[0]:
        return ch[0]
    for k in range(len(yrs) - 1):
        if y <= yrs[k + 1]:
            f = (y - yrs[k]) / (yrs[k + 1] - yrs[k])
            return ch[k] + f * (ch[k + 1] - ch[k])
    return ch[-1]


def baseline(c: dict, src: dict, rule: str, S: dict) -> dict:
    p = c["params"]
    alpha = p["alpha_cons"] if S["cons"] else p["alpha_head"]
    phi = c["phi_netgross"] if src.get("phi") == "netgross" else 1
    phi_shock = c["phi_netgross"] if (src.get("phi_shock") or src.get("phi")) == "netgross" else 1
    B = {"d0": src["debt"][0], "pb": [], "g": [], "infl": [], "i": [], "sfa": [], "alpha": alpha,
         "alphaHead": p["alpha_head"], "phi": phi, "phiShock": phi_shock}
    yrs = src["years"]
    end = yrs[-1]
    k = lambda y: y - yrs[0]  # noqa: E731
    pb_end, g_end, pi_end = src["pb"][k(end)], src["g"][k(end)], src["infl"][k(end)]
    d_prev, i_prev, sfa_after, i_end = src["debt"][0], None, None, None
    no_ageing = src.get("includes_ageing") is False
    for t in range(1, T + 1):
        y = Y0 + t
        sfa = 0
        if y <= end:
            g, pi, pb = src["g"][k(y)], src["infl"][k(y)], src["pb"][k(y)]
            if no_ageing and rule != "flat":
                pb -= ageing_at(c, y) - ageing_at(c, yrs[0])
            n = (1 + g / 100) * (1 + pi / 100) - 1
            ni, d = src["ni"][k(y)], src["debt"][k(y)]
            i = ni * (1 + n) / d_prev
            sfa = d - d_prev / (1 + n) - ni + pb
            d_prev = d
        else:
            mode = S.get("sfa") or "carry"
            if sfa_after is None:
                w = B["sfa"][-3:]
                if mode != "stop" and w:
                    tot = 0
                    for x in w:
                        tot += x
                    sfa_after = tot / len(w)
                else:
                    sfa_after = 0
            sfa = sfa_after * max(0, 1 - (y - end) / 10) if mode == "fade" else sfa_after
            g, pi = g_end, pi_end
            pb = pb_end - (0 if rule == "flat" else ageing_at(c, y) - ageing_at(c, yrs[0] if no_ageing else end))
            if i_end is None:
                i_end = i_prev
            lr = S.get("lr") or "hold"
            if lr == "today":
                i = (1 - p["alpha_head"]) * i_prev + p["alpha_head"] * phi * (c["y10"]["y10"] / 100)
            elif lr == "converge":
                i = i_end + (phi * (0.02 + pi / 100) - i_end) * (y - end) / max(1, YEND - end)
            else:
                i = i_end
        i_prev = i
        B["g"].append(g); B["infl"].append(pi); B["pb"].append(pb); B["i"].append(i); B["sfa"].append(sfa)
    return B


def ec_prem(d: float) -> float:
    return 0.06 * max(0, d - 90)


def pension_shock(c, src, p, at, P, t, w):
    """The bad case's lower wages lower each country's pensions by its own rules (2026-12-06): w = wages against
    baseline (a fraction, t = 1 is 2027). Wage-linked at award and price-indexed after ('price', and 'mixed_can' for
    its wage-linked part) follows the average wage of the last K + 1 years; earnings-linked ('wage') follows this
    year's; price-indexed throughout ('price_full') does not move. Returns the change in the primary balance."""
    w_at = lambda k: (w[k - 1] or 0) if k >= 1 else 0  # noqa: E731
    ptype = src.get("ptype") or p.get("ptype")
    full = nn(src.get("full_share"), p.get("full_share"))

    def win(K):
        s = 0
        for k in range(K + 1):
            s += w_at(t - k)
        return s / (K + 1)
    resp = 0
    if ptype == "price":
        resp = win(p["K"])
    elif ptype == "wage":
        resp = w_at(t)
    elif ptype == "mixed_can":
        resp = (1 - full) * win(p["K"])
    return -at(P, t) * resp


def core(c, src, B, rule, A, S, ref, extra_pb, hit):
    p = c["params"]
    paths = c.get("paths") or {}
    P = nn(src.get("pension"), nn(paths.get("pension"), p.get("pension")))
    Q = nn(src.get("fixed_q"), p.get("fixed_q"))
    H = nn(src.get("health"), nn(paths.get("health"), p.get("health")))
    at = lambda v, t: v[min(t, len(v) - 1)] if isinstance(v, list) else v  # noqa: E731
    rev = nn(src.get("rev"), p.get("rev"))
    g_off = src.get("gross_offset") or 0
    h_share = 1 if S["health"] == "none" else 0.5 if S["health"] == "half" else 0
    W = [1]
    debt = [B["d0"]]
    d, di, dif = B["d0"], 0, 0
    fb = S.get("fb")
    for t in range(1, T + 1):
        gb, pi = B["g"][t - 1], B["infl"][t - 1]
        y, st, ph = Y0 + t, S.get("start") or 2027, S.get("phase") or 0
        ramp = 0 if y < st else (min(1, (y - st + 1) / ph) if ph else 1)
        dg = ramp * (A["g"] - gb if A["mode"] == "level" else A["g"])
        W.append(W[t - 1] * (1 + (gb + dg) / 100) / (1 + gb / 100))
        n = (1 + (gb + dg) / 100) * (1 + pi / 100) - 1
        dm = (ramp * A["dr"] if A.get("dr") is not None else A["rho"] * dg) / 100
        dmf = 0
        if fb and ref:
            r = ref[t - 1]
            dmf = (ec_prem(d + g_off) - ec_prem(r + g_off)) / 100 if fb == "ec" else fb * (d - r) / 10000
        di = (1 - B["alpha"]) * di + B["alpha"] * B["phiShock"] * dm
        dif = (1 - B["alphaHead"]) * dif + B["alphaHead"] * B["phiShock"] * dmf
        i = B["i"][t - 1] + di + dif
        dpb = extra_pb or 0
        if S.get("shock") and hit:
            h, hp, w = hit["hit"], hit.get("hit_pension"), hit.get("wage_gap")
            dpb += S["shock"] * ((h[t - 1] or 0) - ((hp[t - 1] or 0) if hp else 0)
                                 + (pension_shock(c, src, p, at, P, t, w) if w else 0))
        if rule in ("index", "drag", "upper"):
            Wt = W[t]

            def price_k(K):
                s = 0
                for kk in range(K + 1):
                    s += W[t - kk] if t - kk >= 0 else 1
                return s / (K + 1) / Wt
            Rp = 1
            ptype = src.get("ptype") or p.get("ptype")
            full = nn(src.get("full_share"), p.get("full_share"))
            if ptype == "price":
                Rp = price_k(p["K"])
            elif ptype == "price_full":
                Rp = 1 / Wt
            elif ptype == "mixed_can":
                Rp = full / Wt + (1 - full) * price_k(p["K"])
            dpb += at(P, t) * (1 - Rp)
            fh = nn(S.get("fixedH"), p["fixed_h"])
            if rule == "upper":
                dpb += p["other_o"] * (1 - 1 / Wt) + max(0, at(Q, t) - p["other_o"]) * (1 - 1 / W[min(t, fh)])
            else:
                dpb += at(Q, t) * (1 - 1 / W[min(t, fh)])
            dpb += at(H, t) * h_share * (1 - 1 / Wt)
            if rule == "drag":
                dpb += rev * (Wt ** p["drag"] - 1)
        pb = B["pb"][t - 1] + dpb
        d_new = d * (1 + i) / (1 + n) - pb + B["sfa"][t - 1]
        debt.append(d_new)
        d = d_new
    return debt


def prep(c, src, rule, S, hit):
    B = baseline(c, src, rule, S)
    ref = None
    if S.get("fb"):
        if S.get("fbRef") == "level":
            ref = [B["d0"]] * T
        else:
            ref = core(c, src, B, rule, {"mode": "delta", "g": 0, "rho": 0}, {**S, "fb": 0}, None, 0, hit)[:T]
    return B, ref


def needed(c, src, rule, rho, S, hit):
    B, ref = prep(c, src, rule, S, hit)
    end = lambda g: core(c, src, B, rule, {"mode": "delta", "g": g, "rho": rho}, S, ref, 0, hit)[T]  # noqa: E731
    lo, hi = 0, 5
    if end(hi) > B["d0"]:
        return float("inf")
    if end(lo) <= B["d0"]:
        return 0
    for _ in range(40):
        m = (lo + hi) / 2
        if end(m) > B["d0"]:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def fiscal_gap(c, src, rule, A, S, hit):
    B, ref = prep(c, src, rule, S, hit)
    end = lambda x: core(c, src, B, rule, A, S, ref, x, hit)[T]  # noqa: E731
    lo, hi = -15, 15
    if end(lo) < B["d0"] or end(hi) > B["d0"]:
        return float("nan")
    for _ in range(50):
        m = (lo + hi) / 2
        if end(m) > B["d0"]:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def main() -> None:
    D, AI = published(DATA), published(CASES)
    hit = AI   # the shock (`hit`), its U.S. Social Security piece (`hit_pension`) and the wage path (`wage_gap`)

    # 1. the reproduction: every baseline, no change, the source's own rule ("flat" = as published)
    S0 = dict(cons=True, lr="hold", fb=0, fbRef="base", health="gdp", sfa="carry", start=2027, phase=0,
              defense="none", nfhold=False)
    rows = []
    for ci, c in enumerate(D["countries"]):
        for si, src in enumerate(c["sources"]):
            debt = core(c, src, baseline(c, src, "flat", S0), "flat", {"mode": "delta", "g": 0, "rho": 0},
                        S0, None, 0, None)
            for yi, y in enumerate(src["years"]):
                if y <= YEND:
                    rows.append({"key": f"{ci}|{si}|{yi}", "iso": c["iso"], "baseline": src["id"], "year": y,
                                 "debt": debt[y - Y0]})
    save(pd.DataFrame(rows).set_index("key"), HERE, "reproduction")

    # 2. the cases, for every country but the United States
    out, paths = [], []
    for c in D["countries"]:
        if c["iso"] == "USA":
            continue
        base_id = PREFERRED.get(c["iso"], "national")
        src = next(s for s in c["sources"] if s["id"] == base_id)
        row = {"iso": c["iso"], "baseline": base_id}
        for cs in ("good", "base", "bad"):
            sp = case_spec(cs)
            row[cs] = needed(c, src, sp["rule"], sp["rho"], sp["S"], hit)
        sp = case_spec("none")
        row["gap"] = fiscal_gap(c, src, sp["rule"], {"mode": "delta", "g": 0, "rho": 0}, sp["S"], hit)
        out.append(row)
        for cs in ("none", "good", "base", "bad"):
            sp = case_spec(cs)
            B, ref = prep(c, src, sp["rule"], sp["S"], hit)
            g = 0 if cs == "none" else 0.5
            debt = core(c, src, B, sp["rule"], {"mode": "delta", "g": g, "rho": sp["rho"]}, sp["S"], ref, 0, hit)
            for t, v in enumerate(debt):
                paths.append({"iso": c["iso"], "case": cs, "year": Y0 + t, "debt": v})
    cases = pd.DataFrame(out).set_index("iso")
    cases.to_csv(HERE / "output" / "cases.csv", float_format="%.12f")
    save(pd.DataFrame(paths).set_index("iso"), HERE, "case_paths")
    print(cases.round(4).to_string())
    print(f"reproduction: {len(rows)} source years")


if __name__ == "__main__":
    main()
