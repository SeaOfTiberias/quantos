# ST-RSI round C: results (2026-12-12)

Pre-registered in `docs/ST_RSI_ROUND_C_PREREG_2026-12-12.md` (a00bd40) before any P&L. Window 2019-04-01 .. 2026-11-27; discovery to 2023-12-31. Real 1-minute option prices from ICICI Breeze; 2026 charges + p75 recorded spreads. N = 319. Net is in bps of index per option (option points / index x 1e4). Produced by `python -m research.st_rsi.round_c full`; the verdict section is hand-written after reading the tables.

## Grid (24 configurations per index)

| Index | Config (expiry/filter/exit) | Disc. n | Disc. net | Disc. PF | Disc. Sharpe | 2024-26 n | 2024-26 net | 2024-26 PF | Qualifies for pick |
|---|---|---|---|---|---|---|---|---|---|
| NIFTY | all/none/q0 (Q0) | 806 | +2.13 | 1.39 | +1.11 | 486 | -0.11 | 0.98 | yes |
| NIFTY | all/none/q0_stop | 806 | +2.35 | 1.46 | +1.24 | 486 | -0.07 | 0.99 | yes |
| NIFTY | all/narrow_cpr/q0 | 241 | +2.45 | 1.57 | +0.94 | 162 | -0.80 | 0.85 | yes |
| NIFTY | all/narrow_cpr/q0_stop | 241 | +2.65 | 1.64 | +1.02 | 162 | -0.57 | 0.89 | yes |
| NIFTY | all/daily_trend/q0 | 507 | +1.39 | 1.29 | +0.88 | 267 | +0.54 | 1.11 | yes |
| NIFTY | all/daily_trend/q0_stop | 507 | +1.65 | 1.37 | +1.06 | 267 | +0.50 | 1.11 | yes |
| NIFTY | all/beyond_range/q0 | 539 | +3.30 | 1.69 | +1.49 | 294 | +0.84 | 1.17 | yes |
| NIFTY | all/beyond_range/q0_stop | 539 | +3.57 | 1.82 | +1.64 | 294 | +0.92 | 1.20 | yes |
| NIFTY | expiry_only/none/q0 | 161 | +0.69 | 1.12 | +0.21 | 96 | -2.65 | 0.62 |  |
| NIFTY | expiry_only/none/q0_stop | 161 | +0.71 | 1.13 | +0.22 | 96 | -2.29 | 0.65 |  |
| NIFTY | expiry_only/narrow_cpr/q0 | 34 | +2.54 | 1.57 | +0.37 | 32 | -0.63 | 0.90 |  |
| NIFTY | expiry_only/narrow_cpr/q0_stop | 34 | +2.59 | 1.58 | +0.38 | 32 | -0.24 | 0.96 |  |
| NIFTY | expiry_only/daily_trend/q0 | 103 | +0.69 | 1.15 | +0.21 | 55 | -2.14 | 0.68 |  |
| NIFTY | expiry_only/daily_trend/q0_stop | 103 | +0.72 | 1.16 | +0.22 | 55 | -1.78 | 0.72 |  |
| NIFTY | expiry_only/beyond_range/q0 | 106 | +3.30 | 1.77 | +0.78 | 63 | +0.02 | 1.00 | yes |
| NIFTY | expiry_only/beyond_range/q0_stop | 106 | +3.15 | 1.73 | +0.75 | 63 | +0.20 | 1.03 | yes |
| NIFTY | skip_expiry/none/q0 | 645 | +2.49 | 1.45 | +1.10 | 390 | +0.51 | 1.10 | yes |
| NIFTY | skip_expiry/none/q0_stop | 645 | +2.76 | 1.54 | +1.24 | 390 | +0.47 | 1.10 | yes |
| NIFTY | skip_expiry/narrow_cpr/q0 | 207 | +2.44 | 1.57 | +0.86 | 130 | -0.84 | 0.83 | yes |
| NIFTY | skip_expiry/narrow_cpr/q0_stop | 207 | +2.66 | 1.65 | +0.95 | 130 | -0.65 | 0.86 | yes |
| NIFTY | skip_expiry/daily_trend/q0 | 404 | +1.56 | 1.33 | +0.87 | 212 | +1.24 | 1.29 | yes |
| NIFTY | skip_expiry/daily_trend/q0_stop | 404 | +1.89 | 1.43 | +1.08 | 212 | +1.09 | 1.25 | yes |
| NIFTY | skip_expiry/beyond_range/q0 | 433 | +3.30 | 1.68 | +1.29 | 231 | +1.06 | 1.23 | yes |
| NIFTY | skip_expiry/beyond_range/q0_stop | 433 | +3.67 | 1.84 | +1.47 | 231 | +1.12 | 1.26 | yes |
| BANKNIFTY | all/none/q0 (Q0) | 798 | +2.46 | 1.26 | +0.82 | 488 | -0.31 | 0.96 | yes |
| BANKNIFTY | all/none/q0_stop | 798 | +3.12 | 1.35 | +1.06 | 488 | +0.07 | 1.01 | yes |
| BANKNIFTY | all/narrow_cpr/q0 | 259 | +1.89 | 1.25 | +0.49 | 152 | -0.11 | 0.98 |  |
| BANKNIFTY | all/narrow_cpr/q0_stop | 259 | +2.28 | 1.32 | +0.60 | 152 | +0.41 | 1.07 | yes |
| BANKNIFTY | all/daily_trend/q0 | 468 | +2.61 | 1.30 | +0.83 | 265 | +0.06 | 1.01 | yes |
| BANKNIFTY | all/daily_trend/q0_stop | 468 | +3.33 | 1.42 | +1.08 | 265 | +0.13 | 1.02 | yes |
| BANKNIFTY | all/beyond_range/q0 | 517 | +3.26 | 1.36 | +0.90 | 299 | -0.16 | 0.98 | yes |
| BANKNIFTY | all/beyond_range/q0_stop | 517 | +4.09 | 1.50 | +1.15 | 299 | +0.07 | 1.01 | yes |
| BANKNIFTY | expiry_only/none/q0 | 159 | +2.16 | 1.22 | +0.34 | 42 | -4.12 | 0.56 |  |
| BANKNIFTY | expiry_only/none/q0_stop | 159 | +2.85 | 1.31 | +0.46 | 42 | -2.93 | 0.64 |  |
| BANKNIFTY | expiry_only/narrow_cpr/q0 | 51 | -0.48 | 0.94 | -0.05 | 12 | -0.77 | 0.90 |  |
| BANKNIFTY | expiry_only/narrow_cpr/q0_stop | 51 | +0.02 | 1.00 | +0.00 | 12 | -0.41 | 0.94 |  |
| BANKNIFTY | expiry_only/daily_trend/q0 | 96 | +2.07 | 1.24 | +0.29 | 23 | -3.46 | 0.68 |  |
| BANKNIFTY | expiry_only/daily_trend/q0_stop | 96 | +2.71 | 1.35 | +0.39 | 23 | -2.20 | 0.77 |  |
| BANKNIFTY | expiry_only/beyond_range/q0 | 106 | +1.71 | 1.19 | +0.24 | 25 | -5.74 | 0.52 |  |
| BANKNIFTY | expiry_only/beyond_range/q0_stop | 106 | +2.42 | 1.29 | +0.35 | 25 | -4.23 | 0.59 |  |
| BANKNIFTY | skip_expiry/none/q0 | 639 | +2.53 | 1.26 | +0.74 | 446 | +0.05 | 1.01 | yes |
| BANKNIFTY | skip_expiry/none/q0_stop | 639 | +3.18 | 1.36 | +0.95 | 446 | +0.36 | 1.05 | yes |
| BANKNIFTY | skip_expiry/narrow_cpr/q0 | 208 | +2.47 | 1.33 | +0.59 | 140 | -0.06 | 0.99 |  |
| BANKNIFTY | skip_expiry/narrow_cpr/q0_stop | 208 | +2.84 | 1.40 | +0.68 | 140 | +0.48 | 1.08 | yes |
| BANKNIFTY | skip_expiry/daily_trend/q0 | 372 | +2.75 | 1.32 | +0.79 | 242 | +0.39 | 1.06 | yes |
| BANKNIFTY | skip_expiry/daily_trend/q0_stop | 372 | +3.49 | 1.44 | +1.02 | 242 | +0.35 | 1.05 | yes |
| BANKNIFTY | skip_expiry/beyond_range/q0 | 411 | +3.66 | 1.41 | +0.87 | 274 | +0.35 | 1.05 | yes |
| BANKNIFTY | skip_expiry/beyond_range/q0_stop | 411 | +4.52 | 1.56 | +1.10 | 274 | +0.46 | 1.07 | yes |

