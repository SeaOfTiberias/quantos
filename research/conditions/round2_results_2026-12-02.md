# Market conditions model, round 2 (TUNED): results (2026-12-02)

Rules committed a41d510 before this code (tuning round: 2008-2026 already read, so every number here is labelled tuned; the holdout is forward paper).

## 2a. Small model (7 stationary inputs, logistic) - TUNED

### dd8

224 test months 2008-01..2026-08; event rate 26.8%
- Brier skill vs base rate: **-0.070** (95% block bootstrap -0.159 .. +0.097)
- AUC 0.419
- Crisis left out: 2008-09 GFC +0.008, 2011 -0.065, 2015-16 -0.059, 2020 Covid -0.070, 2022 hikes/war -0.074, 2026 Hormuz -0.066
- **NO SKILL (fails the committed bar)**
- Final-fit coefficients (standardised; sign vs the committed why): fii3 +0.15 BACKWARDS, in10y_chg3 -0.24 BACKWARDS, brent_r12 +0.28 ok, nifty_vs_sma10 -0.04 ok, nifty_r12 -0.01, rv3_z +0.20 ok, gpr_ind_chg3 -0.03 BACKWARDS
- Reading at 2026-11: P = 27% (base rate 31%)

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 83% | 10% | -0.96 |
| 2009 | 12 | 33% | 29% | +0.17 |
| 2010 | 12 | 42% | 34% | -0.09 |
| 2011 | 12 | 58% | 35% | -0.14 |
| 2012 | 12 | 17% | 38% | +0.27 |
| 2013 | 12 | 25% | 33% | +0.22 |
| 2014 | 12 | 0% | 30% | +0.48 |
| 2015 | 12 | 50% | 14% | -0.44 |
| 2016 | 12 | 25% | 30% | +0.14 |
| 2017 | 12 | 0% | 33% | +0.24 |
| 2018 | 12 | 33% | 34% | -0.20 |
| 2019 | 12 | 25% | 36% | +0.04 |
| 2020 | 12 | 25% | 33% | -0.07 |
| 2021 | 12 | 8% | 42% | -0.40 |
| 2022 | 12 | 25% | 30% | +0.01 |
| 2023 | 12 | 0% | 24% | +0.48 |
| 2024 | 12 | 17% | 27% | +0.05 |
| 2025 | 12 | 8% | 21% | +0.21 |
| 2026 | 8 | 38% | 27% | -0.28 |

**dd8 switch test** (in NIFTY when P < 0.35, else cash at IN10Y; 0.1% per switch): switch CAGR 5.3%, max DD -47.3% (ratio 0.11), 60 switches, invested 74%; buy-and-hold CAGR 8.3%, max DD -47.3% (ratio 0.17) -> **FAIL**

### up3

224 test months 2008-01..2026-08; event rate 62.1%
- Brier skill vs base rate: **-0.132** (95% block bootstrap -0.262 .. +0.053)
- AUC 0.410
- Crisis left out: 2008-09 GFC -0.074, 2011 -0.130, 2015-16 -0.098, 2020 Covid -0.145, 2022 hikes/war -0.136, 2026 Hormuz -0.134
- **NO SKILL (fails the committed bar)**
- Final-fit coefficients (standardised; sign vs the committed why): fii3 -0.09 BACKWARDS, in10y_chg3 +0.14 BACKWARDS, brent_r12 -0.15 ok, nifty_vs_sma10 +0.11 ok, nifty_r12 -0.12, rv3_z +0.07 BACKWARDS, gpr_ind_chg3 +0.03 BACKWARDS
- Reading at 2026-11: P = 68% (base rate 61%)

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 25% | 96% | -1.18 |
| 2009 | 12 | 92% | 74% | +0.59 |
| 2010 | 12 | 75% | 64% | -0.01 |
| 2011 | 12 | 33% | 70% | -0.17 |
| 2012 | 12 | 58% | 67% | +0.03 |
| 2013 | 12 | 58% | 70% | -0.05 |
| 2014 | 12 | 100% | 71% | +0.49 |
| 2015 | 12 | 8% | 89% | -1.12 |
| 2016 | 12 | 67% | 66% | +0.08 |
| 2017 | 12 | 92% | 60% | +0.04 |
| 2018 | 12 | 58% | 65% | -0.06 |
| 2019 | 12 | 58% | 62% | +0.08 |
| 2020 | 12 | 83% | 65% | +0.14 |
| 2021 | 12 | 67% | 59% | -0.06 |
| 2022 | 12 | 50% | 67% | -0.07 |
| 2023 | 12 | 92% | 67% | +0.20 |
| 2024 | 12 | 50% | 66% | -0.09 |
| 2025 | 12 | 58% | 72% | -0.03 |
| 2026 | 8 | 50% | 68% | -0.13 |

