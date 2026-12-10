# Replication package: “AI and Jobs So Far: A Narrow Shock”

This package reproduces every computed number, the table and every figure in “AI and Jobs So Far: A Narrow Shock,” an Occasional Post by Jason Furman on Econvitals (December 10, 2026). It starts from frozen extracts of Bureau of Labor Statistics (BLS) data and ends by checking each rebuilt number against the post.

**On econvitals.org:** [“AI and Jobs So Far”](https://econvitals.org/posts/2026-12-10-ai-and-jobs-so-far/). Readers can explore the same industry gaps, with other trends and cutoffs, in the Industries view of the [AI Monitor](https://econvitals.org/tools/ai-monitor/?p=jobs). The dispersion measure here (542 detailed industries) is finer than the Econvitals Employment Dispersion Index on the Labor page (about 90 industry groups; [`measures/employment-dispersion`](https://github.com/econvitals/replication/tree/main/measures/employment-dispersion)).

**How close.** Exact. `python run_all.py` rebuilds every number from the frozen inputs in about 10 seconds and ends `verify: 200 PASS, 0 FAIL out of 200 checked numbers and statements from the post`. Eight statements are facts from elsewhere and are listed, not checked.

**Keys and network.** None. Nothing here uses the network.

## What the post does

The post makes three points about AI and jobs to date, all from BLS data through October 2026 (the detailed industries) and November 2026 (the unemployment rate):

1. **Gross job losses in AI-exposed industries are mounting, mostly in computers and software.** Employment in each of 542 detailed private industries is compared with its trend, and groups of AI-exposed industries are averaged (Figures 1 and 2).
2. **Net job creation remains healthy.** The unemployment rate has been at or below 4.5 percent for 61 straight months (Figure 3).
3. **Reallocation across industries is unusually low.** Three measures: the dispersion of 12-month growth across industries, the lowest since the data begin in 1973 (Figure 4); the number of industries far above or below trend, against the same point in five business cycles (Figure 5 and Table 1); and the same counts against a rolling trend back to 1983 (Figure 6).

## The method in plain words

* **The industries.** The 542 most detailed private industries in the BLS Current Employment Statistics (CES): an industry counts if it has a clean NAICS code that no other published industry refines (this drops BLS’s residential and nonresidential splits and its alternative aggregates). Four BLS series whose labels list several NAICS codes (motor vehicles and parts, 3361,2,3; manufactured home dealers and all other miscellaneous retailers, 45993,9; repossession, court reporting, stenotype and other business support services and credit bureaus, 56145,9; private language schools and all other private schools, 61163,9) are also dropped, because their pieces are on the list too, so the industries do not overlap and no job counts twice. Together they hold 98 percent of private jobs.
* **The trend.** For each industry, a regression of the logarithm of its employment (not seasonally adjusted) on a straight line and eleven month dummies, fit to the five years from March 2015 to February 2020, then projected forward. The gap is the average over three months (August–October 2026 for “today”).
* **Relative to total private.** Each industry’s gap is measured against the same calculation for total private employment, which is 6.6 percent below its own trend: relative gap = (1 + gap) / (1 + total private gap) − 1.
* **Groups.** A group’s gap is the employment-weighted average of its industries’ gaps, taken in logarithms and turned back to percent; the weights are each industry’s average employment over the 12 months to October 2026.
* **Exposure.** Two published measures, attached to each industry: the GPT measure of Eloundou, Manning, Mishkin and Rock (2023), averaged over each industry’s occupations with BLS staffing patterns, and the language-modeling AI industry exposure of Felten, Raj and Seamans (2023). “Heavily AI exposed” is the top 10 percent on each (55 industries on the GPT measure, 58 on Felten’s because of ties). The extremely exposed are the top 5 on the GPT measure; the computers-and-software 9 are the heavily exposed industries in NAICS 5132, 5415, 518, 51929 and 3341; Goldman Sachs’s 14 are every detailed industry in NAICS 56142, 5132, 54161 and 5418.
* **Booms and busts.** At least 25 percent above or below trend, relative to total private. Table 1 compares October 2026 with the same point, 80 months after the business-cycle peak, in earlier cycles, each with a trend fit to the five years before its peak. Figure 6 uses a rolling trend, fit to the five years ending 81 months before each date.
* **The older industries.** Before 1990 the detailed CES industries exist only in BLS’s discontinued classification based on the Standard Industrial Classification (SIC). The 277 private SIC industries with data from 1972 extend Figure 4 (scaled to match the 546-industry series over 1991–2002), Figure 6 (counts scaled to the 546 using the two classifications’ overlap, September 2001–March 2003) and the 1988 and 1997 rows of Table 1 (scaled the same way).
* **Dispersion.** The employment-weighted standard deviation of 12-month log growth across industries, with weights from 12 months earlier.

## What is in the package

```
run_all.py                 rebuilds everything, writes output/, then runs verify.py
verify.py                  checks every rebuilt number against expected.csv
expected.csv               every number and checkable statement in the post, typed from the post, with the sentence,
                           table cell or chart label it comes from
make_zip.py                writes a clean zip of the package (what git archive makes of a commit)
requirements.txt           exact package versions (Python 3.14)
code/frozen.py             reads data/ and applies the industry rules (542 NAICS leaves, 277 SIC industries)
code/trend.py              the trend gaps, the exposure groups, the cycle-anchored and rolling trends
code/older.py              the older (SIC) industries: rolling counts, the 1988 and 1997 cycle counts, dispersion
code/within.py             more versus less exposed industries within the same sector
code/post_numbers.py       every number in the post, in one place
code/figures.py            Figures 1-6 and Table 1
data/                      frozen inputs; data/SOURCES.md documents each
refresh/                   optional: how data/ was cut from the BLS files and how the exposure scores were built
                           (never run by run_all.py; they need the original downloads)
output/                    written by run_all.py
```

The code is a port of the analysis behind the post, unchanged in method; the only changes are mechanical (reading the compact files in `data/` instead of the BLS flat files, and collecting every number in `post_numbers.py`).

## How to run it

Python 3.11 or later with pandas, NumPy and matplotlib (tested with Python 3.14.8 and the versions in `requirements.txt`, on macOS).

```
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

`run_all.py` writes `output/numbers.json` (every rebuilt number), the data behind each figure (`figure1_groups_vs_trend.csv`, `figure2_sectors.csv`, `figure3_unemployment.csv`, `figure4_dispersion.csv`, `figure6_rolling_naics.csv`, `figure6_rolling_sic_scaled.csv`, `table1_booms_busts.csv`), every industry’s gap today (`industries_vs_trend_oct2026.csv`), the PNGs `figure1.png` to `figure6.png` and `table1.png`, and `verify_report.csv`. The PNGs reproduce the numbers, not the house look.

## How the checks work

`expected.csv` has one row for every number in the text, every printed label in Figures 2–6, every cell of Table 1, the counts in Figure 1’s legend and the figures’ captions, and, for Figure 1, which has no printed labels, the end points and ChatGPT-line values read off the chart (with a reading tolerance of 1.5 points). A number passes when it rounds to the printed value. Qualitative statements (“the lowest on record,” “fewer booms today than at any point since at least 1983 apart from a few months earlier this year,” “the longest period since at least 1948”) are turned into computed tests, each spelled out in the row’s `note`.

Two numbers rest on a choice the post does not spell out:

* **“Over the last five years the unemployment rate has averaged 3.9 percent.”** The household survey was not conducted in October 2025 (the government shutdown), so the five years December 2021–November 2026 have 59 monthly readings. The last 60 reported months average 3.947, which is what `verify.py` checks; leaving October 2025 out of the 60 calendar months gives 3.944, and filling it as the average of September and November 2025 gives 3.9525. Under every version the only lower five-year averages end in 1955–56 and 1969–70.
* **“RV dealers and framing contractors are a third or more below trend.”** Framing contractors are 33.0 percent below trend, a hair under one-third; the check reads “a third” at the post’s precision (at least 32.5 percent).

## What is not rebuilt here

* Facts from elsewhere, listed in `expected.csv` as `cited`: the release date of ChatGPT; the definitions behind the Eloundou, Manning, Mishkin and Rock measure and Felten, Raj and Seamans’s (including its 2023 version); the low breakeven pace of job growth; recession expectations in 2022–23; consumer surveys in 2025; the age of agentic AI.
* The exposure scores are frozen in `data/exposure.csv`. `refresh/exposure.py` rebuilds them exactly from the published files (about 33 MB to download, listed in the script).