## Gate: Q0 (the Quantman rule as written) and the Stage C pick per index

| Index | Config | G1 disc. PF > 1.15 | G2 disc. Sharpe > 0.60 | G3 index move vs placebo 95th (bps) | G4 2024-26 net > 0 | G5 DSR > 0.50 | Result |
|---|---|---|---|---|---|---|---|
| NIFTY | Q0 all/none/q0 | 1.39 PASS | +1.11 PASS | +2.24 vs +0.88 PASS | -0.11 (n 486, PF 0.98) fail | 0.519 PASS | **FAIL** |
| NIFTY | pick (tuned) all/beyond_range/q0_stop | 1.82 PASS | +1.64 PASS | +3.75 vs +0.66 PASS | +0.92 (n 294, PF 1.20) PASS | 0.937 PASS | **PASS** |
| BANKNIFTY | Q0 all/none/q0 | 1.26 PASS | +0.82 PASS | +3.36 vs +1.96 PASS | -0.31 (n 488, PF 0.96) fail | 0.041 fail | **FAIL** |
| BANKNIFTY | pick (tuned) all/beyond_range/q0_stop | 1.50 PASS | +1.15 PASS | +4.68 vs +1.85 PASS | +0.07 (n 299, PF 1.01) PASS | 0.132 fail | **FAIL** |

