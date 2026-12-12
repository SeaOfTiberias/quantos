# ST-RSI round D: put mirror and BANKNIFTY re-entry: results (2026-12-12)

Pre-registered in `docs/ST_RSI_ROUND_D_PREREG_2026-12-12.md` (421ff0b) before any P&L. Window 2019-04-01 .. 2026-11-27; discovery to 2023-12-31. Real Breeze 1-minute option prices; 2026 charges + p75 spreads. N = 331. Net in bps of index per option. Produced by `python -m research.st_rsi.round_d full`; the verdict is hand-written after the tables.

## Part P: buying puts (mirror, untuned)

| Index | Config | G1 disc. PF > 1.15 | G2 disc. Sharpe > 0.60 | G3 index move vs placebo 95th (bps) | G4 2024-26 net > 0 | G5 DSR > 0.50 | Result |
|---|---|---|---|---|---|---|---|
| NIFTY | puts/none/q0/one/from 09:18 | 1.25 PASS | +0.81 PASS | +3.03 vs +1.74 PASS | -1.32 (n 482, PF 0.79) fail | 0.107 fail | **FAIL** |
| BANKNIFTY | puts/none/q0/one/from 09:18 | 1.09 fail | +0.32 fail | +3.64 vs +2.36 PASS | -0.39 (n 467, PF 0.95) fail | 0.027 fail | **FAIL** |
| NIFTY | puts/range/stop/one/from 09:18 | 1.10 fail | +0.27 fail | +0.08 vs +2.33 fail | +0.41 (n 281, PF 1.08) PASS | 0.004 fail | **FAIL** |
| BANKNIFTY | puts/range/stop/one/from 09:18 | 1.22 PASS | +0.54 fail | +4.26 vs +2.84 PASS | -0.50 (n 275, PF 0.93) fail | 0.086 fail | **FAIL** |

## Part B: BANKNIFTY grid (calls, all days, Q0 exit + 0.25 ATR stop)

| Config | Disc. n | Disc. net | Disc. PF | Disc. Sharpe | 2024-26 n | 2024-26 net | 2024-26 PF | Qualifies |
|---|---|---|---|---|---|---|---|---|
| calls/none/stop/one/from 09:18 | 798 | +3.12 | 1.35 | +1.06 | 488 | +0.07 | 1.01 | yes |
| calls/range/stop/one/from 09:18 | 517 | +4.09 | 1.50 | +1.15 | 299 | +0.07 | 1.01 | yes |
| calls/none/stop/one/from 10:00 | 631 | +4.21 | 1.53 | +1.24 | 419 | +0.39 | 1.06 | yes |
| calls/range/stop/one/from 10:00 | 375 | +6.17 | 1.93 | +1.40 | 242 | +0.77 | 1.12 | yes |
| calls/none/stop/re-entry/from 09:18 | 1055 | +3.67 | 1.43 | +1.44 | 644 | +0.60 | 1.09 | yes |
| calls/range/stop/re-entry/from 09:18 | 685 | +5.21 | 1.67 | +1.63 | 387 | +0.37 | 1.05 | yes |
| calls/none/stop/re-entry/from 10:00 | 788 | +4.47 | 1.58 | +1.50 | 504 | +0.36 | 1.06 | yes |
| calls/range/stop/re-entry/from 10:00 | 478 | +6.72 | 2.04 | +1.74 | 288 | +0.15 | 1.02 | yes |

Part B pick (tuned):

| Index | Config | G1 disc. PF > 1.15 | G2 disc. Sharpe > 0.60 | G3 index move vs placebo 95th (bps) | G4 2024-26 net > 0 | G5 DSR > 0.50 | Result |
|---|---|---|---|---|---|---|---|
| BANKNIFTY | calls/range/stop/re-entry/from 10:00 | 2.04 PASS | +1.74 PASS | +10.18 vs +3.00 PASS | +0.15 (n 288, PF 1.02) PASS | 0.840 PASS | **PASS** |

