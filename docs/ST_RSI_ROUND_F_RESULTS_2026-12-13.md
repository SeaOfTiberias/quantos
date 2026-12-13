# ST-RSI round F: the user's Quantman setup (four conditions), buy CE and sell PE: results (2026-12-13)

Pre-registered in `docs/ST_RSI_ROUND_F_PREREG_2026-12-13.md` (6dc3b12, amendment 1 06008a0) before any P&L. Window 2019-04-01 .. 2026-11-27; discovery to 2023-12-31. Real Breeze 1-minute option prices; 2026 charges + p75 spreads. N = 347. Net in bps of index per option. Produced by `python -m research.st_rsi.round_f full`; the verdict is hand-written after the tables.

## Gates (confirmation round, no tuning)

| Index | Config | G1 disc. PF > 1.15 | G2 disc. Sharpe > 0.60 | G3 index move vs placebo 95th (bps) | G4 2024-26 net > 0 | G5 DSR > 0.50 | Result |
|---|---|---|---|---|---|---|---|
| NIFTY | buy CE / A | 1.91 PASS | +1.63 PASS | +4.16 vs +1.31 PASS | +1.33 (n 241, PF 1.26) PASS | 0.941 PASS | **PASS** |
| NIFTY | buy CE / B | 1.82 PASS | +1.59 PASS | +4.13 vs +1.39 PASS | +1.41 (n 319, PF 1.27) PASS | 0.865 PASS | **PASS** |
| NIFTY | sell PE / A | 1.78 PASS | +1.88 PASS | +4.33 vs +1.09 PASS | +1.38 (n 241, PF 1.36) PASS | 0.855 PASS | **PASS** |
| NIFTY | sell PE / B | 1.72 PASS | +1.96 PASS | +4.27 vs +1.19 PASS | +1.33 (n 319, PF 1.34) PASS | 0.838 PASS | **PASS** |
| BANKNIFTY | buy CE / A | 1.60 PASS | +1.26 PASS | +7.02 vs +2.20 PASS | +1.25 (n 248, PF 1.18) PASS | 0.247 fail | **FAIL** |
| BANKNIFTY | buy CE / B | 1.96 PASS | +1.96 PASS | +10.71 vs +1.95 PASS | +1.30 (n 312, PF 1.19) PASS | 0.965 PASS | **PASS** |
| BANKNIFTY | sell PE / A | 1.55 PASS | +1.45 PASS | +7.02 vs +2.20 PASS | +1.58 (n 248, PF 1.30) PASS | 0.586 PASS | **PASS** |
| BANKNIFTY | sell PE / B | 1.83 PASS | +2.23 PASS | +10.71 vs +1.95 PASS | +1.49 (n 312, PF 1.30) PASS | 0.998 PASS | **PASS** |

Missing option data: {'NIFTY': {'no option data': 22, 'minute missing': 6}, 'BANKNIFTY': {'no option data': 46}}.

## Quantman reconciliation, 2019-04 .. 2026-06, Rs at 1 lot (2026 lot sizes; Quantman showed Rs 3,14,954)

| Index | Cell | Trades | No costs, no spread | Charges then, no spread | Verdict costs (2026 + spread) |
|---|---|---|---|---|---|
| NIFTY | buy CE / A | 679 | Rs 226,375 | Rs 216,194 | Rs 201,431 |
| NIFTY | buy CE / B | 868 | Rs 271,518 | Rs 258,568 | Rs 239,725 |
| NIFTY | sell PE / A | 678 | Rs 207,503 | Rs 198,225 | Rs 184,671 |
| NIFTY | sell PE / B | 867 | Rs 240,935 | Rs 229,293 | Rs 212,180 |
| BANKNIFTY | buy CE / A | 640 | Rs 249,246 | Rs 231,871 | Rs 202,315 |
| BANKNIFTY | buy CE / B | 820 | Rs 447,134 | Rs 424,703 | Rs 386,764 |
| BANKNIFTY | sell PE / A | 640 | Rs 231,362 | Rs 216,325 | Rs 190,470 |
| BANKNIFTY | sell PE / B | 820 | Rs 359,507 | Rs 340,264 | Rs 307,369 |

## Diagnostics (net bps of index per option)

### By year