### broad3

224 test months 2008-01..2026-08; event rate 54.0%
- Brier skill vs base rate: **+0.037** (95% block bootstrap -0.066 .. +0.163)
- AUC 0.602
- Crisis left out: 2008-09 GFC +0.030, 2011 +0.046, 2015-16 +0.040, 2020 Covid +0.035, 2022 hikes/war +0.039, 2026 Hormuz +0.054
- **NO SKILL (fails the committed bar)**
- Final-fit coefficients (standardised; sign vs the committed why): fii3 -0.24, in10y_chg3 +0.05, brent_r12 -0.59, nifty_vs_sma10 +0.22, nifty_r12 +0.08, rv3_z -0.06, gpr_ind_chg3 -0.10
- Reading at 2026-11: P = 53% (base rate 52%)

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 8% | 52% | -0.72 |
| 2009 | 12 | 75% | 57% | +0.52 |
| 2010 | 12 | 25% | 33% | -0.17 |
| 2011 | 12 | 50% | 29% | -0.11 |
| 2012 | 12 | 50% | 43% | -0.00 |
| 2013 | 12 | 42% | 44% | -0.12 |
| 2014 | 12 | 83% | 48% | +0.26 |
| 2015 | 12 | 83% | 70% | +0.44 |
| 2016 | 12 | 75% | 61% | +0.21 |
| 2017 | 12 | 58% | 51% | +0.03 |
| 2018 | 12 | 17% | 52% | +0.09 |
| 2019 | 12 | 33% | 53% | -0.04 |
| 2020 | 12 | 75% | 54% | +0.07 |
| 2021 | 12 | 67% | 30% | -0.46 |
| 2022 | 12 | 33% | 41% | +0.01 |
| 2023 | 12 | 92% | 60% | +0.29 |
| 2024 | 12 | 50% | 59% | -0.11 |
| 2025 | 12 | 42% | 64% | -0.07 |
| 2026 | 8 | 75% | 43% | -0.38 |

## 2b. Strategy x conditions grid - TUNED

Labels read at the month-end before each trade's entry month. Monthly mean net per strategy; cell vs the rest by Welch t on months; split-half = the cell's mean > 0 before and after the strategy's median month.

**Summary:** 60 judged cells; 3 reached t >= 2 (about 1.5 expected by chance); condition edges passing all three rules: darvas_trailing: high vol on.

### e3_overnight (3814 trades, 94 months 2019-02..2026-11, unit bps; all-months mean -6.514)

| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |
|---|---|---|---|---|---|---|---|
| trend on | 66 | -5.836 | -8.111 | +0.39 | -5.541 | -6.150 | - |
| trend off | 28 | -8.111 | -5.836 | -0.39 | -6.497 | -9.510 | - |
| high vol on | 38 | -7.585 | -5.787 | -0.39 | -7.549 | -7.686 | - |
| high vol off | 56 | -5.787 | -7.585 | +0.39 | -3.236 | -7.097 | - |
| FII buying on | 53 | -7.590 | -5.122 | -0.65 | -7.023 | -8.390 | - |
| FII buying off | 41 | -5.122 | -7.590 | +0.65 | -3.446 | -6.194 | - |
| rates rising on | 43 | -6.461 | -6.558 | +0.03 | -7.104 | -5.722 | - |
| rates rising off | 51 | -6.558 | -6.461 | -0.03 | -4.560 | -8.334 | - |
| geopolitics rising on | 46 | -6.877 | -6.166 | -0.18 | -6.362 | -7.392 | - |
| geopolitics rising off | 48 | -6.166 | -6.877 | +0.18 | -5.271 | -7.060 | - |