First trades: n 617, net +4.06, PF 1.61; second trades: n 149, net +5.04, PF 1.82.

Missing option data: {'NIFTY': {'no option data': 5, 'minute missing': 2}, 'BANKNIFTY': {'no option data': 18, 'minute missing': 8}, 'BANKNIFTY-B': {'no option data': 96, 'minute missing': 2}}.

## Diagnostics (net bps of index per option)

### By year

| Cell |  | year | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY puts/none/q0/one/from 09:18 | year | 2019 | 116 | -0.82 | 0.83 | -95 |
| NIFTY puts/none/q0/one/from 09:18 | year | 2020 | 156 | +6.90 | 1.75 | +1077 |
| NIFTY puts/none/q0/one/from 09:18 | year | 2021 | 152 | +1.93 | 1.27 | +293 |
| NIFTY puts/none/q0/one/from 09:18 | year | 2022 | 164 | +0.31 | 1.05 | +52 |
| NIFTY puts/none/q0/one/from 09:18 | year | 2023 | 159 | -0.49 | 0.90 | -78 |
| NIFTY puts/none/q0/one/from 09:18 | year | 2024 | 157 | +0.32 | 1.05 | +51 |
| NIFTY puts/none/q0/one/from 09:18 | year | 2025 | 161 | -3.34 | 0.46 | -537 |
| NIFTY puts/none/q0/one/from 09:18 | year | 2026 | 164 | -0.92 | 0.84 | -150 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2019 | 116 | -0.09 | 0.99 | -10 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2020 | 166 | +3.73 | 1.21 | +620 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2021 | 163 | +1.68 | 1.14 | +274 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2022 | 156 | -1.48 | 0.84 | -231 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2023 | 137 | +0.78 | 1.11 | +106 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2024 | 160 | -0.34 | 0.97 | -54 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2025 | 155 | -0.75 | 0.85 | -116 |
| BANKNIFTY puts/none/q0/one/from 09:18 | year | 2026 | 152 | -0.06 | 0.99 | -10 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2019 | 70 | +0.99 | 1.26 | +69 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2020 | 87 | +5.39 | 1.55 | +469 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2021 | 88 | +0.04 | 1.00 | +3 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2022 | 98 | -3.15 | 0.54 | -309 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2023 | 84 | +0.50 | 1.12 | +42 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2024 | 89 | +3.17 | 1.51 | +282 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2025 | 95 | -2.15 | 0.58 | -205 |
| NIFTY puts/range/stop/one/from 09:18 | year | 2026 | 97 | +0.38 | 1.08 | +37 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2019 | 63 | +2.61 | 1.36 | +165 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2020 | 96 | +5.06 | 1.31 | +486 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2021 | 91 | +4.73 | 1.43 | +430 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2022 | 88 | -4.79 | 0.53 | -421 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2023 | 86 | +3.71 | 1.63 | +319 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2024 | 95 | +0.11 | 1.01 | +11 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2025 | 89 | -0.88 | 0.84 | -78 |
| BANKNIFTY puts/range/stop/one/from 09:18 | year | 2026 | 91 | -0.77 | 0.89 | -70 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2019 | 64 | +13.83 | 4.17 | +885 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2020 | 108 | +13.65 | 2.81 | +1474 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2021 | 98 | +4.87 | 1.67 | +477 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2022 | 129 | +0.64 | 1.10 | +83 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2023 | 79 | +3.68 | 1.72 | +291 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2024 | 99 | -0.00 | 1.00 | -0 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2025 | 99 | -1.25 | 0.78 | -123 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | year | 2026 | 90 | +1.86 | 1.29 | +167 |

### By exit reason