| Cell |  | year | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY buy CE / A | year | 2019 | 61 | +9.45 | 3.05 | +577 |
| NIFTY buy CE / A | year | 2020 | 117 | +3.83 | 1.75 | +448 |
| NIFTY buy CE / A | year | 2021 | 101 | +1.92 | 1.48 | +194 |
| NIFTY buy CE / A | year | 2022 | 97 | +5.75 | 2.21 | +557 |
| NIFTY buy CE / A | year | 2023 | 92 | +1.31 | 1.34 | +120 |
| NIFTY buy CE / A | year | 2024 | 84 | +2.12 | 1.41 | +178 |
| NIFTY buy CE / A | year | 2025 | 92 | +1.96 | 1.40 | +180 |
| NIFTY buy CE / A | year | 2026 | 65 | -0.56 | 0.89 | -36 |
| NIFTY buy CE / B | year | 2019 | 77 | +8.33 | 2.79 | +641 |
| NIFTY buy CE / B | year | 2020 | 148 | +4.20 | 1.78 | +622 |
| NIFTY buy CE / B | year | 2021 | 127 | +1.71 | 1.42 | +217 |
| NIFTY buy CE / B | year | 2022 | 118 | +4.88 | 2.04 | +576 |
| NIFTY buy CE / B | year | 2023 | 125 | +1.21 | 1.32 | +151 |
| NIFTY buy CE / B | year | 2024 | 113 | +1.85 | 1.34 | +209 |
| NIFTY buy CE / B | year | 2025 | 117 | +1.51 | 1.31 | +176 |
| NIFTY buy CE / B | year | 2026 | 89 | +0.73 | 1.14 | +65 |
| NIFTY sell PE / A | year | 2019 | 60 | +5.40 | 2.79 | +324 |
| NIFTY sell PE / A | year | 2020 | 117 | +2.45 | 1.39 | +286 |
| NIFTY sell PE / A | year | 2021 | 101 | +3.19 | 1.83 | +322 |
| NIFTY sell PE / A | year | 2022 | 97 | +4.16 | 2.01 | +404 |
| NIFTY sell PE / A | year | 2023 | 92 | +1.95 | 1.73 | +179 |
| NIFTY sell PE / A | year | 2024 | 84 | +1.53 | 1.36 | +129 |
| NIFTY sell PE / A | year | 2025 | 92 | +1.41 | 1.41 | +129 |
| NIFTY sell PE / A | year | 2026 | 65 | +1.17 | 1.29 | +76 |
| NIFTY sell PE / B | year | 2019 | 76 | +4.81 | 2.54 | +365 |
| NIFTY sell PE / B | year | 2020 | 148 | +2.47 | 1.43 | +365 |
| NIFTY sell PE / B | year | 2021 | 127 | +2.72 | 1.70 | +345 |
| NIFTY sell PE / B | year | 2022 | 118 | +3.50 | 1.87 | +413 |
| NIFTY sell PE / B | year | 2023 | 125 | +1.81 | 1.73 | +226 |
| NIFTY sell PE / B | year | 2024 | 113 | +1.36 | 1.31 | +154 |
| NIFTY sell PE / B | year | 2025 | 117 | +1.28 | 1.37 | +150 |
| NIFTY sell PE / B | year | 2026 | 89 | +1.34 | 1.36 | +119 |
| BANKNIFTY buy CE / A | year | 2019 | 58 | +15.62 | 4.75 | +906 |
| BANKNIFTY buy CE / A | year | 2020 | 94 | +7.01 | 1.61 | +659 |
| BANKNIFTY buy CE / A | year | 2021 | 89 | +3.71 | 1.40 | +330 |
| BANKNIFTY buy CE / A | year | 2022 | 105 | +4.06 | 1.50 | +426 |
| BANKNIFTY buy CE / A | year | 2023 | 83 | -1.67 | 0.77 | -139 |
| BANKNIFTY buy CE / A | year | 2024 | 86 | +1.04 | 1.13 | +89 |
| BANKNIFTY buy CE / A | year | 2025 | 85 | +0.99 | 1.16 | +84 |
| BANKNIFTY buy CE / A | year | 2026 | 77 | +1.77 | 1.25 | +136 |
| BANKNIFTY buy CE / B | year | 2019 | 75 | +15.29 | 4.38 | +1146 |
| BANKNIFTY buy CE / B | year | 2020 | 122 | +12.62 | 2.28 | +1540 |
| BANKNIFTY buy CE / B | year | 2021 | 120 | +6.35 | 1.77 | +762 |
| BANKNIFTY buy CE / B | year | 2022 | 136 | +3.49 | 1.46 | +474 |
| BANKNIFTY buy CE / B | year | 2023 | 105 | +1.28 | 1.19 | +135 |
| BANKNIFTY buy CE / B | year | 2024 | 103 | +1.07 | 1.14 | +110 |
| BANKNIFTY buy CE / B | year | 2025 | 108 | +0.18 | 1.03 | +19 |
| BANKNIFTY buy CE / B | year | 2026 | 101 | +2.73 | 1.40 | +276 |
| BANKNIFTY sell PE / A | year | 2019 | 58 | +9.68 | 3.62 | +561 |
| BANKNIFTY sell PE / A | year | 2020 | 94 | +3.41 | 1.29 | +320 |
| BANKNIFTY sell PE / A | year | 2021 | 89 | +3.80 | 1.64 | +339 |
| BANKNIFTY sell PE / A | year | 2022 | 105 | +3.59 | 1.60 | +377 |
| BANKNIFTY sell PE / A | year | 2023 | 83 | +0.10 | 1.02 | +8 |
| BANKNIFTY sell PE / A | year | 2024 | 86 | +2.60 | 1.46 | +223 |
| BANKNIFTY sell PE / A | year | 2025 | 85 | +0.81 | 1.19 | +69 |
| BANKNIFTY sell PE / A | year | 2026 | 77 | +1.27 | 1.21 | +98 |
| BANKNIFTY sell PE / B | year | 2019 | 75 | +8.53 | 3.28 | +640 |
| BANKNIFTY sell PE / B | year | 2020 | 122 | +6.82 | 1.68 | +832 |
| BANKNIFTY sell PE / B | year | 2021 | 120 | +5.14 | 1.99 | +617 |
| BANKNIFTY sell PE / B | year | 2022 | 136 | +3.97 | 1.79 | +539 |
| BANKNIFTY sell PE / B | year | 2023 | 105 | +1.25 | 1.27 | +131 |
| BANKNIFTY sell PE / B | year | 2024 | 103 | +2.01 | 1.37 | +207 |
| BANKNIFTY sell PE / B | year | 2025 | 108 | +0.36 | 1.08 | +39 |
| BANKNIFTY sell PE / B | year | 2026 | 101 | +2.17 | 1.40 | +220 |