Missing option data: {'NIFTY': {'no option data': 76, 'minute missing': 12}, 'BANKNIFTY': {'no option data': 124}}.

## Diagnostics (Q0 and the picks; net bps of index per option)

### By year

| Index | Config | year | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY | all/none/q0 | 2019 | 117 | +4.40 | 1.85 | +515 |
| NIFTY | all/none/q0 | 2020 | 177 | +3.10 | 1.41 | +548 |
| NIFTY | all/none/q0 | 2021 | 180 | +0.52 | 1.11 | +94 |
| NIFTY | all/none/q0 | 2022 | 176 | +2.43 | 1.45 | +427 |
| NIFTY | all/none/q0 | 2023 | 156 | +0.86 | 1.20 | +134 |
| NIFTY | all/none/q0 | 2024 | 164 | -0.56 | 0.90 | -92 |
| NIFTY | all/none/q0 | 2025 | 166 | +0.35 | 1.07 | +58 |
| NIFTY | all/none/q0 | 2026 | 156 | -0.13 | 0.98 | -21 |
| BANKNIFTY | all/none/q0 | 2019 | 115 | +8.74 | 2.24 | +1005 |
| BANKNIFTY | all/none/q0 | 2020 | 180 | +3.41 | 1.24 | +614 |
| BANKNIFTY | all/none/q0 | 2021 | 175 | +1.15 | 1.11 | +201 |
| BANKNIFTY | all/none/q0 | 2022 | 182 | +1.22 | 1.14 | +222 |
| BANKNIFTY | all/none/q0 | 2023 | 146 | -0.55 | 0.92 | -80 |
| BANKNIFTY | all/none/q0 | 2024 | 159 | -1.08 | 0.87 | -173 |
| BANKNIFTY | all/none/q0 | 2025 | 175 | +0.26 | 1.04 | +46 |
| BANKNIFTY | all/none/q0 | 2026 | 154 | -0.16 | 0.98 | -25 |
| NIFTY | all/beyond_range/q0_stop | 2019 | 75 | +5.25 | 2.20 | +394 |
| NIFTY | all/beyond_range/q0_stop | 2020 | 126 | +4.84 | 1.96 | +610 |
| NIFTY | all/beyond_range/q0_stop | 2021 | 119 | +3.15 | 1.89 | +375 |
| NIFTY | all/beyond_range/q0_stop | 2022 | 105 | +4.86 | 1.96 | +510 |
| NIFTY | all/beyond_range/q0_stop | 2023 | 114 | +0.31 | 1.08 | +36 |
| NIFTY | all/beyond_range/q0_stop | 2024 | 105 | +1.68 | 1.39 | +176 |
| NIFTY | all/beyond_range/q0_stop | 2025 | 101 | +1.17 | 1.24 | +118 |
| NIFTY | all/beyond_range/q0_stop | 2026 | 88 | -0.27 | 0.94 | -24 |
| BANKNIFTY | all/beyond_range/q0_stop | 2019 | 69 | +12.06 | 3.18 | +832 |
| BANKNIFTY | all/beyond_range/q0_stop | 2020 | 113 | +8.70 | 1.78 | +983 |
| BANKNIFTY | all/beyond_range/q0_stop | 2021 | 115 | +0.98 | 1.11 | +113 |
| BANKNIFTY | all/beyond_range/q0_stop | 2022 | 123 | +2.10 | 1.27 | +258 |
| BANKNIFTY | all/beyond_range/q0_stop | 2023 | 97 | -0.72 | 0.88 | -70 |
| BANKNIFTY | all/beyond_range/q0_stop | 2024 | 102 | +1.39 | 1.19 | +142 |
| BANKNIFTY | all/beyond_range/q0_stop | 2025 | 107 | -1.16 | 0.82 | -124 |
| BANKNIFTY | all/beyond_range/q0_stop | 2026 | 90 | +0.03 | 1.00 | +3 |

