# Market conditions model: walk-forward results (2026-12-02)

Rules committed b1ac284 before this code. Test years 2008-2026, purged yearly retrain, score = average of logistic and shallow boosted trees, baseline = training base rate.

## dd8 (main features)

224 test months 2008-01..2026-08; event rate 26.8%
- Brier skill vs base rate: **-0.162** (95% block bootstrap -0.306 .. +0.065); logistic alone -0.185, trees alone -0.197
- AUC 0.423 (logistic 0.394, trees 0.454)
- Crisis left out: 2008-09 GFC -0.078, 2011 -0.157, 2015-16 -0.145, 2020 Covid -0.150, 2022 hikes/war -0.158, 2026 Hormuz -0.162
- **NO SKILL (fails the committed bar)**

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 83% | 21% | -0.57 |
| 2009 | 12 | 33% | 75% | -1.11 |
| 2010 | 12 | 42% | 35% | -0.26 |
| 2011 | 12 | 58% | 32% | -0.23 |
| 2012 | 12 | 17% | 44% | +0.20 |
| 2013 | 12 | 25% | 20% | +0.07 |
| 2014 | 12 | 0% | 14% | +0.88 |
| 2015 | 12 | 50% | 13% | -0.65 |
| 2016 | 12 | 25% | 24% | -0.01 |
| 2017 | 12 | 0% | 29% | +0.33 |
| 2018 | 12 | 33% | 26% | -0.29 |
| 2019 | 12 | 25% | 26% | -0.02 |
| 2020 | 12 | 25% | 23% | -0.38 |
| 2021 | 12 | 8% | 34% | -0.22 |
| 2022 | 12 | 25% | 13% | -0.22 |
| 2023 | 12 | 0% | 18% | +0.71 |
| 2024 | 12 | 17% | 18% | +0.13 |
| 2025 | 12 | 8% | 15% | +0.24 |
| 2026 | 8 | 38% | 14% | -0.32 |

### dd8 switch test (in NIFTY when P < 0.35, else cash at IN10Y; 0.1% per switch)

- Switch: CAGR 4.0%, max drawdown -44.8%, CAGR/|DD| 0.09; 38 switches; invested 76% of months
- Buy and hold: CAGR 8.3%, max drawdown -47.3%, CAGR/|DD| 0.17
- **FAIL** (switch must beat buy-and-hold on CAGR/|DD|)

## dd8 (extended features)

224 test months 2008-01..2026-08; event rate 26.8%
- Brier skill vs base rate: **-0.135** (95% block bootstrap -0.297 .. +0.113); logistic alone -0.222, trees alone -0.156
- AUC 0.496 (logistic 0.481, trees 0.495)
- Crisis left out: 2008-09 GFC -0.047, 2011 -0.132, 2015-16 -0.117, 2020 Covid -0.135, 2022 hikes/war -0.115, 2026 Hormuz -0.132
- **NO SKILL (fails the committed bar)**

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 83% | 21% | -0.57 |
| 2009 | 12 | 33% | 85% | -1.25 |
| 2010 | 12 | 42% | 62% | -0.26 |
| 2011 | 12 | 58% | 33% | -0.18 |
| 2012 | 12 | 17% | 40% | +0.31 |
| 2013 | 12 | 25% | 20% | +0.02 |
| 2014 | 12 | 0% | 14% | +0.85 |
| 2015 | 12 | 50% | 11% | -0.63 |
| 2016 | 12 | 25% | 23% | -0.07 |
| 2017 | 12 | 0% | 28% | +0.30 |
| 2018 | 12 | 33% | 24% | -0.07 |
| 2019 | 12 | 25% | 31% | +0.02 |
| 2020 | 12 | 25% | 19% | -0.13 |
| 2021 | 12 | 8% | 13% | +0.37 |
| 2022 | 12 | 25% | 17% | -0.52 |
| 2023 | 12 | 0% | 16% | +0.78 |
| 2024 | 12 | 17% | 11% | +0.09 |
| 2025 | 12 | 8% | 17% | +0.23 |
| 2026 | 8 | 38% | 14% | -0.39 |

## up3 (main features)

