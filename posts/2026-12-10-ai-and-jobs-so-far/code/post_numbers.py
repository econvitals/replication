"""Every number in the post, recomputed from data/. main() returns a dict {metric: value} and writes the tables
behind the figures to output/."""
import numpy as np
import pandas as pd

import frozen
import older
import trend as T

F = frozen.load()
NM = T.IND.industry_name
NOW = T.LAST                                     # October 2026 (three-month averages are August-October 2026)
NOV22 = pd.Timestamp("2022-11-01")               # ChatGPT


def r(x, d=4):
    return None if x is None else round(float(x), d)


def ym(t):
    return pd.Timestamp(t).strftime("%Y-%m")


# Figure 5's short labels (from the post's figure), keyed by BLS industry code
SHORT = {"50513190": "Directory publishers", "20237120": "Oil and gas pipeline construction", "60561410": "Document preparation",
         "42441210": "RV dealers", "32329140": "Breweries, wineries, distilleries", "70713990": "Other amusement and recreation",
         "50519290": "Web search, other info services", "43492200": "Local messengers and delivery", "20238130": "Framing contractors",
         "31336612": "Boat building", "70713290": "Other gambling (incl. online betting)", "60541713": "Nanotechnology R&D",
         "42459120": "Hobby, toy and game stores", "10211000": "Oil and gas extraction", "80813219": "Other grantmaking and giving",
         "44221118": "Nuclear, hydro, solar, wind power", "60541213": "Tax preparation", "43485300": "Taxi and limousine",
         "65621112": "Psychiatrists’ offices", "41423940": "Jewelry wholesalers"}