### orb_18 (2279 trades, 64 months 2021-06..2026-09, unit % of premium; all-months mean -2.093)

| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |
|---|---|---|---|---|---|---|---|
| trend on | 47 | -2.005 | -2.336 | +0.26 | -2.435 | -1.473 | - |
| trend off | 17 | -2.336 | -2.005 | -0.26 | -3.778 | -1.550 | - |
| high vol on | 18 | -4.135 | -1.294 | -2.56 | -4.412 | -3.913 | - |
| high vol off | 46 | -1.294 | -4.135 | +2.56 | -2.111 | -0.402 | - |
| FII buying on | 30 | -1.579 | -2.547 | +0.84 | -2.124 | -0.760 | - |
| FII buying off | 34 | -2.547 | -1.579 | -0.84 | -3.409 | -1.943 | - |
| rates rising on | 33 | -2.515 | -1.644 | -0.77 | -3.065 | -1.552 | - |
| rates rising off | 31 | -1.644 | -2.515 | +0.77 | -1.964 | -1.468 | - |
| geopolitics rising on | 33 | -1.862 | -2.339 | +0.42 | -2.363 | -1.261 | - |
| geopolitics rising off | 31 | -2.339 | -1.862 | -0.42 | -3.103 | -1.710 | - |

### breakout_1010 (1273 trades, 62 months 2021-06..2026-07, unit % of premium; all-months mean +0.918)

| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |
|---|---|---|---|---|---|---|---|
| trend on | 47 | +1.328 | -0.368 | +1.72 | +1.746 | +0.852 | - |
| trend off | 15 | -0.368 | +1.328 | -1.72 | +0.424 | -0.896 | - |
| high vol on | 18 | +0.203 | +1.210 | -1.02 | +0.058 | +0.319 | - |
| high vol off | 44 | +1.210 | +0.203 | +1.02 | +1.988 | +0.357 | - |
| FII buying on | 29 | +1.854 | +0.095 | +1.67 | +2.497 | +0.943 | - |
| FII buying off | 33 | +0.095 | +1.854 | -1.67 | +0.268 | -0.033 | - |
| rates rising on | 33 | +1.665 | +0.067 | +1.59 | +2.491 | +0.221 | - |
| rates rising off | 29 | +0.067 | +1.665 | -1.59 | -0.611 | +0.423 | - |
| geopolitics rising on | 33 | +0.448 | +1.451 | -0.94 | +0.530 | +0.350 | - |
| geopolitics rising off | 29 | +1.451 | +0.448 | +0.94 | +2.820 | +0.340 | - |

### darvas_box_width (2255 trades, 34 months 2023-12..2026-09, unit % of notional; all-months mean -1.228)

| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |
|---|---|---|---|---|---|---|---|
| trend on | 23 | -1.315 | -1.048 | -0.35 | -1.403 | -1.200 | - |
| trend off | 11 | -1.048 | -1.315 | +0.35 | -0.888 | -1.139 | - |
| high vol on | 10 | -0.251 | -1.636 | +2.00 | -0.653 | -0.078 | - |
| high vol off | 24 | -1.636 | -0.251 | -2.00 | -1.416 | -1.943 | - |
| FII buying on | 13 | -1.561 | -1.022 | -0.87 | -1.026 | -2.767 | - |
| FII buying off | 21 | -1.022 | -1.561 | +0.87 | -1.570 | -0.685 | - |
| rates rising on | 13 | -1.066 | -1.329 | +0.43 | -2.215 | -0.721 | - |
| rates rising off | 21 | -1.329 | -1.066 | -0.43 | -1.082 | -1.824 | - |
| geopolitics rising on | 16 | -0.824 | -1.588 | +1.26 | -1.356 | -0.410 | - |
| geopolitics rising off | 18 | -1.588 | -0.824 | -1.26 | -1.230 | -2.036 | - |