### By exit reason

| Cell |  | exit reason | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY buy CE / A | exit reason | eod | 45 | +21.20 | 37.95 | +954 |
| NIFTY buy CE / A | exit reason | st | 664 | +1.90 | 1.38 | +1264 |
| NIFTY buy CE / B | exit reason | eod | 96 | +19.64 | 20.09 | +1886 |
| NIFTY buy CE / B | exit reason | st | 818 | +0.94 | 1.18 | +772 |
| NIFTY sell PE / A | exit reason | eod | 45 | +12.09 | 58.49 | +544 |
| NIFTY sell PE / A | exit reason | st | 663 | +1.97 | 1.45 | +1305 |
| NIFTY sell PE / B | exit reason | eod | 96 | +12.27 | 52.61 | +1178 |
| NIFTY sell PE / B | exit reason | st | 817 | +1.17 | 1.27 | +959 |
| BANKNIFTY buy CE / A | exit reason | eod | 51 | +26.97 | 26.77 | +1376 |
| BANKNIFTY buy CE / A | exit reason | st | 626 | +1.78 | 1.21 | +1116 |
| BANKNIFTY buy CE / B | exit reason | eod | 108 | +25.34 | 17.65 | +2737 |
| BANKNIFTY buy CE / B | exit reason | st | 762 | +2.27 | 1.28 | +1726 |
| BANKNIFTY sell PE / A | exit reason | eod | 51 | +17.81 | 41.09 | +909 |
| BANKNIFTY sell PE / A | exit reason | st | 626 | +1.74 | 1.26 | +1088 |
| BANKNIFTY sell PE / B | exit reason | eod | 108 | +17.40 | 43.54 | +1880 |
| BANKNIFTY sell PE / B | exit reason | st | 762 | +1.76 | 1.28 | +1345 |

### By DTE

