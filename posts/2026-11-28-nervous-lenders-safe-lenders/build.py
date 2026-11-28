#!/usr/bin/env python3
"""build.py: every computed number, figure and table in the post, from the frozen files in data/ (and, where a number
rests on licensed data, from licensed/ if you supply it). Writes output/numbers.json, output/skipped.json,
output/table_1.csv, output/table_3.csv, output/figure_1.png, output/figure_2.png, output/figure_3.png."""
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

ROOT = Path(__file__).resolve().parent
D, L, OUT = ROOT / "data", ROOT / "licensed", ROOT / "output"
OUT.mkdir(exist_ok=True)
N, SKIP = {}, {}

# ---------------------------------------------------------------- inputs
S = pd.read_csv(D / "series.csv")
def series(k):
    s = S[S.series == k]
    return pd.Series(s.value.values, index=s.period.values).astype(float)
def at(k, period):
    return float(series(k)[period])
def worst(k, lo=True, years=("2007", "2008", "2009", "2010")):
    s = series(k); s = s[[str(i)[:4] in years for i in s.index]]
    return (s.idxmin(), float(s.min())) if lo else (s.idxmax(), float(s.max()))
def latest(k):
    s = series(k); return s.index[-1], float(s.iloc[-1])

F = {(r["company"], r["item"]): float(r["value"]) for r in csv.DictReader(open(D / "filings.csv", encoding="utf-8"))}
Z = pd.read_csv(D / "z1_credit.csv", parse_dates=["date"]).set_index("date")
AI = json.load(open(D / "ai_capex_ocf.json"))

# ---------------------------------------------------------------- Table 1 (mid-2007 | worst of 2007–10 | now)
T1 = []
def row(label, k, mid, lo, dec, now_override=None):
    m = at(k, mid)
    wp, wv = worst(k, lo=lo)
    lp, lv = latest(k) if now_override is None else now_override
    T1.append([label, round(m, dec), round(wv, dec), wp, round(lv, dec), lp])
    return m, wv, lv
key = {}
key["hh_debt"] = row("Household debt, percent of GDP", "hh_debt_gdp", "2007Q2", False, 0)
key["hh_dsr"] = row("Household debt payments, percent of disposable income", "hh_dsr", "2007Q2", False, 1)
key["hh_delinq"] = row("Household debt 90 or more days delinquent, percent", "hh_delinq", "2007Q2", False, 1)
key["cet1"] = row("Large banks’ common equity capital (now: the stress test)", "nyfed_cet1_big", "2007Q2", True, 1,
                  now_override=("2026 stress test", F[("Federal Reserve stress test", "common equity tier 1 ratio at start (32 banks)")]))
key["lev_assets"] = row("Bank capital, percent of assets", "bank_capital_leverage", "2007Q2", True, 1)
key["problem"] = row("Banks on the FDIC’s problem list, percent of banks", "problem_banks_pct", "2007Q2", False, 1)
key["uninsured"] = row("Uninsured deposits, percent of domestic deposits", "uninsured_deposits_share", "2007Q2", False, 0)
ur = series("bank_unrealized_pct_tier1")
key["unreal"] = (-at("bank_unrealized_pct_tier1", "2007Q2"), -worst("bank_unrealized_pct_tier1", lo=True)[1], -float(ur.iloc[-1]))
T1.append(["Banks’ unrealized losses on securities, percent of tier 1 capital", round(key["unreal"][0]), round(key["unreal"][1]),
           worst("bank_unrealized_pct_tier1", lo=True)[0], round(key["unreal"][2]), ur.index[-1]])
