# Replication package: “Nervous Lenders Are Safe Lenders”

This package reproduces the computed numbers, the tables and the figures in “Nervous Lenders Are Safe Lenders,” Part 4 of Jason Furman’s series *The AI Boom and Its Risks* on Econvitals (November 28, 2026). It starts from frozen data and ends by checking each rebuilt number against the post.

**On econvitals.org:** https://econvitals.org/posts/2026-11-28-nervous-lenders-safe-lenders/

**How close.** Exact. `python run_all.py` rebuilds every computed number in the post (text, Tables 1–3 and the labels on Figures 1–4) and ends with `verify.py`, which checks 115 numbers typed from the post. On November 28, 2026 it ended `115 PASS` with the licensed files and `88 PASS, 27 SKIPPED` without them.

**Partial: licensed data.** Stock prices (Figure 3, the managers’ declines in the text, Nvidia’s market value) and the ICE BofA high-yield and investment-grade spreads are licensed and not included; `licensed/README.md` describes each file and where it comes from. The default-insurance prices and bond yields in Table 2 are reported market data, cited rather than computed.

**Keys.** None. Nothing uses the network.

## What the post does
The post asks whether the financial system could turn a fall in AI-related asset prices into a 2008-style crisis. It compares conditions now with those before and during the 2008 crisis (Table 1), shows that lenders are charging high prices for the risk of the weakest AI borrowers while the broad credit market is calm (Table 2, Figure 1), sizes private credit against other business borrowing (Figure 2) and the fall in the stock prices of the firms that manage it (Figure 3), and sets Nvidia’s investments, commitments and guarantees against its cash flow and market value (Table 3).

## What is in the package
```
run_all.py          one entry point: build.py, then verify.py
build.py            every computed number (output/numbers.json), Tables 1 and 3 (output/table_*.csv) and the figures (plain matplotlib)
verify.py           checks every number in expected.csv against output/numbers.json
expected.csv        115 numbers typed from the post, each with the sentence, table cell or chart label it comes from
requirements.txt    exact package versions (Python 3.14)
data/               frozen inputs; data/SOURCES.md documents each one
licensed/README.md  the licensed inputs, described but not included
```

## How to run it
```
python3.14 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

## Definitions worth knowing
* **Mid-2007** in Table 1 is 2007 Q2 for quarterly series and June 2007 for monthly ones. **Worst of 2007–10** is the highest reading (the lowest for capital and interest coverage) from 2007 through 2010. **Now** is the latest reading in the frozen data.
* **Unrealized losses** are the FDIC’s unrealized gains or losses on securities, sign flipped.
* **Private credit as a share of business debt** is private credit loans to nonfinancial businesses (corporate plus noncorporate) over nonfinancial business debt; the Federal Reserve’s November 2026 Financial Stability Report uses the same measure.
* **The corporate bond spread’s percentile** is the share of months since January 1973 with a lower reading than the latest.
* **Nvidia’s stakes** are marketable equity securities plus public equity under lock-up carried in other assets plus non-marketable equity securities. **Exposure** adds the investment commitments, the maximum guarantees, the neocloud capacity agreements and the cloud service agreements.

Written by Claude at Jason Furman’s direction. Public domain (CC0), like the rest of this repository.