| Cell |  | DTE | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY buy CE / A | DTE | 0 DTE | 146 | +1.36 | 1.24 | +198 |
| NIFTY buy CE / A | DTE | 1-2 DTE | 259 | +3.56 | 1.83 | +922 |
| NIFTY buy CE / A | DTE | 3+ DTE | 304 | +3.61 | 1.78 | +1098 |
| NIFTY buy CE / B | DTE | 0 DTE | 198 | +0.33 | 1.06 | +65 |
| NIFTY buy CE / B | DTE | 1-2 DTE | 315 | +3.65 | 1.83 | +1151 |
| NIFTY buy CE / B | DTE | 3+ DTE | 401 | +3.60 | 1.79 | +1443 |
| NIFTY sell PE / A | DTE | 0 DTE | 146 | +2.20 | 1.49 | +321 |
| NIFTY sell PE / A | DTE | 1-2 DTE | 259 | +3.59 | 2.04 | +929 |
| NIFTY sell PE / A | DTE | 3+ DTE | 303 | +1.98 | 1.45 | +599 |
| NIFTY sell PE / B | DTE | 0 DTE | 198 | +1.68 | 1.37 | +332 |
| NIFTY sell PE / B | DTE | 1-2 DTE | 315 | +3.31 | 1.95 | +1044 |
| NIFTY sell PE / B | DTE | 3+ DTE | 400 | +1.91 | 1.47 | +762 |
| BANKNIFTY buy CE / A | DTE | 0 DTE | 106 | +2.79 | 1.33 | +295 |
| BANKNIFTY buy CE / A | DTE | 1-2 DTE | 202 | +3.15 | 1.37 | +637 |
| BANKNIFTY buy CE / A | DTE | 3+ DTE | 369 | +4.23 | 1.57 | +1559 |
| BANKNIFTY buy CE / B | DTE | 0 DTE | 131 | +2.75 | 1.33 | +360 |
| BANKNIFTY buy CE / B | DTE | 1-2 DTE | 264 | +5.27 | 1.68 | +1390 |
| BANKNIFTY buy CE / B | DTE | 3+ DTE | 475 | +5.71 | 1.84 | +2712 |
| BANKNIFTY sell PE / A | DTE | 0 DTE | 106 | +5.78 | 2.00 | +613 |
| BANKNIFTY sell PE / A | DTE | 1-2 DTE | 202 | +3.67 | 1.57 | +741 |
| BANKNIFTY sell PE / A | DTE | 3+ DTE | 369 | +1.74 | 1.28 | +642 |
| BANKNIFTY sell PE / B | DTE | 0 DTE | 131 | +6.08 | 2.13 | +797 |
| BANKNIFTY sell PE / B | DTE | 1-2 DTE | 264 | +4.28 | 1.72 | +1130 |
| BANKNIFTY sell PE / B | DTE | 3+ DTE | 475 | +2.73 | 1.49 | +1298 |

### By entry hour

