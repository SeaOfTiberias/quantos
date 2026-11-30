# Base entry and turnaround: results (2026-11-30)

**Run:** 2026-11-30 night IST, once, as signed off with amendments 1-2 (`docs/BASE_ENTRY_PREREG_2026-11-30.md`). Script `scripts/measure_base_entry.py`; output `research/base_entry/base_entry_full_run_2026-11-30.txt`. Bars to 2026-10-23 (local L1 store), AMFI top 500 in force at each signal, stressed delivery costs, net R per trade, t on monthly means. Bar t ≥ 2.5 (four claims). Research only; trading is paused.

## Verdict

| Claim | Trades | Mean net R | t (monthly) | Halves | Excess over control | t | Holds |
|---|---|---|---|---|---|---|---|
| **H1** Arm 1, the user's VCP base | 1,501 | +0.163 | 1.13 | +0.269 / +0.083 | +0.268 R | 2.87 | **no** (t) |
| **H2** confluence adds, within Arm 1 | 207 vs 1,294 | difference +0.159 | 0.46 | +0.453 / −0.052 | — | — | **no** |
| **H3** Arm 2, turnaround | 1,565 | +0.080 | −2.38 | +0.138 / −0.004 | +0.299 R | 3.54 | **no** |
| **H4** Arm 1b, base + confluence turning on | 2,430 | **+0.215** | **2.51** | +0.289 / +0.159 | **+0.259 R** | **3.79** | **yes** |

1. **H4 holds, at the edge of the bar.** Buying inside a base in an uptrend on the day the user's RSI/CCI/OBV confluence turns on earned +0.215 R per trade after stressed costs. The t is 2.51 against 2.5. It beat the same stocks bought on ordinary uptrend days by +0.26 R (t 3.79). The rule came from the user's LAURUSLABS read.
2. **H1 fails on its own t.** The VCP base beats its control (t 2.87), but its own mean is not distinguishable from zero.
3. **H2 fails.** Inside Arm 1, the confluence adds nothing measurable. What works in H4 is the confluence **as the trigger** inside a base, not as a filter on the VCP trigger.
4. **H3 fails.** Turnarounds beat buying the same fallen stocks on other days (t 3.54), but lose money in most months. The per-trade mean is lifted by 2020 and 2023.

## Read with care

- **The last three years lose money in every arm.** Arm 1b net R by year: 2018 −0.05, 2019 +0.26, 2020 +0.34, 2021 +0.48, 2022 −0.14, **2023 +0.94**, 2024 −0.13, 2025 −0.20, 2026 −0.24. The excess over the control holds in those years (the control lost more), but buying these setups lost money in 2024-26.
- **H4's own t is 2.51 against 2.5.** One more weak month would flip it.
- **Shape:** win rate about 40%; mean win +1.95 R, mean loss −0.93 R; 57% of trades reach +1 R; median hold 22 sessions.
- The universe is point in time, but stocks missing from the store are a residual survivorship bias, and it favours longs.

## Falsification before anything is built (per the falsify-before-building rule; criteria to be fixed before running)

1. Bootstrap of the monthly means for H4.
2. Leave one year out, especially 2021 and 2023.
3. Entry-timing placebo: the same setups entered 10 sessions later. If that does as well, the confluence day is not what matters.
4. 2024-26 on its own, as a regime check.
5. Survivorship: the share of H4 trades on stocks that later left the store or the top 500.

Arm 1b also goes into Claude's paper calls only as a scored candidate, not as a rule, until these hold.

**What counts as holding** (fixed 2026-11-30 before the checks run; `--falsify` mode, the same scan and seed):

| Check | Holds if |
|---|---|
| 1. Bootstrap | the 95% interval of the monthly-mean net R is above 0 |
| 2. Leave one year out | the monthly-mean net R stays > 0 with every single year removed |
| 3. Late-entry placebo (+10 sessions, same % stop, same exits) | its mean net R is less than half of the on-time trades' **and** its t < 2.0 |
| 4. 2024 onwards | reported; if negative, the rule is described as not working in the current regime and gets no live or paper use until a later year turns positive |
| 5. Survivorship | reported (the share of trades on stocks that later left the store or the top 500, and their mean) |

**The falsification passes** if checks 1, 2 and 3 hold.

## Falsification results (2026-11-30, run once; output `research/base_entry/base_entry_falsify_2026-11-30.txt`; H4 reproduced exactly)

| Check | Result | Holds |
|---|---|---|
| 1. Bootstrap | net R +0.218, 95% [+0.056, +0.395] over 101 months; excess +0.289, 95% [+0.149, +0.441] | yes |
| 2. Leave one year out | stays > 0 every time; lowest +0.115 (t 1.31) without 2023, +0.171 (t 1.89) without 2021 | yes |
| 3. Late-entry placebo | the same setups entered 10 sessions later: +0.192 R (t 1.94), against +0.219 on time | **no**: not less than half |
| 4. 2024 onwards | 897 trades, −0.173 R (t −1.26); control −0.306 | reported: **negative** |
| 5. Survivorship | 2.6% of trades on stocks whose bars end early; 14.4% on stocks later outside the top 500 (+0.152 vs +0.225) | reported |

**The falsification FAILS (check 3).** Entering 10 sessions late earns almost the same, so the day the confluence turns on is not what earns the money. What H4 measured is the stretch after a stock sits in a shallow base in an uptrend, a trend/momentum effect, whatever the entry day.

That effect has also lost money since 2024 (check 4). Under the criteria fixed beforehand:
- Arm 1b gets **no phase 2 and no paper or live use** in this round.
- It is not re-tuned.
- The base-entry test closes with no surviving rule.
