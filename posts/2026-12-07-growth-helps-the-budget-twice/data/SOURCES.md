# Sources of the frozen inputs

| File | What it is | Source |
|:---:|:---:|:---:|
| `cbo_61914/61914-baseline.csv`, `61914-constants.csv`, `61914-config.json` | CBO’s rules-of-thumb tool: its February 2026 baseline paths and model constants | Congressional Budget Office, *How Changes in Economic Conditions Might Affect the Federal Budget: 2026 to 2036*, interactive tool (publication 61914; report publication 62257, April 2026), data files as served with the tool, captured July 2, 2026 |
| `cbo_61914/productivity_flat_budget.csv`, `productivity_flat_econ.csv` | CBO’s tool’s budget and economic results with total factor productivity growth 0.5 percentage point higher in every year 2026–2036 | The same tool, exported from its page with that scenario |
| `fiscal_data_lr.json` | CBO’s February 2026 baseline and long-term projections (1901–2056), the rules of thumb extended to 2056, the Budgetary Feedback Model levers used for unemployment and the labor share, the policy alternatives and the Productivity scenarios’ fixed inputs | CBO, *The Budget and Economic Outlook: 2026 to 2036* and *The Long-Term Budget Outlook Data: 2026 to 2056* (February 2026), as assembled for the Econvitals U.S. Fiscal Explorer (chartbook `fiscal/fiscal_data_lr.json`, main at 1df3f58c6) |
| `boston_christmas_high.json` | Daily maximum temperature in Boston on December 25, 1872–2025 | NOAA Regional Climate Centers, Applied Climate Information System (station BOSthr, the Boston threaded record), retrieved December 4, 2026; the same record as the National Weather Service’s NOWData for Boston |