key["dealers"] = row("Securities dealers’ leverage, assets per dollar of equity", "bd_leverage", "2007Q2", False, 0)
T1.append(["Business development companies, assets per dollar of equity", "", "", "", round(latest("bdc_leverage_assets")[1], 1), latest("bdc_leverage_assets")[0]])
key["bizdebt"] = row("Business debt, percent of GDP", "biz_debt_gdp", "2007Q2", False, 0)
key["cover"] = row("Corporate interest coverage, times", "nfc_interest_coverage", "2007Q2", True, 1)
key["gz"] = row("Corporate bond spread, percentage points", "gz_spread", "2007-06", False, 1)
key["mktcap"] = (at("mktcap_gdp", "2007Q2"), None, latest("mktcap_gdp")[1])
T1.append(["Value of U.S. stocks, percent of GDP", round(key["mktcap"][0]), "", "", round(key["mktcap"][2]), latest("mktcap_gdp")[0]])
key["margin"] = (at("margin_debt_gdp", "2007Q2"), None, latest("margin_debt_gdp")[1])
T1.append(["Margin debt, percent of GDP", round(key["margin"][0], 1), "", "", round(key["margin"][2], 1), latest("margin_debt_gdp")[0]])
with open(OUT / "table_1.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["row", "mid_2007", "worst_2007_10", "worst_period", "now", "now_period"]); w.writerows(T1)
names = {"hh_debt": "hh_debt_gdp", "hh_dsr": "hh_dsr", "hh_delinq": "hh_delinq", "cet1": "cet1", "lev_assets": "bank_cap_assets",
         "problem": "problem_banks", "uninsured": "uninsured_deposits", "unreal": "unrealized_losses", "dealers": "dealer_leverage",
         "bizdebt": "business_debt_gdp", "cover": "interest_coverage", "gz": "gz_spread", "mktcap": "stocks_gdp", "margin": "margin_debt_gdp"}
for k, (m, wv, nv) in key.items():
    N[f"t1_{names[k]}_mid2007"] = m
    if wv is not None: N[f"t1_{names[k]}_worst"] = wv
    N[f"t1_{names[k]}_now"] = nv
N["t1_stress_min"] = F[("Federal Reserve stress test", "common equity tier 1 ratio at its minimum in the severe scenario")]
N["t1_bdc_assets_per_equity"] = latest("bdc_leverage_assets")[1]

# ---------------------------------------------------------------- text numbers
cal = AI["calendar"]
N["capex_ocf_2024_pct"] = 100 * cal["2024"]["capex"] / cal["2024"]["ocf"]
N["capex_ocf_last4q_pct"] = 100 * AI["latest_4q"]["capex_4q"] / AI["latest_4q"]["ocf_4q"]
N["hh_debt_peak_2008"] = worst("hh_debt_gdp", lo=False)[1]
N["hh_debt_now"] = latest("hh_debt_gdp")[1]
N["hh_dsr_peak"] = worst("hh_dsr", lo=False)[1]
N["hh_dsr_now"] = latest("hh_dsr")[1]
N["bdc_debt_per_equity"] = latest("bdc_leverage")[1]
gz = series("gz_spread")
gz.index = pd.to_datetime(gz.index + "-01")
N["gz_now"] = float(gz.iloc[-1])
N["gz_avg_2004_mid2007"] = float(gz["2004-01":"2007-06"].mean())
N["gz_percentile_since_1973"] = 100 * float((gz < gz.iloc[-1]).mean())
N["gz_two_years_earlier"] = float(gz[gz.index[-1] - pd.DateOffset(years=2)])
N["gz_three_years_earlier"] = float(gz[gz.index[-1] - pd.DateOffset(years=3)])
N["gz_nov2008"] = float(gz["2008-11-01"])
pcb = (Z.pc_nfc + Z.pc_nnb) / 1e6
N["pc_business_2019_tn"] = float(pcb["2019-10-01"])
N["pc_business_2019_share"] = 100 * float((Z.pc_nfc + Z.pc_nnb)["2019-10-01"] / Z.nfb_debt["2019-10-01"])
N["pc_business_now_tn"] = float(pcb.iloc[-1])
N["pc_business_now_share"] = 100 * float((Z.pc_nfc + Z.pc_nnb).iloc[-1] / Z.nfb_debt.iloc[-1])
N["pc_business_2012_share"] = 100 * float((Z.pc_nfc + Z.pc_nnb)["2012-10-01"] / Z.nfb_debt["2012-10-01"])
N["bank_loans_business_now_tn"] = float(Z.nfb_bank_loans.iloc[-1] / 1e6)
N["bank_loans_business_now_share"] = 100 * float(Z.nfb_bank_loans.iloc[-1] / Z.nfb_debt.iloc[-1])
N["pc_to_bank_ratio"] = N["pc_business_now_tn"] / N["bank_loans_business_now_tn"]
N["bank_loans_to_nonbanks_tn"] = latest("h8_nonbank_dom")[1] / 1000
N["lehman_assets_bn"] = F[("Lehman Brothers", "total assets")]
N["lehman_equity_bn"] = F[("Lehman Brothers", "total stockholders' equity")]
N["lehman_leverage"] = N["lehman_assets_bn"] / N["lehman_equity_bn"]
nv = lambda i: F[("Nvidia", i)]
N["nvda_stakes_bn"] = nv("marketable equity securities") + nv("publicly traded equity under lock-up carried in other assets") + nv("non-marketable equity securities")
N["nvda_commitments_bn"] = nv("equity investment commitments")
N["nvda_guarantees_bn"] = nv("guarantee: SB Energy (OpenAI-tenant) credit support") + nv("guarantee: land and power and shell for neoclouds") + nv("guarantee: power and systems credit support")
N["nvda_openai_guarantee_bn"] = nv("guarantee: SB Energy (OpenAI-tenant) credit support")
N["nvda_neocloud_bn"] = nv("neocloud capacity agreements")
N["nvda_cloud_bn"] = nv("cloud service agreements")
N["nvda_fcf_4q_bn"] = nv("free cash flow first nine months of fiscal 2027") + nv("free cash flow fourth quarter of fiscal 2026")
N["nvda_cash_bn"] = nv("cash and marketable debt securities")
N["nvda_debt_bn"] = nv("long-term debt")
N["nvda_exposure_total_bn"] = N["nvda_stakes_bn"] + N["nvda_commitments_bn"] + N["nvda_guarantees_bn"] + N["nvda_neocloud_bn"] + N["nvda_cloud_bn"]
for co, a, e_, l_ in (("lehman", ("Lehman Brothers", "total assets"), ("Lehman Brothers", "total stockholders' equity"), ("Lehman Brothers", "long-term borrowings")),
                      ("nvda", ("Nvidia", "total assets"), ("Nvidia", "shareholders' equity"), ("Nvidia", "balance-sheet long-term debt"))):
    N[f"fig4_{co}_equity_pct"] = 100 * F[e_] / F[a]; N[f"fig4_{co}_ltdebt_pct"] = 100 * F[l_] / F[a]
    N[f"fig4_{co}_other_pct"] = 100 - N[f"fig4_{co}_equity_pct"] - N[f"fig4_{co}_ltdebt_pct"]; N[f"fig4_{co}_assets_per_equity"] = F[a] / F[e_]
with open(OUT / "table_3.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["row", "billions"])
    for k in ["nvda_stakes_bn", "nvda_commitments_bn", "nvda_guarantees_bn", "nvda_openai_guarantee_bn", "nvda_neocloud_bn", "nvda_cloud_bn",
              "nvda_fcf_4q_bn", "nvda_cash_bn", "nvda_debt_bn"]:
        w.writerow([k, round(N[k], 1)])

# ---------------------------------------------------------------- licensed: stock prices (Yahoo Finance) and ICE BofA spreads
def licensed(name, metrics):
    if (L / name).exists():
        return True
    for m in metrics: SKIP[m] = name
    return False
PRICE_M = ["owl_since_2024", "kkr_since_2024", "bx_since_2024", "apo_since_2024", "ares_since_2024", "spx_since_2024", "bizd_since_2024",
           "nvda_market_value_tn", "nvda_exposure_share_of_value"]
if licensed("yahoo_prices.csv", PRICE_M):
    P = pd.read_csv(L / "yahoo_prices.csv", index_col=0, parse_dates=True)
    base = P.loc[:"2024-12-31"].iloc[-1]; last = P.loc[:"2026-11-27"].iloc[-1]
    for t, m in [("OWL", "owl"), ("KKR", "kkr"), ("BX", "bx"), ("APO", "apo"), ("ARES", "ares"), ("^SP500TR", "spx"), ("BIZD", "bizd")]:
        N[f"{m}_since_2024"] = 100 * (last[t] / base[t] - 1)
    N["nvda_market_value_tn"] = last["NVDA"] * nv("basic weighted average shares fiscal Q3 2027") / 1000
    N["nvda_exposure_share_of_value"] = N["nvda_exposure_total_bn"] / (N["nvda_market_value_tn"] * 1000)
ICE_M = ["hy_now", "hy_oct6", "hy_two_years_earlier", "hy_three_years_earlier", "hy_peak_apr2025", "ig_now", "ig_two_years_earlier"]
if licensed("ice_hy_oas.csv", ICE_M) and licensed("ice_ig_oas.csv", ICE_M):
    HY = pd.read_csv(L / "ice_hy_oas.csv", parse_dates=["date"]).set_index("date").value
    IG = pd.read_csv(L / "ice_ig_oas.csv", parse_dates=["date"]).set_index("date").value
    N["hy_now"] = float(HY.asof(pd.Timestamp("2026-11-26"))); N["hy_oct6"] = float(HY.asof(pd.Timestamp("2026-10-06")))
    N["hy_two_years_earlier"] = float(HY.asof(pd.Timestamp("2024-11-26"))); N["hy_three_years_earlier"] = float(HY.asof(pd.Timestamp("2023-11-28")))
    N["hy_peak_apr2025"] = float(HY["2025-04"].max())
    N["ig_now"] = float(IG.asof(pd.Timestamp("2026-11-26"))); N["ig_two_years_earlier"] = float(IG.asof(pd.Timestamp("2024-11-26")))

# ---------------------------------------------------------------- figures (plain matplotlib; the post's are the same data in the house style)
def fig_base(title, units):
    fig, ax = plt.subplots(figsize=(7.2, 4.5)); fig.suptitle(title, fontweight="bold"); ax.set_title(units, loc="left", fontsize=9)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    return fig, ax
fig, ax = fig_base("Figure 1 (left panel). Corporate bond spread", "Percentage points, monthly, since 1973")
ax.plot(gz.index, gz.values); fig.savefig(OUT / "figure_1.png", dpi=150); plt.close(fig)
if "hy_now" in N:
    fig, ax = fig_base("Figure 1 (right panel). High-yield and investment-grade spreads", "Percentage points, daily, last three years")
    ax.plot(HY.index, HY.values, label="High-yield"); ax.plot(IG.index, IG.values, label="Investment-grade"); ax.legend(frameon=False)
    fig.savefig(OUT / "figure_1_right.png", dpi=150); plt.close(fig)
fig, ax = fig_base("Figure 2. Private credit and bank loans as a share of business debt", "Percent of the debt of U.S. nonfinancial businesses")
z = Z[Z.index >= "2012-10-01"]
ax.plot(z.index, 100 * (z.pc_nfc + z.pc_nnb) / z.nfb_debt, label="Private credit")
ax.plot(z.index, 100 * z.nfb_bank_loans / z.nfb_debt, label="Loans from banks"); ax.legend(frameon=False)
fig.savefig(OUT / "figure_2.png", dpi=150); plt.close(fig)
N["fig2_bank_share_label"] = N["bank_loans_business_now_share"]; N["fig2_pc_share_label"] = N["pc_business_now_share"]
if "owl_since_2024" in N:
    fig, ax = fig_base("Figure 3. Stock prices of listed private credit managers", "Index, December 31, 2024 = 100")
    idx = 100 * P.loc["2024-12-31":"2026-11-27"] / base
    for t in ["^SP500TR", "BIZD", "ARES", "APO", "BX", "KKR", "OWL"]:
        ax.plot(idx.index, idx[t], label=t)
    ax.legend(frameon=False, fontsize=8); fig.savefig(OUT / "figure_3.png", dpi=150); plt.close(fig)

json.dump(N, open(OUT / "numbers.json", "w"), indent=1)
json.dump(SKIP, open(OUT / "skipped.json", "w"), indent=1)
print(f"build: {len(N)} numbers, {len(SKIP)} skipped for want of a licensed file")