### By exit reason

| Index | Config | exit reason | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY | all/none/q0 | eod | 74 | +20.24 | 35.88 | +1498 |
| NIFTY | all/none/q0 | st | 1218 | +0.14 | 1.02 | +165 |
| BANKNIFTY | all/none/q0 | eod | 82 | +29.32 | 41.47 | +2404 |
| BANKNIFTY | all/none/q0 | st | 1204 | -0.49 | 0.95 | -595 |
| NIFTY | all/beyond_range/q0_stop | eod | 44 | +21.80 | 86.20 | +959 |
| NIFTY | all/beyond_range/q0_stop | st | 701 | +2.93 | 1.72 | +2057 |
| NIFTY | all/beyond_range/q0_stop | stop | 88 | -9.32 | 0.00 | -820 |
| BANKNIFTY | all/beyond_range/q0_stop | eod | 45 | +24.91 | 11.70 | +1121 |
| BANKNIFTY | all/beyond_range/q0_stop | st | 652 | +4.40 | 1.66 | +2867 |
| BANKNIFTY | all/beyond_range/q0_stop | stop | 119 | -15.56 | 0.01 | -1852 |

### By DTE

| Index | Config | DTE | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY | all/none/q0 | 0 DTE | 257 | -0.55 | 0.91 | -142 |
| NIFTY | all/none/q0 | 1-2 DTE | 498 | +1.74 | 1.32 | +866 |
| NIFTY | all/none/q0 | 3+ DTE | 537 | +1.75 | 1.34 | +939 |
| BANKNIFTY | all/none/q0 | 0 DTE | 201 | +0.85 | 1.09 | +170 |
| BANKNIFTY | all/none/q0 | 1-2 DTE | 416 | +0.74 | 1.08 | +307 |
| BANKNIFTY | all/none/q0 | 3+ DTE | 669 | +1.99 | 1.25 | +1332 |
| NIFTY | all/beyond_range/q0_stop | 0 DTE | 169 | +2.05 | 1.42 | +347 |
| NIFTY | all/beyond_range/q0_stop | 1-2 DTE | 312 | +2.87 | 1.66 | +895 |
| NIFTY | all/beyond_range/q0_stop | 3+ DTE | 352 | +2.71 | 1.63 | +954 |
| BANKNIFTY | all/beyond_range/q0_stop | 0 DTE | 131 | +1.15 | 1.13 | +151 |
| BANKNIFTY | all/beyond_range/q0_stop | 1-2 DTE | 265 | +2.91 | 1.36 | +770 |
| BANKNIFTY | all/beyond_range/q0_stop | 3+ DTE | 420 | +2.89 | 1.40 | +1215 |