| Cell |  | exit reason | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY puts/none/q0/one/from 09:18 | exit reason | eod | 78 | +20.22 | 14.76 | +1577 |
| NIFTY puts/none/q0/one/from 09:18 | exit reason | st | 1151 | -0.84 | 0.88 | -966 |
| BANKNIFTY puts/none/q0/one/from 09:18 | exit reason | eod | 85 | +26.49 | 18.87 | +2251 |
| BANKNIFTY puts/none/q0/one/from 09:18 | exit reason | st | 1120 | -1.49 | 0.86 | -1674 |
| NIFTY puts/range/stop/one/from 09:18 | exit reason | eod | 26 | +16.87 | 5.98 | +439 |
| NIFTY puts/range/stop/one/from 09:18 | exit reason | st | 548 | +2.55 | 1.51 | +1395 |
| NIFTY puts/range/stop/one/from 09:18 | exit reason | stop | 134 | -10.78 | 0.02 | -1444 |
| BANKNIFTY puts/range/stop/one/from 09:18 | exit reason | eod | 36 | +20.64 | 8.04 | +743 |
| BANKNIFTY puts/range/stop/one/from 09:18 | exit reason | st | 539 | +3.96 | 1.51 | +2137 |
| BANKNIFTY puts/range/stop/one/from 09:18 | exit reason | stop | 124 | -16.45 | 0.00 | -2039 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | exit reason | eod | 110 | +23.72 | 12.75 | +2610 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | exit reason | st | 620 | +1.92 | 1.28 | +1190 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | exit reason | stop | 36 | -15.16 | 0.05 | -546 |

### By DTE

| Cell |  | DTE | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY puts/none/q0/one/from 09:18 | DTE | 0 DTE | 282 | -1.38 | 0.81 | -388 |
| NIFTY puts/none/q0/one/from 09:18 | DTE | 1-2 DTE | 428 | +0.29 | 1.05 | +126 |
| NIFTY puts/none/q0/one/from 09:18 | DTE | 3+ DTE | 519 | +1.68 | 1.27 | +873 |
| BANKNIFTY puts/none/q0/one/from 09:18 | DTE | 0 DTE | 211 | +2.74 | 1.26 | +578 |
| BANKNIFTY puts/none/q0/one/from 09:18 | DTE | 1-2 DTE | 351 | -2.38 | 0.79 | -834 |
| BANKNIFTY puts/none/q0/one/from 09:18 | DTE | 3+ DTE | 643 | +1.30 | 1.15 | +834 |
| NIFTY puts/range/stop/one/from 09:18 | DTE | 0 DTE | 160 | -0.46 | 0.93 | -74 |
| NIFTY puts/range/stop/one/from 09:18 | DTE | 1-2 DTE | 227 | -0.59 | 0.90 | -135 |
| NIFTY puts/range/stop/one/from 09:18 | DTE | 3+ DTE | 321 | +1.86 | 1.31 | +599 |
| BANKNIFTY puts/range/stop/one/from 09:18 | DTE | 0 DTE | 116 | +1.74 | 1.17 | +202 |
| BANKNIFTY puts/range/stop/one/from 09:18 | DTE | 1-2 DTE | 195 | -2.71 | 0.74 | -529 |
| BANKNIFTY puts/range/stop/one/from 09:18 | DTE | 3+ DTE | 388 | +3.01 | 1.36 | +1168 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | DTE | 0 DTE | 124 | -0.56 | 0.93 | -69 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | DTE | 1-2 DTE | 242 | +6.44 | 2.06 | +1558 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | DTE | 3+ DTE | 400 | +4.41 | 1.70 | +1765 |

### By entry hour