224 test months 2008-01..2026-08; event rate 62.1%
- Brier skill vs base rate: **-0.345** (95% block bootstrap -0.514 .. -0.126); logistic alone -0.376, trees alone -0.371
- AUC 0.278 (logistic 0.288, trees 0.335)
- Crisis left out: 2008-09 GFC -0.228, 2011 -0.327, 2015-16 -0.331, 2020 Covid -0.357, 2022 hikes/war -0.340, 2026 Hormuz -0.346
- **NO SKILL (fails the committed bar)**

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 25% | 93% | -1.08 |
| 2009 | 12 | 92% | 28% | -1.50 |
| 2010 | 12 | 75% | 65% | +0.13 |
| 2011 | 12 | 33% | 81% | -0.59 |
| 2012 | 12 | 58% | 61% | -0.04 |
| 2013 | 12 | 58% | 72% | -0.35 |
| 2014 | 12 | 100% | 69% | +0.39 |
| 2015 | 12 | 8% | 84% | -0.91 |
| 2016 | 12 | 67% | 73% | -0.51 |
| 2017 | 12 | 92% | 62% | +0.04 |
| 2018 | 12 | 58% | 76% | -0.22 |
| 2019 | 12 | 58% | 70% | +0.16 |
| 2020 | 12 | 83% | 78% | -0.09 |
| 2021 | 12 | 67% | 69% | -0.19 |
| 2022 | 12 | 50% | 80% | -0.42 |
| 2023 | 12 | 92% | 69% | +0.28 |
| 2024 | 12 | 50% | 70% | -0.19 |
| 2025 | 12 | 58% | 78% | -0.15 |
| 2026 | 8 | 50% | 71% | -0.37 |

## up3 (extended features)

224 test months 2008-01..2026-08; event rate 62.1%
- Brier skill vs base rate: **-0.412** (95% block bootstrap -0.609 .. -0.187); logistic alone -0.563, trees alone -0.377
- AUC 0.287 (logistic 0.308, trees 0.331)
- Crisis left out: 2008-09 GFC -0.299, 2011 -0.381, 2015-16 -0.400, 2020 Covid -0.431, 2022 hikes/war -0.405, 2026 Hormuz -0.416
- **NO SKILL (fails the committed bar)**

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 25% | 93% | -1.08 |
| 2009 | 12 | 92% | 18% | -1.90 |
| 2010 | 12 | 75% | 41% | -0.28 |
| 2011 | 12 | 33% | 90% | -0.84 |
| 2012 | 12 | 58% | 68% | -0.00 |
| 2013 | 12 | 58% | 73% | -0.39 |
| 2014 | 12 | 100% | 68% | +0.34 |
| 2015 | 12 | 8% | 84% | -0.91 |
| 2016 | 12 | 67% | 71% | -0.48 |
| 2017 | 12 | 92% | 58% | -0.10 |
| 2018 | 12 | 58% | 79% | -0.15 |
| 2019 | 12 | 58% | 63% | +0.21 |
| 2020 | 12 | 83% | 80% | -0.00 |
| 2021 | 12 | 67% | 83% | -0.33 |
| 2022 | 12 | 50% | 79% | -0.53 |
| 2023 | 12 | 92% | 73% | +0.37 |
| 2024 | 12 | 50% | 71% | -0.29 |
| 2025 | 12 | 58% | 78% | -0.18 |
| 2026 | 8 | 50% | 78% | -0.34 |

## broad3 (main features)

224 test months 2008-01..2026-08; event rate 54.0%
- Brier skill vs base rate: **-0.056** (95% block bootstrap -0.186 .. +0.079); logistic alone -0.099, trees alone -0.141
- AUC 0.543 (logistic 0.535, trees 0.531)
- Crisis left out: 2008-09 GFC -0.053, 2011 -0.046, 2015-16 -0.051, 2020 Covid -0.068, 2022 hikes/war -0.054, 2026 Hormuz -0.049
- **NO SKILL (fails the committed bar)**

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 8% | 45% | -0.32 |
| 2009 | 12 | 75% | 31% | +0.07 |
| 2010 | 12 | 25% | 29% | -0.36 |
| 2011 | 12 | 50% | 23% | -0.24 |
| 2012 | 12 | 50% | 43% | +0.21 |
| 2013 | 12 | 42% | 65% | -0.36 |
| 2014 | 12 | 83% | 52% | +0.16 |
| 2015 | 12 | 83% | 64% | +0.28 |
| 2016 | 12 | 75% | 65% | +0.23 |
| 2017 | 12 | 58% | 59% | +0.18 |
| 2018 | 12 | 17% | 51% | +0.07 |
| 2019 | 12 | 33% | 75% | -0.51 |
| 2020 | 12 | 75% | 66% | +0.16 |
| 2021 | 12 | 67% | 27% | -0.53 |
| 2022 | 12 | 33% | 31% | -0.10 |
| 2023 | 12 | 92% | 52% | +0.12 |
| 2024 | 12 | 50% | 65% | -0.04 |
| 2025 | 12 | 42% | 66% | -0.32 |
| 2026 | 8 | 75% | 51% | -0.22 |