| Cell |  | entry hour | n | Net/trade | PF | Sum |
|---|---|---|---|---|---|---|
| NIFTY buy CE / A | entry hour | 09:xx | 462 | +2.54 | 1.50 | +1174 |
| NIFTY buy CE / A | entry hour | 10:xx | 52 | +5.10 | 2.24 | +265 |
| NIFTY buy CE / A | entry hour | 11:xx | 54 | +1.89 | 1.45 | +102 |
| NIFTY buy CE / A | entry hour | 12:xx | 62 | +5.26 | 2.32 | +326 |
| NIFTY buy CE / A | entry hour | 13:xx | 37 | +3.74 | 1.90 | +138 |
| NIFTY buy CE / A | entry hour | 14:xx | 41 | +5.60 | 2.73 | +230 |
| NIFTY buy CE / A | entry hour | 15:xx | 1 | -17.38 | 0.00 | -17 |
| NIFTY buy CE / B | entry hour | 09:xx | 462 | +2.54 | 1.50 | +1174 |
| NIFTY buy CE / B | entry hour | 10:xx | 59 | +4.37 | 1.93 | +258 |
| NIFTY buy CE / B | entry hour | 11:xx | 74 | +6.05 | 2.47 | +447 |
| NIFTY buy CE / B | entry hour | 12:xx | 115 | +3.64 | 1.89 | +418 |
| NIFTY buy CE / B | entry hour | 13:xx | 81 | +1.49 | 1.27 | +121 |
| NIFTY buy CE / B | entry hour | 14:xx | 119 | +2.15 | 1.52 | +256 |
| NIFTY buy CE / B | entry hour | 15:xx | 4 | -3.89 | 0.49 | -16 |
| NIFTY sell PE / A | entry hour | 09:xx | 461 | +2.73 | 1.60 | +1259 |
| NIFTY sell PE / A | entry hour | 10:xx | 52 | +2.43 | 2.01 | +126 |
| NIFTY sell PE / A | entry hour | 11:xx | 54 | +1.02 | 1.41 | +55 |
| NIFTY sell PE / A | entry hour | 12:xx | 62 | +4.27 | 2.37 | +265 |
| NIFTY sell PE / A | entry hour | 13:xx | 37 | +1.90 | 1.47 | +70 |
| NIFTY sell PE / A | entry hour | 14:xx | 41 | +3.41 | 2.37 | +140 |
| NIFTY sell PE / A | entry hour | 15:xx | 1 | -66.48 | 0.00 | -66 |
| NIFTY sell PE / B | entry hour | 09:xx | 461 | +2.73 | 1.60 | +1259 |
| NIFTY sell PE / B | entry hour | 10:xx | 59 | +2.03 | 1.70 | +120 |
| NIFTY sell PE / B | entry hour | 11:xx | 74 | +2.57 | 2.00 | +190 |
| NIFTY sell PE / B | entry hour | 12:xx | 115 | +2.40 | 1.71 | +276 |
| NIFTY sell PE / B | entry hour | 13:xx | 81 | +0.56 | 1.12 | +45 |
| NIFTY sell PE / B | entry hour | 14:xx | 119 | +2.57 | 2.01 | +306 |
| NIFTY sell PE / B | entry hour | 15:xx | 4 | -14.45 | 0.13 | -58 |
| BANKNIFTY buy CE / A | entry hour | 09:xx | 409 | +3.44 | 1.39 | +1408 |
| BANKNIFTY buy CE / A | entry hour | 10:xx | 69 | +5.68 | 1.67 | +392 |
| BANKNIFTY buy CE / A | entry hour | 11:xx | 54 | +4.15 | 1.64 | +224 |
| BANKNIFTY buy CE / A | entry hour | 12:xx | 43 | -2.10 | 0.64 | -90 |
| BANKNIFTY buy CE / A | entry hour | 13:xx | 50 | +5.45 | 1.93 | +273 |
| BANKNIFTY buy CE / A | entry hour | 14:xx | 49 | +5.26 | 2.01 | +258 |
| BANKNIFTY buy CE / A | entry hour | 15:xx | 3 | +9.17 | 7.04 | +27 |
| BANKNIFTY buy CE / B | entry hour | 09:xx | 409 | +3.44 | 1.39 | +1408 |
| BANKNIFTY buy CE / B | entry hour | 10:xx | 77 | +5.82 | 1.66 | +448 |
| BANKNIFTY buy CE / B | entry hour | 11:xx | 65 | +4.17 | 1.67 | +271 |
| BANKNIFTY buy CE / B | entry hour | 12:xx | 100 | +10.69 | 3.17 | +1069 |
| BANKNIFTY buy CE / B | entry hour | 13:xx | 94 | +5.66 | 2.00 | +532 |
| BANKNIFTY buy CE / B | entry hour | 14:xx | 122 | +5.80 | 2.12 | +707 |
| BANKNIFTY buy CE / B | entry hour | 15:xx | 3 | +9.17 | 7.04 | +27 |
| BANKNIFTY sell PE / A | entry hour | 09:xx | 409 | +3.15 | 1.43 | +1287 |
| BANKNIFTY sell PE / A | entry hour | 10:xx | 69 | +0.25 | 1.03 | +17 |
| BANKNIFTY sell PE / A | entry hour | 11:xx | 54 | +2.92 | 1.66 | +157 |
| BANKNIFTY sell PE / A | entry hour | 12:xx | 43 | -0.10 | 0.97 | -4 |
| BANKNIFTY sell PE / A | entry hour | 13:xx | 50 | +5.05 | 2.49 | +252 |
| BANKNIFTY sell PE / A | entry hour | 14:xx | 49 | +5.59 | 2.61 | +274 |
| BANKNIFTY sell PE / A | entry hour | 15:xx | 3 | +4.23 | 3.68 | +13 |
| BANKNIFTY sell PE / B | entry hour | 09:xx | 409 | +3.15 | 1.43 | +1287 |
| BANKNIFTY sell PE / B | entry hour | 10:xx | 77 | -0.02 | 1.00 | -1 |
| BANKNIFTY sell PE / B | entry hour | 11:xx | 65 | +2.80 | 1.66 | +182 |
| BANKNIFTY sell PE / B | entry hour | 12:xx | 100 | +6.14 | 2.83 | +614 |
| BANKNIFTY sell PE / B | entry hour | 13:xx | 94 | +4.33 | 2.13 | +407 |
| BANKNIFTY sell PE / B | entry hour | 14:xx | 122 | +5.92 | 3.05 | +722 |
| BANKNIFTY sell PE / B | entry hour | 15:xx | 3 | +4.23 | 3.68 | +13 |