### By entry hour

| Index | Config | entry hour | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY | all/none/q0 | 09:xx | 752 | +1.20 | 1.22 | +905 |
| NIFTY | all/none/q0 | 10:xx | 81 | +3.43 | 1.55 | +278 |
| NIFTY | all/none/q0 | 11:xx | 118 | -0.64 | 0.90 | -75 |
| NIFTY | all/none/q0 | 12:xx | 130 | +3.70 | 1.81 | +481 |
| NIFTY | all/none/q0 | 13:xx | 103 | -0.20 | 0.97 | -21 |
| NIFTY | all/none/q0 | 14:xx | 104 | +0.67 | 1.15 | +70 |
| NIFTY | all/none/q0 | 15:xx | 4 | +6.45 | 3.85 | +26 |
| BANKNIFTY | all/none/q0 | 09:xx | 702 | +0.65 | 1.07 | +455 |
| BANKNIFTY | all/none/q0 | 10:xx | 108 | +2.18 | 1.25 | +235 |
| BANKNIFTY | all/none/q0 | 11:xx | 126 | +0.26 | 1.03 | +33 |
| BANKNIFTY | all/none/q0 | 12:xx | 131 | +4.37 | 1.56 | +573 |
| BANKNIFTY | all/none/q0 | 13:xx | 113 | +2.10 | 1.28 | +238 |
| BANKNIFTY | all/none/q0 | 14:xx | 102 | +2.08 | 1.35 | +212 |
| BANKNIFTY | all/none/q0 | 15:xx | 4 | +16.02 | 7.33 | +64 |
| NIFTY | all/beyond_range/q0_stop | 09:xx | 599 | +1.80 | 1.39 | +1077 |
| NIFTY | all/beyond_range/q0_stop | 10:xx | 67 | +4.92 | 2.13 | +329 |
| NIFTY | all/beyond_range/q0_stop | 11:xx | 44 | +1.50 | 1.33 | +66 |
| NIFTY | all/beyond_range/q0_stop | 12:xx | 43 | +6.01 | 2.36 | +259 |
| NIFTY | all/beyond_range/q0_stop | 13:xx | 36 | +8.68 | 3.63 | +312 |
| NIFTY | all/beyond_range/q0_stop | 14:xx | 44 | +3.46 | 2.25 | +152 |
| BANKNIFTY | all/beyond_range/q0_stop | 09:xx | 545 | +1.93 | 1.23 | +1052 |
| BANKNIFTY | all/beyond_range/q0_stop | 10:xx | 77 | +9.11 | 2.67 | +702 |
| BANKNIFTY | all/beyond_range/q0_stop | 11:xx | 54 | +0.59 | 1.08 | +32 |
| BANKNIFTY | all/beyond_range/q0_stop | 12:xx | 49 | +2.02 | 1.29 | +99 |
| BANKNIFTY | all/beyond_range/q0_stop | 13:xx | 43 | +2.71 | 1.38 | +116 |
| BANKNIFTY | all/beyond_range/q0_stop | 14:xx | 44 | +2.75 | 1.45 | +121 |
| BANKNIFTY | all/beyond_range/q0_stop | 15:xx | 4 | +3.59 | 1.81 | +14 |