## broad3 (extended features)

224 test months 2008-01..2026-08; event rate 54.0%
- Brier skill vs base rate: **-0.045** (95% block bootstrap -0.167 .. +0.089); logistic alone -0.090, trees alone -0.144
- AUC 0.556 (logistic 0.559, trees 0.531)
- Crisis left out: 2008-09 GFC -0.033, 2011 -0.037, 2015-16 -0.044, 2020 Covid -0.063, 2022 hikes/war -0.039, 2026 Hormuz -0.041
- **NO SKILL (fails the committed bar)**

| Year | Months | Event rate | Mean P | Brier skill |
|---|---|---|---|---|
| 2008 | 12 | 8% | 45% | -0.32 |
| 2009 | 12 | 75% | 25% | -0.10 |
| 2010 | 12 | 25% | 21% | -0.31 |
| 2011 | 12 | 50% | 27% | -0.18 |
| 2012 | 12 | 50% | 44% | +0.20 |
| 2013 | 12 | 42% | 66% | -0.28 |
| 2014 | 12 | 83% | 51% | +0.17 |
| 2015 | 12 | 83% | 57% | +0.24 |
| 2016 | 12 | 75% | 64% | +0.20 |
| 2017 | 12 | 58% | 60% | +0.21 |
| 2018 | 12 | 17% | 53% | +0.03 |
| 2019 | 12 | 33% | 72% | -0.44 |
| 2020 | 12 | 75% | 69% | +0.25 |
| 2021 | 12 | 67% | 32% | -0.35 |
| 2022 | 12 | 33% | 36% | -0.17 |
| 2023 | 12 | 92% | 55% | +0.22 |
| 2024 | 12 | 50% | 70% | -0.12 |
| 2025 | 12 | 42% | 66% | -0.31 |
| 2026 | 8 | 75% | 50% | -0.13 |

## What the models lean on (final fit on all labelled months)

### dd8

Logistic, strongest pushes towards the event: in10y +0.25, brent_vs12 +0.23, brent_r12 +0.22, gold_r3 +0.19, rv3 +0.16, rv1 +0.13
Logistic, strongest pushes against: in10y_chg3 -0.29, gpr_ind_z -0.21, nifty_dd12 -0.21, fii_returning -0.19, gpr_chg3 -0.16, in10y_chg12 -0.15
Trees, permutation importance (Brier): in10y 0.0307, brent_r12 0.0187, in10y_chg3 0.0142, gold_r3 0.0124, nifty_r1 0.0111, gpr_ind_chg3 0.0094, brent_vs12 0.0084, in10y_chg12 0.0077
**Reading at 2026-11: P = 12%** (logistic 9%, trees 14%; base rate 31%)

### up3

Logistic, strongest pushes towards the event: in10y_chg12 +0.31, brent_r3 +0.20, gpr_chg3 +0.17, dxy_r3 +0.16, fii12 +0.16, shock_risk +0.14
Logistic, strongest pushes against: in10y -0.36, brent_r12 -0.25, fii3 -0.22, nifty_r12 -0.17, us10y_chg3 -0.12, spx_r12 -0.09
Trees, permutation importance (Brier): in10y 0.0280, brent_r12 0.0199, in10y_chg12 0.0185, in10y_chg3 0.0088, usdinr_r3 0.0086, brent_r3 0.0080, fii3 0.0069, fii12 0.0068
**Reading at 2026-11: P = 79%** (logistic 79%, trees 79%; base rate 61%)

### broad3

Logistic, strongest pushes towards the event: spx_r12 +0.40, election_next3 +0.23, shock_supply +0.18, brent_r3 +0.17, brent_r1 +0.16, nifty_r1 +0.15
Logistic, strongest pushes against: brent_r12 -0.58, shock_india -0.30, fii_returning -0.23, in10y_chg12 -0.20, fii3 -0.19, gpr_chg3 -0.14
Trees, permutation importance (Brier): brent_r12 0.0657, us10y_chg3 0.0215, fii12 0.0166, spx_r12 0.0159, brent_r1 0.0146, fii3 0.0125, dxy_r3 0.0120, gpr_z 0.0082
**Reading at 2026-11: P = 33%** (logistic 46%, trees 21%; base rate 52%)