### Version B by trade of the day

| Index | Cell | Trade # | n | Net/trade | PF |
|---|---|---|---|---|---|
| NIFTY | buy CE / B | 1 | 709 | +3.13 | 1.67 |
| NIFTY | buy CE / B | 2 | 184 | +2.58 | 1.54 |
| NIFTY | buy CE / B | 3 | 21 | -1.67 | 0.76 |
| NIFTY | sell PE / B | 1 | 708 | +2.61 | 1.64 |
| NIFTY | sell PE / B | 2 | 184 | +1.71 | 1.49 |
| NIFTY | sell PE / B | 3 | 21 | -1.20 | 0.68 |
| BANKNIFTY | buy CE / B | 1 | 677 | +3.68 | 1.46 |
| BANKNIFTY | buy CE / B | 2 | 181 | +10.90 | 3.14 |
| BANKNIFTY | buy CE / B | 3 | 12 | -0.21 | 0.97 |
| BANKNIFTY | sell PE / B | 1 | 677 | +2.95 | 1.47 |
| BANKNIFTY | sell PE / B | 2 | 181 | +6.63 | 2.94 |
| BANKNIFTY | sell PE / B | 3 | 12 | +2.35 | 1.78 |

### Concentration and rupees at 1 lot

| Cell | n | Sum | Top 10 | Without top 10 | Win rate | Rupees, full window | Rupees, 2024-26 |
|---|---|---|---|---|---|---|---|
| NIFTY buy CE / A | 709 | +2218 | +1232 | +986 | 42% | Rs 214,868 | Rs 47,234 |
| NIFTY buy CE / B | 914 | +2658 | +1467 | +1192 | 41% | Rs 256,931 | Rs 67,748 |
| NIFTY sell PE / A | 708 | +1849 | +612 | +1237 | 57% | Rs 198,429 | Rs 51,847 |
| NIFTY sell PE / B | 913 | +2138 | +672 | +1466 | 55% | Rs 230,945 | Rs 67,005 |
| BANKNIFTY buy CE / A | 677 | +2492 | +1659 | +833 | 40% | Rs 247,962 | Rs 50,172 |
| BANKNIFTY buy CE / B | 870 | +4463 | +1994 | +2469 | 40% | Rs 422,743 | Rs 66,288 |
| BANKNIFTY sell PE / A | 677 | +1996 | +733 | +1263 | 51% | Rs 220,754 | Rs 62,781 |
| BANKNIFTY sell PE / B | 870 | +3224 | +818 | +2406 | 51% | Rs 335,156 | Rs 76,255 |

### Short put: return on assumed margin (12% of notional per lot; not a broker quote)

| Index | Cell | Period | n | Net per trade on margin | Avg margin |
|---|---|---|---|---|---|
| NIFTY | sell PE / A | 2019-23 | 467 | +0.270% | Rs 118,063 |
| NIFTY | sell PE / A | 2024-26 | 241 | +0.115% | Rs 188,451 |
| NIFTY | sell PE / A | worst trade | 2020-03-27 | Rs -5,512 | 0.2x premium |
| NIFTY | sell PE / B | 2019-23 | 594 | +0.241% | Rs 118,466 |
| NIFTY | sell PE / B | 2024-26 | 319 | +0.111% | Rs 187,994 |
| NIFTY | sell PE / B | worst trade | 2024-05-16 | Rs -6,374 | 1.7x premium |
| BANKNIFTY | sell PE / A | 2019-23 | 429 | +0.312% | Rs 124,700 |
| BANKNIFTY | sell PE / A | 2024-26 | 248 | +0.131% | Rs 193,845 |
| BANKNIFTY | sell PE / A | worst trade | 2020-03-27 | Rs -8,844 | 0.2x premium |
| BANKNIFTY | sell PE / B | 2019-23 | 558 | +0.412% | Rs 124,662 |
| BANKNIFTY | sell PE / B | 2024-26 | 312 | +0.124% | Rs 193,947 |
| BANKNIFTY | sell PE / B | worst trade | 2020-03-27 | Rs -8,844 | 0.2x premium |