| Cell |  | entry hour | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY puts/none/q0/one/from 09:18 | entry hour | 09:xx | 538 | +0.52 | 1.07 | +280 |
| NIFTY puts/none/q0/one/from 09:18 | entry hour | 10:xx | 113 | -2.23 | 0.67 | -252 |
| NIFTY puts/none/q0/one/from 09:18 | entry hour | 11:xx | 144 | +0.96 | 1.19 | +138 |
| NIFTY puts/none/q0/one/from 09:18 | entry hour | 12:xx | 141 | -1.86 | 0.67 | -262 |
| NIFTY puts/none/q0/one/from 09:18 | entry hour | 13:xx | 153 | +1.91 | 1.31 | +293 |
| NIFTY puts/none/q0/one/from 09:18 | entry hour | 14:xx | 136 | +2.98 | 1.64 | +405 |
| NIFTY puts/none/q0/one/from 09:18 | entry hour | 15:xx | 4 | +2.49 | 2.72 | +10 |
| BANKNIFTY puts/none/q0/one/from 09:18 | entry hour | 09:xx | 547 | -0.11 | 0.99 | -58 |
| BANKNIFTY puts/none/q0/one/from 09:18 | entry hour | 10:xx | 107 | -1.85 | 0.82 | -198 |
| BANKNIFTY puts/none/q0/one/from 09:18 | entry hour | 11:xx | 147 | -2.23 | 0.75 | -327 |
| BANKNIFTY puts/none/q0/one/from 09:18 | entry hour | 12:xx | 142 | +2.93 | 1.36 | +416 |
| BANKNIFTY puts/none/q0/one/from 09:18 | entry hour | 13:xx | 134 | +1.91 | 1.22 | +256 |
| BANKNIFTY puts/none/q0/one/from 09:18 | entry hour | 14:xx | 118 | +3.80 | 1.53 | +448 |
| BANKNIFTY puts/none/q0/one/from 09:18 | entry hour | 15:xx | 10 | +4.05 | 1.99 | +41 |
| NIFTY puts/range/stop/one/from 09:18 | entry hour | 09:xx | 417 | +1.21 | 1.19 | +506 |
| NIFTY puts/range/stop/one/from 09:18 | entry hour | 10:xx | 75 | +0.09 | 1.02 | +7 |
| NIFTY puts/range/stop/one/from 09:18 | entry hour | 11:xx | 59 | +0.70 | 1.16 | +42 |
| NIFTY puts/range/stop/one/from 09:18 | entry hour | 12:xx | 53 | -0.04 | 0.99 | -2 |
| NIFTY puts/range/stop/one/from 09:18 | entry hour | 13:xx | 50 | +0.85 | 1.15 | +42 |
| NIFTY puts/range/stop/one/from 09:18 | entry hour | 14:xx | 50 | -4.17 | 0.43 | -208 |
| NIFTY puts/range/stop/one/from 09:18 | entry hour | 15:xx | 4 | +0.99 | 1.24 | +4 |
| BANKNIFTY puts/range/stop/one/from 09:18 | entry hour | 09:xx | 405 | +2.07 | 1.20 | +837 |
| BANKNIFTY puts/range/stop/one/from 09:18 | entry hour | 10:xx | 72 | -3.70 | 0.60 | -266 |
| BANKNIFTY puts/range/stop/one/from 09:18 | entry hour | 11:xx | 77 | +1.93 | 1.30 | +149 |
| BANKNIFTY puts/range/stop/one/from 09:18 | entry hour | 12:xx | 37 | -0.53 | 0.93 | -20 |
| BANKNIFTY puts/range/stop/one/from 09:18 | entry hour | 13:xx | 48 | +0.55 | 1.06 | +27 |
| BANKNIFTY puts/range/stop/one/from 09:18 | entry hour | 14:xx | 59 | +2.17 | 1.34 | +128 |
| BANKNIFTY puts/range/stop/one/from 09:18 | entry hour | 15:xx | 1 | -13.83 | 0.00 | -14 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | entry hour | 10:xx | 315 | +4.08 | 1.57 | +1284 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | entry hour | 11:xx | 85 | +2.80 | 1.44 | +238 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | entry hour | 12:xx | 124 | +8.21 | 2.35 | +1018 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | entry hour | 13:xx | 106 | +2.31 | 1.33 | +245 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | entry hour | 14:xx | 131 | +3.33 | 1.60 | +436 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | entry hour | 15:xx | 5 | +6.48 | 2.83 | +32 |