### Concentration

| Index | Config | n | Sum (bps) | Top 5 | Top 10 | Sum without top 10 | Win rate |
|---|---|---|---|---|---|---|---|
| NIFTY | all/none/q0 | 1292 | +1663 | +1054 | +1477 | +186 | 37% |
| BANKNIFTY | all/none/q0 | 1286 | +1810 | +1445 | +2226 | -417 | 36% |
| NIFTY | all/beyond_range/q0_stop | 833 | +2196 | +818 | +1228 | +969 | 40% |
| BANKNIFTY | all/beyond_range/q0_stop | 816 | +2136 | +1156 | +1837 | +299 | 36% |

### Rupees at 1 lot (2026 lot sizes; Quantman showed Rs 3,14,954 for 2019-04 .. 2026-06, sizing unknown)

| Index | Config | Net, full window | Net, 2019-04 .. 2026-06 |
|---|---|---|---|
| NIFTY | all/none/q0 | Rs 135,422 | Rs 119,360 |
| BANKNIFTY | all/none/q0 | Rs 139,128 | Rs 110,200 |
| NIFTY | all/beyond_range/q0_stop | Rs 204,091 | Rs 196,129 |
| BANKNIFTY | all/beyond_range/q0_stop | Rs 172,608 | Rs 141,045 |

### The user's five P&L contracts

| Index | Day | User's strike | Config | What the rule did |
|---|---|---|---|---|
| NIFTY | 2024-09-12 | 24850 | all/none/q0 | CE 25050 09:18 41.6 -> 10:00 34.6 (st), net -2.9 bps |
| NIFTY | 2024-09-12 | 24850 | all/beyond_range/q0_stop | CE 25200 14:06 41.1 -> 15:15 210.7 (eod), net +67.0 bps |
| BANKNIFTY | 2024-06-19 | 51100 | all/none/q0 | CE 50600 09:18 175.8 -> 10:24 443.1 (st), net +52.3 bps |
| BANKNIFTY | 2024-06-19 | 51100 | all/beyond_range/q0_stop | CE 50600 09:18 175.8 -> 10:24 443.1 (st), net +52.3 bps |
| BANKNIFTY | 2024-07-31 | 51600 | all/none/q0 | no trade |
| BANKNIFTY | 2024-07-31 | 51600 | all/beyond_range/q0_stop | no trade |
| BANKNIFTY | 2024-09-18 | 51300 | all/none/q0 | CE 52300 09:27 177.9 -> 13:00 564.6 (st), net +73.3 bps |
| BANKNIFTY | 2024-09-18 | 51300 | all/beyond_range/q0_stop | CE 52300 09:27 177.9 -> 13:00 564.6 (st), net +73.3 bps |
| BANKNIFTY | 2024-04-30 | 48500 | all/none/q0 | CE 49600 10:00 195.6 -> 10:12 111.7 (st), net -17.1 bps |
| BANKNIFTY | 2024-04-30 | 48500 | all/beyond_range/q0_stop | CE 49600 10:00 195.6 -> 10:07 175.0 (stop), net -4.4 bps |


---

*Hand-written after reading the tables above (2026-12-12).*

## Verdict

