# Replication package: U.S. imports of data-center goods, gross and value added

This package reproduces every number and every bar in the Chart of the Day of December 4, 2026, in the Econvitals Morning Note (Jason Furman), on where U.S. imports of data-center goods come from. It starts from frozen public data and ends by checking each rebuilt number against the published text and chart.

**On econvitals.org:** the [Morning Note of December 4, 2026](https://econvitals.org/briefings/morning-note/2026-12-04/).

**How close.** Exact. `python run_all.py` ends `verify: 28 PASS, 0 FAIL`.

**Keys.** None. Nothing here uses the network (the optional script in `refresh/` downloads one public file).

## What it does

**Gross imports.** U.S. general imports by country of origin over the 12 months through September 2026, from the Census Bureau, of the four end-use categories Econvitals calls data-center goods: computers (where AI servers are counted), computer parts and accessories (the boards that hold AI chips), semiconductors, and telecommunications equipment. The same figures for 2022 give the comparison chart. Not seasonally adjusted.

**Value added, an Econvitals estimate.** A server shipped from Mexico is counted entirely as a Mexican import, even though most of what is inside it was made somewhere else. Value added assigns each dollar to the country where it was produced. It is built in two steps.

1. *2024 input-output shares.* The Asian Development Bank’s Multiregional Input-Output Table for 2024 (62 economies plus the rest of the world, 35 sectors) traces, for each exporting country, how much of a dollar of its electrical and optical equipment was produced at home and how much in each other country, directly and through the parts in its parts. Each country’s U.S. sales are split by those shares and the pieces summed by country of origin.

2. *An update for the 2025–26 surge.* The 2024 table predates the surge in server assembly. For four countries the shares are updated with trade since 2024:
   - their 2024 level of sales to the United States keeps the 2024 shares;
   - the growth since 2024 is credited to the growth in their own imports of the same goods, partner by partner, each partner’s parts carrying that partner’s own 2024 origin shares (Taiwanese boards contain Chinese and Japanese value too);
   - the country’s own value added on the growth is 1 minus (the growth in its imports of these goods) ÷ (the growth in its exports of these goods to the world), and no less than zero.

   **Mexico** (its own customs data through August 2026), **Thailand** (May 2026) and **Malaysia** (September 2026) are updated from their own imports and exports in UN Comtrade. **Vietnam**’s own product detail stops at December 2023, so its import growth is estimated: its total imports from each partner (IMF International Trade in Goods statistics, through July 2026) times the share of data-center goods in that growth. That share is measured from the partner’s own exports to Vietnam where they are current (Japan and Malaysia through July 2026, South Korea for 2025) and is otherwise twice the share of data-center goods in Vietnam’s 2023 imports from that partner, capped at 100 percent (the three measured partners’ shares of growth ran 1.3, 2 and 3.4 times their shares of the level). Vietnam’s export growth is its growth in sales to the United States (Census) plus its 2023 exports of these goods to everyone else, carried forward at the growth of its total exports to everyone else (IMF).

   **Not updated:** South Korea (its own data end in December 2025, before most of its 2026 growth, and its U.S. sales are memory chips made at home), China (its data end in 2024), Taiwan (it does not report to the United Nations), Japan and the rest (small). Their shares are the 2024 table’s.

Countries outside the bank’s 62 economies (Israel, Costa Rica and others, $12.5 billion of the $882.7 billion) are counted as entirely their own value. Total value added equals total gross imports by construction.

`output/numbers.json` records, for each updated country, the growth in its U.S. sales, its own imports and its own exports, and its own share before and after the update:

| Country | Own share, 2024 table | Updated |
|:--:|:--:|:--:|
| Mexico | 39% | 25% |
| Vietnam | 36% | 21% |
| Thailand | 47% | 14% |
| Malaysia | 52% | 53% |

## How good is the estimate

It is an informed approximation, and these are its weak points, roughly in order of importance:

- The update treats extra imports as inputs to extra exports. Some may be stockpiles or equipment for local data centers.
- Countries’ customs records do not always agree with each other. Thailand reports its exports of these goods growing less than U.S. figures show U.S. imports from Thailand growing, which puts Thailand’s own value added on the growth at zero.
- Vietnam’s update is estimated from total trade, not product detail.
- The input-output sector (all electrical and optical equipment) is broader than data-center goods.
- Value added is counted where production happens: design and intellectual-property profits that U.S. companies earn on chips made abroad appear as the chipmaker’s value added unless they flow through U.S. exports.

## What is in the package

```
run_all.py        rebuilds everything from data/, writes output/, then runs verify.py
verify.py         checks every rebuilt number against expected.csv
expected.csv      every number in the text and every bar of the chart, with where it appears
data/             the frozen inputs, described in data/SOURCES.md
refresh/          optional: rebuild the input-output shares from the bank’s own file
output/           written by run_all.py
```

## How to run it

```
python run_all.py
```

Python 3.11 or later, standard library only. The optional `python refresh/adb_origin_shares.py` needs `pip install -r requirements.txt` and downloads about 70 MB; it reproduces `data/adb_mrio_2024_c14_origin_shares.csv` exactly.