def main(out):
    N = {}
    W = T.weights(NOW)
    e = T.POS[NOW]
    tp12 = T.NSA[T.AGG].iloc[e - 11:e + 1].mean()

    # ---------------- the industries and the groups
    N["n_industries"] = len(T.LEAF)
    N["leaf_share_of_private_jobs"] = r(100 * W.sum() / tp12)
    N["leaf_share_5_or_6_digit"] = r(100 * (T.TOK[T.LEAF].str.len() >= 5).mean())
    N["n_heavily_exposed"] = len(T.GPT55)
    N["heavily_exposed_share_of_industries"] = r(100 * len(T.GPT55) / len(T.LEAF))
    N["heavily_exposed_share_of_private_jobs"] = r(100 * W[T.GPT55].sum() / tp12)
    named = {"banking": ("522",), "insurance": ("524",), "accounting and payroll": ("5412",), "software publishing": ("5132",),
             "computer programming and systems design": ("5415",), "data processing and web hosting": ("518",), "call centers": ("56142",)}
    N["heavily_exposed_include_named"] = int(all(any(T.TOK[c].startswith(p) for c in T.GPT55) for p in named.values()))
    N["n_extremely_exposed"] = len(T.TOP5)
    phrases = ["software publishers", "custom computer programming", "computer systems design", "computer facilities management",
               "other computer related services"]
    names5 = [NM[c].lower() for c in T.TOP5]
    N["extremely_exposed_are_named"] = int(sorted(any(p in n for n in names5) for p in phrases) == [True] * 5
                                           and all(any(p in n for p in phrases) for n in names5))
    N["n_tech"] = len(T.TECH)
    for p in frozen.TECH_PREFIX:
        N[f"tech_n_{p}"] = sum(T.TOK[c].startswith(p) for c in T.TECH)
    N["n_rest"] = len(T.REST)
    sec = pd.Series({c: T.sector(T.TOK[c]) for c in T.GPT55})
    N["rest_in_named_sectors"] = int((sec[T.REST] != "Other").sum())
    N["n_felten"] = len(T.FELTEN)
    N["felten_n_computer"] = sum(T.TOK[c].startswith(frozen.TECH_PREFIX) for c in T.FELTEN)
    N["felten_fewer_computer_than_gpt"] = int(N["felten_n_computer"] < N["n_tech"])
    top_f = T.EXP.loc[T.FELTEN].sort_values("lm_aiie", ascending=False)
    N["felten_top15_legal_finance_insurance"] = int(sum(T.TOK[c].startswith(("5411", "52")) for c in top_f.index[:15]))
    N["felten_includes_consulting"] = int(any(T.TOK[c].startswith("5416") for c in T.FELTEN))
    N["n_goldman"] = len(T.GOLDMAN)
    N["goldman_n_types"] = sum(any(T.TOK[c].startswith(p) for c in T.GOLDMAN) for p in ("56142", "5132", "54161", "5418"))
    N["trend_fit_window"] = "2015-03 to 2020-02"

    # ---------------- Figure 1: the six groups against the 2015-19 trend
    paths = T.paths_2015_19(sum([g[2] for g in T.GROUPS], []))
    fig1 = {}
    for lab, key, mem in T.GROUPS:
        w = W[mem]
        p = 100 * np.expm1((paths[mem] * w).sum(1) / w.sum())
        fig1[lab] = p.loc["2016-01-01":]
        N[f"fig1_{key}_now"] = r(p.loc[NOW])
        N[f"fig1_{key}_nov2022"] = r(p.loc[NOV22])
        N[f"fig1_{key}_change_12m"] = r(p.loc[NOW] - p.loc[NOW - pd.DateOffset(months=12)])
        N[f"fig1_{key}_tech_share"] = r(100 * w[[c for c in mem if c in T.TECH or T.TOK[c].startswith(frozen.TECH_PREFIX)]].sum() / w.sum())
    pd.DataFrame(fig1).to_csv(out / "figure1_groups_vs_trend.csv", float_format="%.4f")
    keys = [g[1] for g in T.GROUPS]
    N["groups_below_trend_now"] = sum(N[f"fig1_{k}_now"] < 0 for k in keys)
    N["groups_lower_than_a_year_ago"] = sum(N[f"fig1_{k}_change_12m"] < 0 for k in keys)
    N["groups_above_trend_nov2022"] = sum(N[f"fig1_{k}_nov2022"] > 0 for k in keys)
    N["groups_fallen_since_nov2022"] = sum(N[f"fig1_{k}_now"] < N[f"fig1_{k}_nov2022"] for k in keys)
    share = pd.Series({k: N[f"fig1_{k}_tech_share"] for k in keys})
    fall = pd.Series({k: N[f"fig1_{k}_now"] - N[f"fig1_{k}_nov2022"] for k in keys})
    N["tech_share_vs_fall_rank_corr"] = r(share.rank().corr(fall.rank()))

    # ---------------- computers and software jobs (seasonally adjusted)
    sa = F["sa"][T.TECH].sum(axis=1, min_count=len(T.TECH)).dropna()
    N["tech_sa_peak_month"] = ym(sa.idxmax())
    N["tech_sa_peak_thousands"] = r(sa.max(), 1)
    N["tech_sa_now_thousands"] = r(sa.loc[NOW], 1)
    N["tech_sa_change_since_peak"] = r(100 * (sa.loc[NOW] / sa.max() - 1))
    dc = sa.loc["1995-01-01":"2007-12-01"]
    pk = dc.loc[:"2002-12-01"].idxmax()
    N["tech_sa_dotcom_peak_month"] = ym(pk)
    N["tech_sa_dotcom_drawdown"] = r(100 * (dc.loc[pk:].min() / dc.loc[pk] - 1))
    N["tech_dotcom_vs_now_drawdown_ratio"] = r(N["tech_sa_dotcom_drawdown"] / N["tech_sa_change_since_peak"])
    # relative to trend: the computers-and-software group against the 60 months before each peak, 80 months on
    cyc = {}
    for peak in ("2001-03-01", "2020-02-01"):
        p = T.POS[pd.Timestamp(peak)]
        path = {}
        for h in range(-12, 81):
            if p + h > T.POS[NOW]:
                break
            rel, _ = T.relative(peak, 60, h)
            path[h] = T.group_avg(rel, T.TECH, T.weights(T.DATES[p + h]))
        cyc[peak] = pd.Series(path)
    pd.DataFrame(cyc).to_csv(out / "tech_two_cycles.csv", float_format="%.4f")
    for peak, key in (("2001-03-01", "2001"), ("2020-02-01", "2020")):
        s = cyc[peak]
        N[f"tech_cycle{key}_fall_from_max"] = r(s.loc[80] - s.max())
    N["tech_dotcom_vs_now_trend_fall_ratio"] = r(N["tech_cycle2001_fall_from_max"] / N["tech_cycle2020_fall_from_max"])

    # ---------------- Figure 2 and the booms and busts: the pk5 trend (Mar 2015-Feb 2020), October 2026
    rel, agg = T.pk5(NOW)
    N["total_private_gap_now"] = r(agg)
    fig2 = [("All 55 heavily AI exposed", "all55", T.GPT55), ("The other 46 (all but computer and software)", "rest46", T.REST)]
    for lab, key in (("Publishing and media", "publishing"), ("Computer and software", "computer"), ("Office support and call centers", "office"),
                     ("Insurance", "insurance"), ("Banking, credit and investment", "banking"), ("Accounting, tax and payroll", "accounting")):
        fig2.append((lab, key, list(sec.index[sec == lab])))
    rows = []
    for lab, key, mem in fig2:
        v = T.group_avg(rel, mem, W)
        N[f"fig2_{key}"] = r(v)
        rows.append({"bar": lab, "industries": len(mem), "jobs_thousands": round(float(W[mem].sum()), 1), "percent_vs_trend": round(v, 4)})
    pd.DataFrame(rows).to_csv(out / "figure2_sectors.csv", index=False)
    other = list(sec.index[sec == "Other"])
    N["fig2_n_not_shown"] = len(other)
    N["fig2_not_shown_jobs_millions"] = r(W[other].sum() / 1000)
    N["fig2_n_below_publishing_computer_office_insurance"] = sum(N[f"fig2_{k}"] < 0 for k in ("publishing", "computer", "office", "insurance"))
    N["fig2_n_above_banking_accounting"] = sum(N[f"fig2_{k}"] > 0 for k in ("banking", "accounting"))

    N["booms_now"] = int((rel >= 25).sum())
    N["busts_now"] = int((rel <= -25).sum())
    N["booms_now_exposed"] = int((rel[T.GPT55] >= 25).sum())
    N["busts_now_exposed"] = int((rel[T.GPT55] <= -25).sum())
    for c, key in (("32329140", "breweries"), ("42441210", "rv_dealers"), ("20238130", "framing"), ("70713290", "other_gambling"),
                   ("42459120", "hobby_toy_game"), ("65621330", "mental_health")):
        N[f"gap_{key}"] = r(rel[c])
    busts, booms = rel.nsmallest(10), rel.nlargest(10)
    for i, (c, v) in enumerate(busts.items(), 1):
        N[f"fig5_bust{i:02d}"] = r(v)
        N[f"fig5_bust{i:02d}_label"] = SHORT.get(c, NM[c]) + (" *" if c in T.GPT55 else "")
    for i, (c, v) in enumerate(booms.items(), 1):
        N[f"fig5_boom{i:02d}"] = r(v)
        N[f"fig5_boom{i:02d}_label"] = SHORT.get(c, NM[c]) + (" *" if c in T.GPT55 else "")
    N["fig5_busts_exposed"] = sum(c in T.GPT55 for c in busts.index)
    N["fig5_booms_exposed"] = sum(c in T.GPT55 for c in booms.index)
    pd.DataFrame({"industry_code": rel.index, "industry": NM[rel.index].values, "naics": T.IND.naics_code[rel.index].values,
                  "heavily_ai_exposed": [c in T.GPT55 for c in rel.index], "jobs_thousands": W[rel.index].round(1).values,
                  "percent_vs_trend": rel.round(4).values}).sort_values("percent_vs_trend").to_csv(out / "industries_vs_trend_oct2026.csv", index=False)

    # ---------------- Table 1
    t1 = []
    for lab, d in (("Nov 2007", "2007-11-01"), ("Aug 2014", "2014-08-01"), ("Oct 2026", "2026-10-01")):
        rr, _ = T.pk5(d)
        key = pd.Timestamp(d).strftime("%Y%m")
        vals = {"booms": int((rr >= 25).sum()), "busts": int((rr <= -25).sum()),
                "booms_exposed": int((rr[[c for c in T.GPT55 if c in rr.index]] >= 25).sum()),
                "busts_exposed": int((rr[[c for c in T.GPT55 if c in rr.index]] <= -25).sum())}
        for k, v in vals.items():
            N[f"t1_{key}_{k}"] = v
        N[f"t1_{key}_months_after_peak"] = T.POS[pd.Timestamp(d)] - T.POS[T.anchor(pd.Timestamp(d))]
        N[f"t1_{key}_industries"] = len(rr)
        t1.append({"date": lab, "peak": ym(T.anchor(pd.Timestamp(d))), **vals})

    # rolling trend (Figure 6), and the older classification scaled to it
    A, _ = T.rolling_matrix()
    sicA, ratio, n_ovl, o0, o1 = older.scaled_rolling(A)
    N["sic_overlap_first_year"], N["sic_overlap_last_year"] = o0.year, o1.year
    sc = older.cycle_counts(ratio)
    for d, key in (("1988-03-01", "198803"), ("1997-03-01", "199703")):
        N[f"t1_{key}_booms"], N[f"t1_{key}_busts"] = sc[d]["booms"], sc[d]["busts"]
        N[f"t1_{key}_months_after_peak"] = sc[d]["months_after_peak"]
        N[f"t1_{key}_industries"] = sc[d]["n"]
        t1.insert(len(t1) - 3, {"date": pd.Timestamp(d).strftime("%b %Y"), "peak": {"198803": "1981-07", "199703": "1990-07"}[key],
                                "booms": f"{sc[d]['booms']}*", "busts": f"{sc[d]['busts']}*", "booms_exposed": "N.A.", "busts_exposed": "N.A."})
    pd.DataFrame(t1).to_csv(out / "table1_booms_busts.csv", index=False)
    N["t1_1988_more_booms_and_busts"] = int(N["t1_198803_booms"] > N["booms_now"] and N["t1_198803_busts"] > N["busts_now"])
    N["t1_1997_more_booms_fewer_busts"] = int(N["t1_199703_booms"] > N["booms_now"] and N["t1_199703_busts"] < N["busts_now"])
    N["t1_exposed_busts_same_as_2014"] = int(N["t1_202610_busts_exposed"] == N["t1_201408_busts_exposed"])
    N["t1_exposed_busts_minus_2007"] = N["t1_202610_busts_exposed"] - N["t1_200711_busts_exposed"]

    booms_r, busts_r = (A >= 25).sum(1), (A <= -25).sum(1)
    pd.DataFrame({"booms": booms_r, "busts": busts_r, "industries": A.notna().sum(1)}).to_csv(out / "figure6_rolling_naics.csv")
    sicA[["above", "below", "above_share_sic", "below_share_sic"]].rename(columns={"above": "booms_scaled_to_546", "below": "busts_scaled_to_546"}) \
        .to_csv(out / "figure6_rolling_sic_scaled.csv", float_format="%.4f")
    N["rolling_booms_now"], N["rolling_busts_now"] = int(booms_r.iloc[-1]), int(busts_r.iloc[-1])
    assert booms_r.index[-1] == NOW
    allb = pd.concat([sicA["above"], booms_r.loc[booms_r.index > sicA.index.max()]])     # 1983-2003 scaled SIC, then NAICS
    as_few = allb.iloc[:-1][allb.iloc[:-1] <= booms_r.iloc[-1]]
    N["rolling_booms_first_date"] = ym(allb.index[0])
    N["rolling_first_year"] = int(allb.index[0].year)
    N["months_end_of_2019_to_now"] = T.POS[NOW] - T.POS[pd.Timestamp("2019-12-01")]
    N["rolling_naics_first_year"] = int(booms_r.index[0].year)
    N["rolling_sic_last_year"] = int(sicA.index[-1].year)
    N["n_sic_industries"] = len(F["sic_codes"])
    N["rolling_booms_as_few_outside_2026"] = int((as_few.index.year != 2026).sum())
    N["rolling_booms_as_few_in_2026"] = int((as_few.index.year == 2026).sum())
    nb = busts_r.iloc[:-1]
    N["rolling_busts_naics_first_date"] = ym(nb.index[0])
    few = nb[nb <= busts_r.iloc[-1]]
    N["rolling_busts_naics_as_few_outside_2026"] = int((few.index.year != 2026).sum())
    N["rolling_busts_naics_as_few_in_2026"] = int((few.index.year == 2026).sum())
    sb = sicA["below"]
    low = sb[sb <= busts_r.iloc[-1]]
    N["rolling_busts_sic_as_few_months"] = len(low)
    N["rolling_busts_sic_as_few_outside_1990s"] = int(((low.index.year < 1990) | (low.index.year > 1999)).sum())

    # ---------------- dispersion (Figure 4)
    nai, sic, k = older.dispersion(T.NSA[T.LEAF])
    pd.concat([sic.rename("sic_scaled"), nai.rename("naics546")], axis=1).to_csv(out / "figure4_dispersion.csv", float_format="%.4f")
    N["disp_now"] = r(nai.loc[NOW])
    N["disp_now_month"] = ym(nai.index[-1])
    N["disp_first_year"] = int(sic.index[0].year)
    spliced = pd.concat([sic.loc[:"1990-12-01"], nai])
    N["disp_months_as_low_before_now"] = int((spliced.iloc[:-1] <= nai.loc[NOW]).sum() + (sic <= nai.loc[NOW]).sum())
    N["disp_sic_max"], N["disp_sic_max_month"] = r(sic.max()), ym(sic.idxmax())
    N["disp_naics_max"], N["disp_naics_max_month"] = r(nai.max()), ym(nai.idxmax())
    g12 = 100 * (T.NSA[T.LEAF].loc[NOW] / T.NSA[T.LEAF].loc[NOW - pd.DateOffset(months=12)] - 1)
    N["growth12_max"], N["growth12_min"] = r(g12.max()), r(g12.min())
    N["growth12_max_is_hobby_toy_game"] = int("hobby, toy, and game" in NM[g12.idxmax()].lower())
    N["growth12_min_is_scenic_sightseeing"] = int("scenic and sightseeing transportation" in NM[g12.idxmin()].lower())
    # sectors: education and health growing, information and finance shrinking; health usually grows faster
    ss = T.NSA[frozen.SUPERSECTORS + [T.AGG]]
    gss = 100 * (ss / ss.shift(12) - 1)
    for c, key in (("65000000", "educ_health"), ("65620000", "health"), ("50000000", "information"), ("55000000", "finance"), (T.AGG, "total_private")):
        N[f"growth12_{key}"] = r(gss.loc[NOW, c])
    diff = (gss["65000000"] - gss[T.AGG]).loc["1973-01-01":NOW].dropna()          # education and health, from 1973
    N["educ_health_faster_share_of_months_since_1973"] = r(100 * (diff > 0).mean())
    N["educ_health_minus_total_now"] = r(diff.iloc[-1])
    N["educ_health_minus_total_median_since_1973"] = r(diff.median())
    N["educ_health_minus_total_pct_of_months_as_low"] = r(100 * (diff <= diff.iloc[-1]).mean())
    dh = (gss["65620000"] - gss[T.AGG]).loc["1991-01-01":NOW].dropna()            # health care and social assistance, from 1991
    N["health_faster_share_of_months_since_1991"] = r(100 * (dh > 0).mean())
    N["health_minus_total_now"] = r(dh.iloc[-1])
    N["health_minus_total_median_since_1991"] = r(dh.median())
    N["health_minus_total_pct_of_months_as_low"] = r(100 * (dh <= dh.iloc[-1]).mean())

    # ---------------- unemployment (Figure 3)
    u = F["unrate"].dropna()
    runs, cur = [], None
    for d, v in u.items():                          # the missing October 2025 is skipped, not counted
        if v <= 4.5:
            cur = [d, d, 0] if cur is None else cur
            cur[1], cur[2] = d, cur[2] + 1
        elif cur:
            runs.append(cur); cur = None
    if cur:
        runs.append(cur)
    now_run = runs[-1]
    N["unemp_run_months"] = now_run[2]
    N["unemp_run_start"] = ym(now_run[0])
    N["unemp_runs_as_long_since_1948"] = sum(x[2] >= now_run[2] for x in runs[:-1])
    prev = max(runs[:-1], key=lambda x: x[2])
    N["unemp_previous_longest_run"], N["unemp_previous_longest_start"] = prev[2], ym(prev[0])
    full = u.reindex(pd.date_range(u.index[0], u.index[-1], freq="MS"))
    m60 = full.interpolate().rolling(60).mean()
    N["unemp_avg_5y"] = r(m60.iloc[-1])
    N["unemp_avg_5y_missing_left_out"] = r(full.iloc[-60:].mean())
    N["unemp_avg_last_60_reported"] = r(u.iloc[-60:].mean())
    lower = m60.iloc[:-1][m60.iloc[:-1] < m60.iloc[-1]]
    yrs = sorted(set(lower.index.year))
    N["unemp_avg_5y_lower_window_end_years"] = ",".join(map(str, yrs))
    N["unemp_avg_5y_lower_only_early50s_late60s"] = int(all(1952 <= y <= 1957 or 1966 <= y <= 1971 for y in yrs) and len(yrs) > 0)
    N["unemp_now"] = r(u.iloc[-1], 1)
    N["unemp_now_month"] = ym(u.index[-1])
    N["unemp_change_12m"] = r(u.iloc[-1] - u.loc[u.index[-1] - pd.DateOffset(months=12)])
    N["unemp_nov2025"] = r(u.loc[u.index[-1] - pd.DateOffset(months=12)], 1)
    last12 = u.loc[u.index[-1] - pd.DateOffset(months=12):]
    N["unemp_slope_12m_per_year"] = r(12 * np.polyfit(np.arange(len(last12)), last12.values, 1)[0])
    N["unemp_oct2025_missing"] = int(pd.Timestamp("2025-10-01") not in u.index)
    full.loc["2019-01-01":].to_frame("unemployment_rate").to_csv(out / "figure3_unemployment.csv")
    N["last_month_in_data"] = ym(max(T.NSA.index.max(), u.index.max()))

    # ---------------- within sectors: more vs less exposed (within_sector.py)
    import within
    N.update(within.numbers(lag=T.POS[NOW] - T.POS[NOV22]))

    return N, {"fig1": fig1, "rel": rel, "busts": busts, "booms": booms, "A": A, "sicA": sicA, "nai": nai, "sic": sic,
               "fig2": rows, "t1": t1, "unrate": full, "short": SHORT}