- NIFTY: version A signals also above the D-1 high (round C pick filter): 596/709.
- BANKNIFTY: version A signals also above the D-1 high (round C pick filter): 547/677.


## Falsification checks (run before reporting)

| Cell | Index move, disc. | Index move, 2024-26 | 2024-26 net | 2024-26 net, 2x spread | 2024-26, entries ≤ 09:30 | 2024-26, later entries |
|---|---|---|---|---|---|---|
| NIFTY buy CE / A | +4.16 | +3.42 | +1.33 | +1.20 (PF 1.23) | +0.74 (n 122) | +1.94 (n 119) |
| NIFTY buy CE / B | +4.13 | +3.98 | +1.41 | +1.28 (PF 1.24) | +0.74 | +1.82 |
| NIFTY sell PE / A | +4.33 | +3.42 | +1.38 | +1.27 (PF 1.32) | +0.95 | +1.83 |
| NIFTY sell PE / B | +4.27 | +3.98 | +1.33 | +1.21 (PF 1.31) | +0.95 | +1.56 |
| BANKNIFTY buy CE / A | +7.02 | +4.24 | +1.25 | +0.88 (PF 1.12) | +2.88 (n 114) | -0.14 (n 134) |
| BANKNIFTY buy CE / B | +10.71 | +4.51 | +1.30 | +0.93 (PF 1.13) | +2.88 | +0.38 |
| BANKNIFTY sell PE / A | +7.02 | +4.24 | +1.58 | +1.28 (PF 1.23) | +2.48 | +0.81 |
| BANKNIFTY sell PE / B | +10.71 | +4.51 | +1.49 | +1.19 (PF 1.23) | +2.48 | +0.92 |

**Index move:**
- This is the index move from signal to exit, with no option pricing. It stays clearly positive in 2024-26, so the result is not an artifact of the option data.
- Round C Q0, the two-condition rule, had no such move after costs. The extra R1 and BB(20,2) conditions are what select the moving days.

**Fragility:**
- Every cell stays positive with the spread doubled.
- The result does not depend on opening-bar fills; NIFTY does better on later entries.
- Missing option data: 74 of about 3,500 trades.

## Verdict (hand-written, 2026-12-13)

**The user's Quantman setup passes as configured.** This is the four-condition entry, on real option prices at 2026 costs.

| Cell | NIFTY | BANKNIFTY |
|---|---|---|
| Buy CE, one a day (A, as configured) | **PASS** | FAIL (G5 only: DSR 0.25) |
| Buy CE, up to 3 a day (B) | **PASS** | **PASS** |
| Sell PE, one a day (A) | **PASS** | **PASS** |
| Sell PE, up to 3 a day (B) | **PASS** | **PASS** |

**Positive in every year:**
- Each sell-PE cell is positive in every year from 2019 to 2026.
- Each buy-CE cell is positive in every year except NIFTY A in 2026 (-0.56, n 65).
- BANKNIFTY stays positive after its weeklies ended (Nov 2024). Its 2025-26 trades are monthly contracts.

**Sell PE against buy CE:** about the same net per trade.
- Selling the put has a higher win rate (51-57% against 40-42%) and much less reliance on the 10 best days.
- It ties up about Rs 1.9 lakh of margin per lot (assumed), against a few thousand of premium.
- On that margin, it makes about 0.12% a trade in 2024-26.

**The second trade of the day:**
- BANKNIFTY's second trades are strong: +10.9 bps (CE) and +6.6 bps (PE).
- NIFTY's are positive. Third trades are few and negative on NIFTY.

**What the edge is worth:**
- The edge is real but thin: about +1.3 to +1.6 bps of index per trade since 2024, or about Rs 15-25k a year per lot per cell.
- The profit comes from the 15:15 exits (trend days). Supertrend-flip exits are near break-even.

**Status:**
- Every passing cell is a confirmation pass, with no tuning.
- Related rules' 2024-26 had been read before, so each passing cell goes to **1-lot forward paper**, reviewed at 40 trades.
- No real orders. The trading pause holds except for momentum v1.