### darvas_trailing (2280 trades, 34 months 2023-12..2026-09, unit % of notional; all-months mean -0.482)

| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |
|---|---|---|---|---|---|---|---|
| trend on | 23 | -0.531 | -0.381 | -0.21 | -0.633 | -0.399 | - |
| trend off | 11 | -0.381 | -0.531 | +0.21 | -0.748 | -0.171 | - |
| high vol on | 10 | +0.731 | -0.988 | +2.46 | +0.049 | +1.023 | **EDGE (tuned)** |
| high vol off | 24 | -0.988 | +0.731 | -2.46 | -0.812 | -1.234 | - |
| FII buying on | 13 | -0.632 | -0.390 | -0.39 | -0.319 | -1.336 | - |
| FII buying off | 21 | -0.390 | -0.632 | +0.39 | -1.042 | +0.012 | - |
| rates rising on | 13 | -0.612 | -0.402 | -0.33 | -1.927 | -0.217 | - |
| rates rising off | 21 | -0.402 | -0.612 | +0.33 | -0.388 | -0.430 | - |
| geopolitics rising on | 16 | +0.022 | -0.930 | +1.56 | -0.753 | +0.624 | - |
| geopolitics rising off | 18 | -0.930 | +0.022 | -1.56 | -0.594 | -1.350 | - |

### s7_3_darvas (729 trades, 35 months 2023-07..2026-07, unit % of notional; all-months mean -0.563)

| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |
|---|---|---|---|---|---|---|---|
| trend on | 28 | -0.460 | -0.975 | +0.78 | -0.147 | -0.942 | - |
| trend off | 7 | -0.975 | -0.460 | -0.78 | +nan | -0.975 | - |
| high vol on | 10 | -1.454 | -0.206 | -3.52 | -1.112 | -1.601 | - |
| high vol off | 25 | -0.206 | -1.454 | +3.52 | +0.060 | -0.544 | - |
| FII buying on | 16 | -0.183 | -0.882 | +1.90 | +0.003 | -0.989 | - |
| FII buying off | 19 | -0.882 | -0.183 | -1.90 | -0.634 | -0.948 | - |
| rates rising on | 16 | -0.285 | -0.796 | +1.32 | +0.131 | -0.535 | - |
| rates rising off | 19 | -0.796 | -0.285 | -1.32 | -0.299 | -1.480 | - |
| geopolitics rising on | 17 | -0.832 | -0.308 | -1.36 | -0.012 | -1.405 | - |
| geopolitics rising off | 18 | -0.308 | -0.832 | +1.36 | -0.242 | -0.392 | - |

### ml_factor (236 trades, 13 months 2025-07..2026-07, unit % of notional; all-months mean +0.914)

Fewer than 24 months: reported, not judged.

| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |
|---|---|---|---|---|---|---|---|
| trend on | 8 | -0.826 | +3.697 | -1.25 | -1.793 | +2.075 | not judged |
| trend off | 5 | +3.697 | -0.826 | +1.25 | +nan | +3.697 | not judged |
| high vol on | 5 | +0.552 | +1.140 | -0.15 | -6.924 | +2.420 | not judged |
| high vol off | 8 | +1.140 | +0.552 | +0.15 | -0.767 | +4.318 | not judged |
| FII buying on | 2 | - | - | - | - | - | too few |
| FII buying off | 11 | - | - | - | - | - | too few |
| rates rising on | 10 | +2.339 | -3.839 | +2.46 | -0.782 | +4.420 | not judged |
| rates rising off | 3 | -3.839 | +2.339 | -2.46 | -3.817 | -3.884 | not judged |
| geopolitics rising on | 7 | +2.271 | -0.670 | +0.99 | -1.295 | +3.697 | not judged |
| geopolitics rising off | 6 | -0.670 | +2.271 | -0.99 | -2.042 | +2.075 | not judged |