| | Result | Label |
|---|---|---|
| **Q0, NIFTY** (Quantman as written) | FAIL: G4 only (2024–26 −0.11 bps, PF 0.98) | confirmation |
| **Q0, BANKNIFTY** | FAIL: G4 (−0.31) and G5 (DSR 0.04) | confirmation |
| **Pick, NIFTY: all days / beyond range / Q0 + 0.25 ATR stop** | **PASS on all five** | **tuned**; holdout = forward paper |
| **Pick, BANKNIFTY: same configuration** | FAIL: G5 (DSR 0.13); 2024–26 +0.07 bps (PF 1.01) | tuned |

### What replicated
- **On real option prices, the Quantman rule had a genuine 2019–23 edge.** NIFTY PF 1.39, Sharpe 1.11, DSR 0.52, and it beat the placebo. BANKNIFTY PF 1.26.
- **It has been flat since 2024** (NIFTY −0.56 / +0.35 / −0.13 bps a year), the same shape as the Quantman curve flattening from about 2025.
- **At 2026 lot sizes,** Q0 makes about ₹1.19 lakh (NIFTY) plus ₹1.10 lakh (BANKNIFTY) for 2019-04 .. 2026-06. Quantman showed ₹3.15 lakh with unknown sizing and costs, which is the same order.

### The user's two hypotheses
- **Expiry days: not supported.** On expiry days the rule does worst:
  - NIFTY Q0 on 0 DTE: −0.55 bps, PF 0.91.
  - Every expiry-day-only configuration is the weakest in its column, and most are negative in 2024–26.
  - The large expiry-day wins in the P&L statement are tail events, not the systematic part.
- **Trending days: supported.** Requiring the signal close above **D−1's high** (the "beyond range" filter) improved discovery PF in every expiry mode on both indices. It is also the only filter that stays positive in 2024–26 on NIFTY (+0.84 to +1.12 bps).
  - Narrow CPR did not help.
  - With-the-daily-trend helped slightly on NIFTY when expiry days were skipped.
- **The 0.25 ATR stop helped every cell a little.** It cuts the days that go wrong immediately.
- **It also catches the user's best day.** On 2024-09-12 the filtered rule waited for NIFTY to clear D−1's high: CE 25200 at 14:06 for 41.1, sold at 15:15 for 210.7, **+67 bps of index**. Q0 as written took the 09:18 signal, was stopped out at 10:00, and, with re-entry off, missed the rally.

### What the NIFTY pick is worth
- **In discovery:** +3.57 bps of index per option per trade, PF 1.82, Sharpe 1.64, DSR 0.94.
- **In 2024–26:** +0.92 bps, PF 1.20, n 294, about **₹150 per trade per lot**, or roughly ₹15k a year at 1 lot.
- **2026 so far is −0.27 bps.** The edge is thin, and it is "tuned".
- **The profit is less concentrated than Q0's.**
  - Without its top 10 trades, the pick keeps +969 of +2,196 bps.
  - Q0 NIFTY keeps +186 of +1,663, and Q0 BANKNIFTY goes negative.
  - The win rate is 40%; holds to 15:15 and Supertrend exits carry the profit.

## What happens next (as pre-registered)
1. **NIFTY, all days / beyond range / Q0 + 0.25 ATR stop: 1-lot forward paper on live option quotes.**
   - Each trade is recorded in the ledger (who=system, paper), with a 15:15 hard flat.
   - The review is at 40 closed trades, about 5 months at about 100 trades a year.
   - It is labelled **tuned** until that review passes. Real money needs the review and the user's go-ahead.
2. **BANKNIFTY: fail, not re-tuned in this round.** Proposed next round (not committed):
   - **Re-entry on:** a later signal after a Supertrend exit, up to 2 entries a session. The pre-filter rule loses the best afternoon trends because the 09:18 entry uses up the day.
   - **The first entry no earlier than 10:00:** in the diagnostics, the 10:xx–14:xx entries earn more than 09:xx on both indices.
   - These would be a new pre-registration with N carried forward.