### Concentration and rupees at 1 lot (2026 lot sizes)

| Cell | n | Sum | Top 10 | Without top 10 | Win rate | Rupees, full window |
|---|---|---|---|---|---|---|
| NIFTY puts/none/q0/one/from 09:18 | 1229 | +611 | +1443 | -832 | 33% | Rs -11,376 |
| BANKNIFTY puts/none/q0/one/from 09:18 | 1205 | +578 | +2128 | -1550 | 34% | Rs 28,262 |
| NIFTY puts/range/stop/one/from 09:18 | 708 | +390 | +1054 | -665 | 32% | Rs 23,255 |
| BANKNIFTY puts/range/stop/one/from 09:18 | 699 | +840 | +1739 | -899 | 33% | Rs 69,322 |
| BANKNIFTY calls/range/stop/re-entry/from 10:00 | 766 | +3254 | +1938 | +1316 | 36% | Rs 272,402 |


---

*Hand-written after reading the tables above (2026-12-13).*

## Verdict

### Part P, buying puts: FAIL in all four cells (mirror, untuned)
| Cell | Main failures |
|---|---|
| NIFTY P0 | 2024–26 −1.32 bps (PF 0.79), DSR 0.11 |
| BANKNIFTY P0 | PF 1.09, Sharpe 0.32, 2024–26 −0.39 |
| NIFTY P1 (below D−1 low + stop) | does not beat the placebo (+0.08 vs +2.33), Sharpe 0.27 |
| BANKNIFTY P1 | Sharpe 0.54, 2024–26 −0.50 |

- **The put signal's profit is a handful of crash days.** Without its 10 best trades, every put cell is negative (−665 to −1,550 bps summed), and the win rate is 32–34%.
- **The long side is different.** The round-C call pick keeps 44% of its profit without its top 10.
- **Why the mirror does not transfer:**
  - The index drifted up over 2019–26.
  - Downside momentum on 3-minute bars tends to snap back intraday.
  - Puts also carry the skew premium.
- **Proposed next round (not committed):**
  - Puts only in a daily downtrend (D−1 close < SMA20) and from 10:00. That is one or two configurations, as a new pre-registration.
  - Otherwise, stop: this rule's edge is on the long side.

### Part B, BANKNIFTY: the pick passes the gate, but its 2024–26 edge is about zero
- **Pick (tuned):** calls, signal close > D−1 high, 0.25 ATR stop, **re-entry on** (max 2 a day), **first entry from 10:00**.
- **Discovery:** PF 2.04, Sharpe 1.74, beats the placebo (+10.18 vs +3.00 bps of index move), DSR 0.84.
- **2024–26: +0.15 bps (PF 1.02, n 288). G4 passes by a hair.**
  - By year: 2024 0.00, 2025 −1.25, 2026 +1.86.
  - In rupees, that is about ₹25 per trade per lot.
- **Both changes helped in discovery in every combination:**
  - From 10:00: +1.1 to +2.1 bps.
  - Re-entry: second trades earn +5.04 against +4.06 for first trades.
  - Neither lifted 2024–26 meaningfully. The best 2024–26 figure in the grid is +0.77 (range, one trade, from 10:00).
- **The profit is spread out:** without its top 10 trades it keeps +1,316 of +3,254 bps. But 2019–21 carry most of it.
- **As pre-registered, a pass goes to 1-lot forward paper.** Claude's read: the expected value going in is about zero, so paper would mainly measure whether the 2026 recovery (+1.86) persists.

## Overall, across rounds C and D
- **The edge is long-side, trend-day and NIFTY-led.**
  - NIFTY pick: +0.92 bps since 2024, PF 1.20.
  - BANKNIFTY: about 0 since 2024.
  - Puts: negative.
- **It has decayed since 2021–22 on both indices.** Forward paper on NIFTY (live from 2026-12-14) is the holdout that decides it.
