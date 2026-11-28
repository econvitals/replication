# Licensed inputs (not included)

Three files rest on data this package may not redistribute. Without them, `verify.py` marks the 27 numbers that need them SKIPPED, not failed, and `build.py` skips Figure 1’s right panel and Figure 3. To rebuild those numbers, put the files here under these names.

| File | What it is | Columns | Used for |
|:-:|:-:|:-:|:-:|
| `yahoo_prices.csv` | Daily closing prices adjusted for dividends and splits, from Yahoo Finance, January 2, 2024 to November 27, 2026, for APO, ARES, BIZD, BLK, BX, CRWV, KKR, META, MSFT, NVDA, ORCL, OWL, ^GSPC and the S&P 500 total return index ^SP500TR | `Date` then one column per ticker | The changes since the end of 2024 in Figure 3 and the text; Nvidia’s market value (price times 24.106 billion shares) in Table 3 and the text |
| `ice_hy_oas.csv` | ICE BofA US High Yield Index option-adjusted spread (FRED series BAMLH0A0HYM2), daily, in percentage points; FRED serves only the latest three years | `date,value` | The high-yield spreads in the text, Tables 1 and 2 and Figure 1 |
| `ice_ig_oas.csv` | ICE BofA US Corporate Index option-adjusted spread (FRED series BAMLC0A0CM), daily, in percentage points | `date,value` | The investment-grade spreads in Table 2 and Figure 1 |

The 2008 high-yield peak in Tables 1 and 2 (“about 20”) is from published histories of the same index and is cited, not computed.
