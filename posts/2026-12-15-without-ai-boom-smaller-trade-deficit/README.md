# Replication package: “Without AI Boom a Much Smaller Trade Deficit”

This package reproduces every number in “Without AI Boom a Much Smaller Trade Deficit,” an Occasional Post by Jason Furman on Econvitals (December 2026), and in the five-method summary behind its online appendix.

**On econvitals.org:** [“Without AI Boom a Much Smaller Trade Deficit”](https://econvitals.org/posts/2026-12-15-without-ai-boom-smaller-trade-deficit/), one of Jason’s Occasional Posts (December 15, 2026), and its [online appendix](https://econvitals.org/posts/2026-12-15-without-ai-boom-smaller-trade-deficit/appendix/), which reads the same `data/ranges.json`. It starts from frozen public data and frozen FRB/US model results and ends by checking each rebuilt number against the post.

**How close.** Exact. `python run_all.py` rebuilds the post’s numbers from the frozen inputs and ends `verify: 160 PASS, 0 FAIL` (every number in the text, footnote 2, Tables 1 and 2, and the labeled values in Figures 1, 3, 5 and 6).

**What is frozen and what is rebuilt.** The trade, saving and investment series are analysis-ready extracts built from BEA, Census, IMF and Fed data by the scripts in `pipeline/` (which need the author’s house chart library or network access and are included for reading, not run). The 40 FRB/US runs behind Table 2 are frozen model results: they were produced with the Federal Reserve Board’s FRB/US model by `pipeline/combo_runs.py` and `pipeline/wealth_runs.py`, using the data-center version of the model in the replication package for “The AI Boom’s Two Engines” (`posts/2026-11-09-ai-boom-two-engines/` in this repository), which is where to go to rerun the model itself. Everything else—the five methods, every combination behind the online appendix, Tables 1 and 2, and the figures’ numbers—is recomputed here.

**Keys.** None. Nothing here uses the network.

## What the post does

The trade deficit was 2.7 percent of GDP in January–September 2026, and the deficit in data-center goods (computers, computer accessories and parts, semiconductors and telecommunications equipment) was 2.1 percent, far above its 2015–19 average of 0.6 percent. The post asks what the deficit would have been without the AI boom, five ways:

1. **Static:** subtract the rise in the data-center goods deficit above a base period (five base periods × three definitions).
2. **Exports and imports:** start from the static case and let the dollar and U.S. income differ without the boom (elasticity arithmetic, `fx_bote.json`).
3. **Saving and investment:** data-center investment back to its 2015–19 share of GDP, part of it replaced by other investment, a household wealth effect of 1 or 3 cents per dollar of the AI stock gain, with or without an offsetting fall in business saving.
4. **Global:** the rise in East Asian and Mexican net exports of data-center goods (chips, processors and servers) since 2019, times the share assumed to land in the U.S. deficit.
5. **FRB/US:** one model (the buildout and the AI stock gain, 75 percent of the equipment imported) under five Fed assumptions, backward- and forward-looking expectations, the exchange rate modeled or held fixed, with the model’s own wealth effect and with three times the stock gain.

It then looks at gold and energy, which have narrowed the deficit outside data-center goods.

## What is in the package

```
run_all.py            one entry point: code/ranges.py, code/compute.py, verify.py
code/ranges.py        every combination of assumptions for the five methods → data/ranges.json (the online appendix reads the same file)
code/compute.py       every number in the post → out/facts.json
verify.py             checks out/facts.json against expected.csv
expected.csv          every number in the post, typed from the post, with the sentence it comes from
data/, raw/           frozen inputs; data/SOURCES.md documents each one
pipeline/             the scripts that built the frozen inputs and drew the figures (not run by run_all.py)
check.json            how this package is checked
```

## How to run it

Python 3.10 or later; standard library only.

```
python run_all.py
```

## Notes

- Trade figures are on the balance-of-payments basis, which counts nonmonetary gold; the national accounts do not (footnote 5 of the post).
- 2026 is January–September for U.S. trade, saving and investment, and January–August for the East Asian and Mexican trade balances.
- FRB/US is the Federal Reserve Board staff’s model. The simulations here were run by the author; they are not the Federal Reserve’s, and the Federal Reserve has not reviewed or endorsed them.
