# ATR-30m-VWAP-v2, NIFTY and BANKNIFTY futures: results (2026-12-06)

Rules, bar and grid: `docs/ATR_30M_VWAP_PREREG_2026-12-06.md` (revision 3, committed bbcd158 before this run). Code: `research/atr_vwap/engine.py`, `run.py`. Index 5-minute bars from Fyers; VWAP weighted by the continuous front-month future's 5-minute volume (Fyers, fetched 2026-12-06). P&L in bps of the index at entry; costs at 2026 rates on every trade plus slippage (1 bp in, 1 bp out, 2 bps on stops). Window 2019-01-21 .. 2026-11-30.

## Stage A: the rule as written (B0, 30-minute bars), whole window

**Stage A, B0: FAIL**

| Test | Value | |
|---|---|---|
| R1 edge | PF 0.87, Sharpe -0.84 (n 2152, net -2.83 bps/trade) | fail |
| R2 each index | NIFTY PF 0.84 (n 1057, net -2.82); BANKNIFTY PF 0.88 (n 1095, net -2.85) | fail |
| R3 halves (split 2022-12-23) | PF 0.99 / 0.71 | fail |
| R4 2x costs | PF 0.58, net -11.22 bps/trade | fail |
| R5 beats Alpha 50 (95 months) | Sharpe -0.82 vs +0.91; vol-matched CAGR -20.0% vs +20.4% (x5.0) | fail |
| R6 placebo | net -2.83 vs placebo 95th pct -5.13 (mean -6.39) | PASS |
| R7 deflated Sharpe (N 112) | DSR 0.000 (monthly SR -0.238) | fail |

Not graded: Rs 10 lakh, one lot each (2026 lot sizes): ends Rs 0.42 lakh, CAGR -33.1%, max drawdown 105.9%. Unlevered (1x notional per index) CAGR -3.89% vs Alpha 50 +20.4%.

### Diagnosis of B0 (whole window, reported, no verdict)

- Gross +5.55 bps/trade; costs 8.39 bps/trade (charges at 2026 rates plus slippage); net -2.83.

| Exit | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| stop | 721 | -35.21 | -44.26 | 0.00 | 0% |
| vwap | 425 | -13.47 | -21.52 | 0.07 | 9% |
| eod | 1006 | +42.81 | +34.75 | 10.41 | 73% |

| Signal bar close | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| 09:45 | 459 | +8.61 | +0.27 | 1.01 | 32% |
| 10:15 | 291 | -3.67 | -12.09 | 0.53 | 27% |
| 10:45 | 264 | +7.31 | -1.07 | 0.95 | 39% |
| 11:15 | 169 | +0.59 | -7.89 | 0.69 | 33% |
| 11:45 | 170 | +4.64 | -3.78 | 0.82 | 38% |
| 12:15 | 140 | +10.38 | +1.96 | 1.10 | 43% |
| 12:45 | 161 | +16.37 | +8.00 | 1.43 | 44% |
| 13:15 | 122 | +10.24 | +1.84 | 1.09 | 46% |
| 13:45 | 118 | +2.95 | -5.46 | 0.72 | 37% |
| 14:15 | 127 | +0.83 | -7.57 | 0.63 | 33% |
| 14:45 | 131 | +3.48 | -4.77 | 0.66 | 40% |

| Side | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| long | 951 | +5.82 | -2.55 | 0.88 | 37% |
| short | 1201 | +5.35 | -3.06 | 0.86 | 35% |

| Index | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| BANKNIFTY | 1095 | +5.54 | -2.85 | 0.88 | 35% |
| NIFTY | 1057 | +5.57 | -2.82 | 0.84 | 37% |

| Year | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| 2019 | 275 | +10.24 | +1.71 | 1.09 | 41% |
| 2020 | 252 | +12.19 | +3.61 | 1.12 | 38% |
| 2021 | 265 | +6.60 | -1.80 | 0.92 | 40% |
| 2022 | 248 | +4.79 | -3.57 | 0.84 | 38% |
| 2023 | 282 | +1.42 | -6.98 | 0.63 | 33% |
| 2024 | 277 | +4.44 | -3.90 | 0.81 | 32% |
| 2025 | 301 | -1.51 | -9.81 | 0.47 | 31% |
| 2026 | 252 | +7.75 | -0.44 | 0.97 | 36% |

| Weekday | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| Mon | 408 | +11.29 | +2.95 | 1.16 | 40% |
| Tue | 433 | +0.91 | -7.49 | 0.67 | 32% |
| Wed | 435 | +6.99 | -1.38 | 0.93 | 34% |
| Thu | 421 | +3.99 | -4.42 | 0.79 | 37% |
| Fri | 447 | +5.01 | -3.39 | 0.85 | 37% |

| Day | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| monthly expiry day | 107 | +0.04 | -8.47 | 0.67 | 38% |
| other | 2045 | +5.84 | -2.54 | 0.88 | 36% |

| Gap/ATR tercile (0.13, 0.28) | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| small | 717 | +9.29 | +0.94 | 1.05 | 38% |
| mid | 717 | +3.84 | -4.57 | 0.80 | 34% |
| large | 718 | +3.53 | -4.86 | 0.77 | 35% |

| ATR % of price tercile (1.09%, 1.45%) | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| low | 717 | +6.13 | -2.19 | 0.85 | 37% |
| mid | 717 | +3.75 | -4.65 | 0.77 | 34% |
| high | 718 | +6.78 | -1.65 | 0.94 | 37% |

**Excursions (ATR units):**

- Mean MFE 0.31, mean MAE 0.16.
- Stopped trades that later reached +1 ATR their way by 15:15: 12 of 721 (2%). A high share means the stop is too tight.
- VWAP and EOD exits gave back a median 66% of their best move (mean MFE 0.41 ATR).

### Replication check (B0 at 30 minutes vs the TradingView trade lists; tests the engine)

| Index | TV trades in window | ours | same day + side | same day + side + signal bar |
|---|---|---|---|---|
| NIFTY | 729 (from 2021-07-28) | 735 | 671 (92%) | 503 (69%) |
| BANKNIFTY | 953 (from 2020-01-02) | 956 | 782 (82%) | 462 (48%) |

TradingView's entries are stamped with the signal bar's start (09:15 = the 09:15-09:45 bar). TradingView's 31 NIFTY overnight holds re-enter differently, so some mismatch is expected there.

## Round B1: 144 configurations, picked on in-sample (to 2023-12-31) only

3 of 144 configurations pass R1-R4 in-sample with at least 150 trades.

| Config (k / exits / last checkpoint / trend / bars) | n | gross | net | PF | Sharpe | PF 2x | each index PF>1 | halves PF>1 |
|---|---|---|---|---|---|---|---|---|
| k0.8/a/12:45/none/15m | 188 | +19.97 | +11.45 | 1.46 | +0.72 | 1.10 | yes | yes |
| k0.8/c/12:45/none/15m | 188 | +19.16 | +10.56 | 1.41 | +0.66 | 1.06 | yes | yes |
| k0.8/a/12:45/none/30m | 181 | +16.48 | +7.93 | 1.33 | +0.59 | 0.98 | yes | yes |
| k0.8/a/12:45/none/5m | 206 | +16.14 | +7.67 | 1.31 | +0.54 | 0.97 | yes | yes |
| k0.8/b/12:45/none/15m | 188 | +17.38 | +9.18 | 1.32 | +0.54 | 1.03 | yes | yes |
| k0.8/b/12:45/none/30m | 181 | +15.69 | +7.47 | 1.28 | +0.52 | 0.98 | yes | yes |
| k0.8/c/12:45/none/30m | 181 | +15.46 | +6.86 | 1.27 | +0.51 | 0.94 | yes | yes |
| k0.8/a/14:45/none/5m | 439 | +12.25 | +3.78 | 1.17 | +0.48 | 0.83 | yes | no |
| k0.8/a/14:45/none/15m | 413 | +12.40 | +3.92 | 1.18 | +0.48 | 0.83 | yes | no |
| k0.6/b/12:45/none/30m | 406 | +12.53 | +4.34 | 1.17 | +0.47 | 0.87 | yes | no |
| k0.6/b/12:45/none/15m | 435 | +12.31 | +4.16 | 1.17 | +0.47 | 0.86 | yes | no |
| k0.6/b/14:45/none/5m | 818 | +10.72 | +2.56 | 1.11 | +0.45 | 0.80 | yes | no |
| k0.8/c/12:45/none/5m | 206 | +14.97 | +6.36 | 1.24 | +0.44 | 0.93 | yes | yes |
| k0.8/b/12:45/none/5m | 206 | +14.92 | +6.76 | 1.25 | +0.44 | 0.96 | yes | yes |
| k0.8/b/14:45/none/5m | 439 | +12.00 | +3.80 | 1.16 | +0.44 | 0.85 | yes | yes |
| k0.8/c/14:45/none/15m | 413 | +12.04 | +3.52 | 1.16 | +0.42 | 0.82 | no | no |
| k0.6/b/12:45/none/5m | 468 | +11.58 | +3.44 | 1.14 | +0.41 | 0.84 | yes | no |
| k0.8/c/14:45/none/5m | 439 | +11.70 | +3.16 | 1.14 | +0.40 | 0.81 | yes | no |
| k0.8/a/14:45/none/30m | 387 | +11.20 | +2.70 | 1.13 | +0.36 | 0.78 | yes | no |
| k0.8/b/12:45/trend/5m | 106 | +14.93 | +6.80 | 1.27 | +0.35 | 0.96 | yes | yes |
| k0.8/a/12:45/trend/5m | 106 | +14.59 | +6.10 | 1.25 | +0.33 | 0.92 | yes | yes |
| k0.6/b/14:45/trend/5m | 389 | +10.58 | +2.44 | 1.12 | +0.33 | 0.78 | yes | no |
| k0.8/a/12:45/trend/15m | 101 | +14.38 | +5.86 | 1.24 | +0.31 | 0.91 | yes | yes |
| k0.8/c/14:45/none/30m | 387 | +10.72 | +2.20 | 1.10 | +0.29 | 0.77 | no | no |
| k0.8/d/12:45/none/15m | 188 | +13.73 | +5.33 | 1.16 | +0.28 | 0.92 | yes | yes |
| k0.6/b/14:45/none/30m | 722 | +9.87 | +1.67 | 1.07 | +0.28 | 0.77 | yes | no |
| k0.6/b/14:45/none/15m | 766 | +9.82 | +1.65 | 1.07 | +0.28 | 0.77 | yes | no |
| k0.6/d/12:45/none/15m | 435 | +11.13 | +2.76 | 1.09 | +0.28 | 0.84 | yes | no |
| k0.8/b/12:45/trend/15m | 101 | +13.48 | +5.30 | 1.20 | +0.27 | 0.91 | yes | yes |
| k0.8/c/12:45/trend/5m | 106 | +13.50 | +4.87 | 1.19 | +0.26 | 0.88 | yes | yes |
| k0.8/c/12:45/trend/15m | 101 | +13.48 | +4.87 | 1.19 | +0.25 | 0.88 | yes | yes |
| k0.8/b/14:45/trend/5m | 211 | +10.88 | +2.72 | 1.12 | +0.24 | 0.80 | yes | yes |
| k0.6/c/14:45/none/5m | 818 | +9.81 | +1.27 | 1.06 | +0.24 | 0.74 | no | no |
| k0.6/d/14:45/none/5m | 818 | +9.78 | +1.47 | 1.06 | +0.23 | 0.78 | yes | no |
| k0.6/d/14:45/trend/5m | 389 | +9.95 | +1.65 | 1.07 | +0.19 | 0.77 | yes | no |
| k0.8/d/12:45/none/30m | 181 | +11.34 | +2.96 | 1.09 | +0.18 | 0.85 | yes | no |
| k0.8/b/14:45/none/15m | 413 | +9.87 | +1.65 | 1.07 | +0.18 | 0.78 | yes | no |
| k0.6/c/12:45/none/5m | 468 | +9.95 | +1.34 | 1.05 | +0.17 | 0.77 | no | no |
| k0.6/d/12:45/none/5m | 468 | +10.00 | +1.61 | 1.05 | +0.17 | 0.81 | yes | no |
| k0.6/b/12:45/trend/15m | 217 | +9.99 | +1.83 | 1.08 | +0.16 | 0.78 | no | no |
| k0.6/a/14:45/none/5m | 818 | +9.18 | +0.76 | 1.04 | +0.15 | 0.72 | no | no |
| k0.6/c/12:45/none/15m | 435 | +9.80 | +1.19 | 1.05 | +0.15 | 0.76 | no | no |
| k0.8/b/12:45/trend/30m | 99 | +10.98 | +2.78 | 1.10 | +0.14 | 0.84 | yes | yes |
| k0.6/d/14:45/none/15m | 766 | +9.21 | +0.90 | 1.03 | +0.14 | 0.76 | no | no |
| k0.8/d/14:45/none/5m | 439 | +9.48 | +1.17 | 1.04 | +0.12 | 0.78 | yes | no |
| k0.8/a/12:45/trend/30m | 99 | +10.68 | +2.11 | 1.08 | +0.12 | 0.80 | yes | no |
| k0.6/d/12:45/none/30m | 406 | +9.42 | +1.05 | 1.03 | +0.10 | 0.79 | yes | no |
| k0.8/a/14:45/trend/15m | 201 | +9.50 | +1.03 | 1.05 | +0.10 | 0.72 | yes | no |
| k0.8/d/12:45/none/5m | 206 | +9.81 | +1.43 | 1.04 | +0.08 | 0.82 | no | yes |
| k0.6/b/12:45/trend/30m | 204 | +9.23 | +1.03 | 1.04 | +0.08 | 0.77 | yes | yes |
| k0.6/b/12:45/trend/5m | 227 | +8.95 | +0.82 | 1.04 | +0.08 | 0.74 | no | no |
| k0.6/b/14:45/trend/15m | 377 | +8.65 | +0.49 | 1.02 | +0.06 | 0.71 | yes | no |
| k0.8/b/14:45/none/30m | 387 | +8.78 | +0.54 | 1.02 | +0.06 | 0.74 | yes | no |
| k0.6/a/12:45/none/5m | 468 | +8.91 | +0.47 | 1.02 | +0.06 | 0.73 | no | no |
| k0.8/c/12:45/trend/30m | 99 | +9.62 | +0.99 | 1.04 | +0.05 | 0.77 | yes | no |
| k0.8/c/14:45/trend/15m | 201 | +9.05 | +0.53 | 1.02 | +0.05 | 0.71 | yes | no |
| k0.6/a/12:45/none/15m | 435 | +8.82 | +0.34 | 1.01 | +0.04 | 0.73 | no | no |
| k0.8/a/14:45/trend/5m | 211 | +8.92 | +0.43 | 1.02 | +0.04 | 0.71 | no | no |
| k0.6/c/14:45/none/15m | 766 | +8.74 | +0.21 | 1.01 | +0.04 | 0.71 | yes | no |
| k0.8/d/14:45/none/15m | 413 | +8.59 | +0.27 | 1.01 | +0.03 | 0.75 | no | no |
| k0.6/b/14:45/trend/30m | 355 | +8.16 | -0.02 | 1.00 | -0.00 | 0.70 | no | no |
| k0.6/d/14:45/none/30m | 722 | +8.22 | -0.08 | 1.00 | -0.01 | 0.73 | no | no |
| k0.6/c/14:45/trend/5m | 389 | +8.43 | -0.10 | 1.00 | -0.01 | 0.69 | no | no |
| k0.8/c/14:45/trend/5m | 211 | +8.37 | -0.18 | 0.99 | -0.02 | 0.70 | no | no |
| k0.4/d/14:45/none/15m | 1403 | +8.16 | -0.16 | 0.99 | -0.03 | 0.73 | no | no |
| k0.6/a/14:45/trend/5m | 389 | +8.13 | -0.28 | 0.99 | -0.04 | 0.67 | no | no |
| k0.4/d/12:45/none/15m | 1046 | +8.09 | -0.27 | 0.99 | -0.05 | 0.75 | no | no |
| k0.6/a/14:45/none/15m | 766 | +8.19 | -0.27 | 0.99 | -0.05 | 0.69 | no | no |
| k0.4/c/14:45/trend/15m | 665 | +8.26 | -0.32 | 0.99 | -0.05 | 0.70 | no | no |
| k0.4/d/12:45/none/30m | 974 | +8.03 | -0.33 | 0.99 | -0.05 | 0.75 | no | no |
| k0.4/b/12:45/none/30m | 974 | +7.88 | -0.29 | 0.99 | -0.06 | 0.72 | no | no |
| k0.6/d/12:45/trend/5m | 227 | +7.52 | -0.86 | 0.97 | -0.07 | 0.74 | no | no |
| k0.8/d/12:45/trend/5m | 106 | +6.72 | -1.67 | 0.95 | -0.07 | 0.75 | no | no |
| k0.8/a/14:45/trend/30m | 188 | +7.66 | -0.84 | 0.96 | -0.08 | 0.66 | no | no |
| k0.8/b/14:45/trend/15m | 201 | +7.24 | -0.96 | 0.96 | -0.09 | 0.68 | no | no |
| k0.4/c/12:45/trend/15m | 494 | +7.91 | -0.73 | 0.97 | -0.10 | 0.71 | no | no |
| k0.6/c/12:45/trend/5m | 227 | +7.55 | -1.06 | 0.96 | -0.10 | 0.69 | no | no |
| k0.4/c/12:45/trend/30m | 461 | +7.83 | -0.78 | 0.97 | -0.11 | 0.70 | no | no |
| k0.6/a/12:45/trend/5m | 227 | +7.23 | -1.18 | 0.95 | -0.12 | 0.66 | no | no |
| k0.8/d/12:45/trend/15m | 101 | +5.62 | -2.77 | 0.92 | -0.12 | 0.72 | no | no |
| k0.8/b/14:45/trend/30m | 188 | +6.74 | -1.49 | 0.94 | -0.13 | 0.67 | no | no |
| k0.6/a/12:45/trend/15m | 217 | +7.09 | -1.38 | 0.94 | -0.13 | 0.66 | no | no |
| k0.8/c/14:45/trend/30m | 188 | +7.11 | -1.43 | 0.94 | -0.14 | 0.64 | no | no |
| k0.8/d/14:45/trend/5m | 211 | +6.35 | -1.97 | 0.93 | -0.16 | 0.69 | no | no |
| k0.6/c/12:45/none/30m | 406 | +7.42 | -1.19 | 0.95 | -0.16 | 0.69 | no | no |
| k0.6/a/12:45/none/30m | 406 | +7.32 | -1.20 | 0.95 | -0.16 | 0.68 | no | no |
| k0.4/d/14:45/trend/15m | 665 | +7.19 | -1.16 | 0.96 | -0.17 | 0.71 | no | no |
| k0.4/c/12:45/none/5m | 1118 | +7.78 | -0.87 | 0.97 | -0.17 | 0.71 | no | no |
| k0.4/c/14:45/none/5m | 1484 | +7.89 | -0.71 | 0.97 | -0.17 | 0.70 | no | no |
| k0.8/d/14:45/none/30m | 387 | +6.75 | -1.57 | 0.94 | -0.17 | 0.69 | no | no |
| k0.4/d/14:45/none/30m | 1322 | +7.44 | -0.88 | 0.97 | -0.18 | 0.71 | no | no |
| k0.4/a/12:45/trend/30m | 461 | +7.20 | -1.27 | 0.95 | -0.19 | 0.67 | no | no |
| k0.4/b/12:45/trend/30m | 461 | +6.80 | -1.39 | 0.94 | -0.19 | 0.69 | no | no |
| k0.4/b/14:45/none/30m | 1322 | +7.39 | -0.79 | 0.97 | -0.19 | 0.69 | no | no |
| k0.4/d/12:45/none/5m | 1118 | +7.27 | -1.10 | 0.96 | -0.19 | 0.73 | no | no |
| k0.6/c/14:45/none/30m | 722 | +7.55 | -0.97 | 0.96 | -0.19 | 0.66 | no | no |
| k0.6/a/14:45/trend/15m | 377 | +7.11 | -1.34 | 0.94 | -0.20 | 0.64 | no | no |
| k0.4/c/14:45/trend/30m | 625 | +7.41 | -1.15 | 0.95 | -0.20 | 0.67 | no | no |
| k0.6/a/14:45/none/30m | 722 | +7.48 | -1.00 | 0.95 | -0.20 | 0.66 | no | no |
| k0.4/d/14:45/none/5m | 1484 | +7.38 | -0.95 | 0.97 | -0.21 | 0.72 | no | no |
| k0.6/c/12:45/trend/15m | 217 | +6.36 | -2.26 | 0.91 | -0.21 | 0.65 | no | no |
| k0.6/d/12:45/trend/15m | 217 | +5.56 | -2.83 | 0.91 | -0.21 | 0.69 | no | no |
| k0.4/c/12:45/trend/5m | 529 | +7.13 | -1.52 | 0.94 | -0.21 | 0.69 | no | no |
| k0.4/d/12:45/trend/30m | 461 | +6.44 | -1.95 | 0.94 | -0.22 | 0.71 | no | no |
| k0.8/d/12:45/trend/30m | 99 | +3.41 | -4.99 | 0.86 | -0.22 | 0.67 | no | no |
| k0.6/d/14:45/trend/15m | 377 | +6.37 | -1.94 | 0.93 | -0.23 | 0.67 | no | no |
| k0.4/b/14:45/none/15m | 1403 | +7.22 | -0.93 | 0.96 | -0.23 | 0.68 | no | no |
| k0.4/b/14:45/trend/15m | 665 | +6.86 | -1.29 | 0.94 | -0.23 | 0.66 | no | no |
| k0.4/d/12:45/trend/15m | 494 | +6.35 | -2.03 | 0.94 | -0.24 | 0.71 | no | no |
| k0.4/c/14:45/trend/5m | 708 | +7.12 | -1.47 | 0.94 | -0.26 | 0.68 | no | no |
| k0.6/c/14:45/trend/15m | 377 | +6.69 | -1.84 | 0.92 | -0.26 | 0.63 | no | no |
| k0.4/a/14:45/trend/30m | 625 | +6.98 | -1.47 | 0.93 | -0.27 | 0.64 | no | no |
| k0.4/b/14:45/trend/30m | 625 | +6.53 | -1.66 | 0.93 | -0.28 | 0.66 | no | no |
| k0.6/d/12:45/trend/30m | 204 | +4.32 | -4.07 | 0.88 | -0.28 | 0.67 | no | no |
| k0.4/d/14:45/trend/30m | 625 | +6.32 | -2.02 | 0.93 | -0.28 | 0.69 | no | no |
| k0.6/d/14:45/trend/30m | 355 | +5.69 | -2.61 | 0.90 | -0.29 | 0.65 | no | no |
| k0.4/d/14:45/trend/5m | 708 | +6.29 | -2.06 | 0.93 | -0.30 | 0.69 | no | no |
| k0.4/c/14:45/none/15m | 1403 | +7.31 | -1.27 | 0.95 | -0.31 | 0.68 | no | no |
| k0.4/a/14:45/trend/15m | 665 | +6.70 | -1.71 | 0.92 | -0.31 | 0.64 | no | no |
| k0.4/a/14:45/none/5m | 1484 | +7.15 | -1.20 | 0.95 | -0.32 | 0.66 | no | no |
| k0.4/b/12:45/none/15m | 1046 | +6.55 | -1.59 | 0.93 | -0.32 | 0.67 | no | no |
| k0.4/a/12:45/none/5m | 1118 | +6.84 | -1.49 | 0.93 | -0.33 | 0.66 | no | no |
| k0.4/b/14:45/none/5m | 1484 | +6.81 | -1.33 | 0.94 | -0.34 | 0.66 | no | no |
| k0.4/d/12:45/trend/5m | 529 | +5.39 | -3.00 | 0.91 | -0.36 | 0.69 | no | no |
| k0.4/a/12:45/none/30m | 974 | +6.76 | -1.71 | 0.93 | -0.36 | 0.66 | no | no |
| k0.8/d/14:45/trend/15m | 201 | +3.80 | -4.53 | 0.84 | -0.36 | 0.61 | no | no |
| k0.4/c/12:45/none/30m | 974 | +6.75 | -1.88 | 0.93 | -0.37 | 0.67 | no | no |
| k0.4/b/12:45/trend/15m | 494 | +5.58 | -2.57 | 0.90 | -0.38 | 0.64 | no | no |
| k0.4/a/14:45/none/30m | 1322 | +6.98 | -1.48 | 0.93 | -0.38 | 0.65 | no | no |
| k0.4/c/12:45/none/15m | 1046 | +6.62 | -2.02 | 0.93 | -0.40 | 0.68 | no | no |
| k0.4/c/14:45/none/30m | 1322 | +6.94 | -1.63 | 0.93 | -0.40 | 0.66 | no | no |
| k0.4/a/12:45/trend/15m | 494 | +5.73 | -2.69 | 0.89 | -0.40 | 0.63 | no | no |
| k0.4/b/12:45/none/5m | 1118 | +6.17 | -1.96 | 0.92 | -0.42 | 0.65 | no | no |
| k0.8/d/14:45/trend/30m | 188 | +2.75 | -5.58 | 0.80 | -0.44 | 0.58 | no | no |
| k0.4/a/14:45/none/15m | 1403 | +6.67 | -1.75 | 0.92 | -0.46 | 0.64 | no | no |
| k0.4/b/14:45/trend/5m | 708 | +5.53 | -2.61 | 0.89 | -0.49 | 0.62 | no | no |
| k0.6/a/12:45/trend/30m | 204 | +3.42 | -5.11 | 0.80 | -0.54 | 0.56 | no | no |
| k0.4/a/14:45/trend/5m | 708 | +5.42 | -2.92 | 0.87 | -0.57 | 0.60 | no | no |
| k0.4/a/12:45/trend/5m | 529 | +4.77 | -3.54 | 0.84 | -0.57 | 0.59 | no | no |
| k0.4/a/12:45/none/15m | 1046 | +5.73 | -2.69 | 0.89 | -0.58 | 0.63 | no | no |
| k0.6/c/12:45/trend/30m | 204 | +2.98 | -5.64 | 0.79 | -0.58 | 0.56 | no | no |
| k0.6/a/14:45/trend/30m | 355 | +4.65 | -3.82 | 0.83 | -0.61 | 0.55 | no | no |
| k0.6/c/14:45/trend/30m | 355 | +4.43 | -4.09 | 0.82 | -0.64 | 0.55 | no | no |
| k0.4/b/12:45/trend/5m | 529 | +4.03 | -4.11 | 0.83 | -0.65 | 0.58 | no | no |

Exits: a = 0.25 ATR stop + VWAP exit; b = 0.5 ATR stop + VWAP exit; c = 0.25 ATR stop only; d = 0.5 ATR stop only.

### Pick: k0.8/a/12:45/none/15m

**Round B1 pick, in-sample 2019-01-21 .. 2023-12-31: FAIL**

| Test | Value | |
|---|---|---|
| R1 edge | PF 1.46, Sharpe +0.72 (n 188, net +11.45 bps/trade) | PASS |
| R2 each index | NIFTY PF 1.13 (n 91, net +2.80); BANKNIFTY PF 1.69 (n 97, net +19.57) | PASS |
| R3 halves (split 2021-07-12) | PF 1.73 / 1.14 | PASS |
| R4 2x costs | PF 1.10, net +2.93 bps/trade | PASS |
| R5 beats Alpha 50 (60 months) | Sharpe +0.78 vs +1.16; vol-matched CAGR +17.6% vs +28.3% (x8.8) | fail |
| R6 placebo | net +11.45 vs placebo 95th pct +7.25 (mean +1.19) | PASS |
| R7 deflated Sharpe (N 256) | DSR 0.095 (monthly SR +0.227) | fail |

Not graded: Rs 10 lakh, one lot each (2026 lot sizes): ends Rs 11.73 lakh, CAGR +3.3%, max drawdown 5.4%. Unlevered (1x notional per index) CAGR +2.14% vs Alpha 50 +28.3%.

**Seen period 2024-01-01 .. 2026-11-30 (pick only):** n 172, net -3.64 bps/trade, PF 0.82, Sharpe -0.62: fail (bar PF > 1.0 and Sharpe > 0.5).

| Seen period, year | n | gross bps | net bps | PF | win |
|---|---|---|---|---|---|
| 2024 | 65 | +5.51 | -2.90 | 0.86 | 40% |
| 2025 | 60 | -2.21 | -10.62 | 0.50 | 30% |
| 2026 | 47 | +12.62 | +4.25 | 1.23 | 45% |

---

*Everything above was written by `run.py full`. Everything below is hand-written after reading it.*

## Verdict

- **Stage A (the rule as written): FAIL.** B0 has a small real directional signal: it beats the time-matched placebo (net −2.83 vs the placebo's 95th percentile −5.13 bps), and its gross is +5.55 bps a trade. Costs are 8.39 bps a trade at 2026 rates, so every money test fails. Net PF is 0.87, Sharpe −0.84, and Alpha 50 Sharpe is +0.91 against the rule's −0.82.
- **Round B1: no pass.** Its pick, k 0.8 / 0.25 ATR stop + VWAP exit / last entry 12:45 / no filter / 15-minute bars, cleared R1–R4 and the placebo in-sample. It missed on three counts:
  - Alpha 50: Sharpe +0.78 vs +1.16;
  - the deflated Sharpe: 0.095;
  - the seen period: PF 0.82 in 2024–26, with 2025 at −10.6 bps.
- **Replication:** our B0 trades on 92% (NIFTY) and 82% (BANKNIFTY) of TradingView's trade days in the same direction. Signal times differ more. TradingView most likely ran on a futures chart (bands from futures prices), while we use the index. The engine is doing what the rule says.

## What the diagnosis says (in plain terms)

1. **The problem is cost, not direction.** The signal beats random direction, but the gross edge (5.5 bps) is two-thirds of the cost (8.4 bps).
2. **Wider bands are the one lever that raises the edge per trade.** Averaged over the grid in-sample, gross per trade was 6.8 bps at k 0.4, 8.3 at k 0.6 and 11.1 at k 0.8. Exits, bar size and the last entry time move it by about 1–2 bps. The daily-trend filter **hurt** (7.6 vs 9.9 bps), so it is not carried forward.
3. **The stop is not too tight.** Only 2% of stopped trades later reached +1 ATR their way. All of the profit is in trades held to 15:15, and VWAP exits lose (9% win rate). Those trades still gave back a median 66% of their best move.
4. **Quiet opens and non-expiry days are better.** Gap under 0.13 ATR: PF 1.05; larger gaps: PF 0.77–0.80. Monthly expiry days: gross 0 bps.
5. **The edge has shrunk over time.** Gross was +10 to +12 bps a trade in 2019–20, +1.4 in 2023 and −1.5 in 2025. Any improvement has to survive this, which is why forward paper is the real test.
6. **Correction to the pre-registration:** it said the ITM option variant would be "no cheaper" because of option STT. That was wrong.
   - 2026 option STT is 0.15% of the *premium*. For a 1-strike-ITM monthly option (premium about 2–3% of the index, delta about 0.7), that is under 1 bp of the index per unit of delta, against 5 bps for futures STT.
   - Charges plus spread plus a few hours of theta come to roughly 3–4 bps per delta-unit, against 8.4 for futures.
   - This is the largest cost lever available and was not tested.

## Proposed round B2: wider breakouts, cheaper instrument (NOT run; needs the user's go)

**Part 1, the signal (futures costs; 48 configurations, picked on in-sample only, as in B1):**

| Dimension | Values | From |
|---|---|---|
| Band k | 0.8, 1.0, 1.2 | finding 2: the edge rises with k |
| Gap filter | 0.6, 0.3 ATR | finding 4 |
| Expiry days | trade; skip that index's weekly and monthly expiry days | finding 4 |
| Last checkpoint | 12:45, 14:45 | B1 |
| Exits | (a) 0.25 ATR stop + VWAP; (b) 0.5 ATR stop + VWAP | B1's best two |

Fixed: 15-minute bars (B1's best; bar size barely mattered), no trend filter, 15:15 exit.

**Part 2, the instrument (2 trials):**
- The Part 1 pick is traded through a **1-strike-ITM** or an **ATM** monthly option.
- Premiums are modelled with Black-Scholes along the 5-minute index path. IV for each strike comes from the prior day's NSE F&O bhavcopy settlement, held constant through the day.
- Spreads are taken from the option-chain recorder's samples (2026-09 onwards). Charges come from `core/options/vrp/costs.py` at 2026 rates.
- **Known limit:** intraday IV moves are not modelled, so forward paper on real quotes is the only real test.

**Trials:** 256 + 48 + 2 = 306.

**Bar:** the regular bar R1–R7 on the pick in-sample, plus PF > 1 and Sharpe > 0.5 in 2024–26. A pass goes to forward paper, 1 lot per index.

---

## Round B2 (lean, revision 4): results

Pre-registered in revision 4 (b092930) before this run. Window 2019-02-12 .. 2026-11-30 (the first day with a prior F&O bhavcopy). Frozen: 15-minute bars, last entry 12:45, gap <= 0.35 ATR, each index's option expiry days skipped (407 NIFTY and 326 BANKNIFTY days in the bhavcopy). N = 262.

### Part 1: 4 signal configurations at a flat 3.5 bps a round trip

| Config | IS n | IS gross | IS net | IS PF | IS Sharpe | IS PF at 7 bps | 2024-26 net | 2025 net |
|---|---|---|---|---|---|---|---|---|
| k0.7/a/12:45/none/15m | 154 | +19.80 | +16.30 | 1.83 | +1.03 | 1.60 | +3.90 (n 166) | -0.88 (n 65) |
| k0.7/e/12:45/none/15m | 154 | +19.15 | +15.65 | 1.80 | +1.15 | 1.57 | +3.18 (n 166) | -2.93 (n 65) |
| k0.85/a/12:45/none/15m | 89 | +28.99 | +25.49 | 2.41 | +1.05 | 2.10 | -1.10 (n 104) | -3.71 (n 41) |
| k0.85/e/12:45/none/15m | 89 | +25.93 | +22.43 | 2.31 | +1.20 | 2.00 | -1.97 (n 104) | -4.95 (n 41) |

Exit e = (a) + profit-lock trail (armed at +0.60 ATR, trailing 0.30 ATR). **Part 1 winner (highest in-sample Sharpe): k0.85/e/12:45/none/15m.**

**Part 1 winner at 3.5 bps (graded, reported): FAIL**

| Gate | Value | |
|---|---|---|
| G1 in-sample PF > 1.15 | 2.31 (n 89, net +22.43 bps/trade, gross +25.93) | PASS |
| G2 in-sample Sharpe > 0.60 | +1.20 | PASS |
| G3 deflated Sharpe > 0.50 (N 262) | 0.143 (monthly SR +0.278) | fail |
| G4 2024-26 net > 0 | -1.97 bps/trade (n 104, PF 0.88, Sharpe -0.32) | fail |
| G5 2025 net > 0 | -4.95 bps/trade (n 41, PF 0.70) | fail |

Reported, not gating (in-sample): NIFTY PF 1.50 (n 45); BANKNIFTY PF 3.17 (n 44); halves (split 2021-07-23) PF 3.77 / 1.24; monthly Sharpe +0.96 vs Alpha 50 +1.20; time-matched placebo 95th pct +17.01 vs net +22.43.

| Year | n | gross | net | PF |
|---|---|---|---|---|
| 2019 | 18 | +52.81 | +49.31 | 6.11 |
| 2020 | 12 | +83.44 | +79.94 | 5.51 |
| 2021 | 23 | +0.94 | -2.56 | 0.89 |
| 2022 | 19 | +32.28 | +28.78 | 3.42 |
| 2023 | 17 | -16.43 | -19.93 | 0.05 |
| 2024 | 35 | +8.54 | +5.04 | 1.31 |
| 2025 | 41 | -1.45 | -4.95 | 0.70 |
| 2026 | 28 | -2.86 | -6.36 | 0.64 |

| Exit (Part 1 winner, all years) | n | net | PF |
|---|---|---|---|
| eod | 75 | +33.27 | 16.80 |
| stop | 81 | -35.80 | 0.00 |
| trail | 28 | +86.48 | inf |
| vwap | 9 | -25.04 | 0.00 |

### Part 2: the winner through monthly options (Black-76 from D-1 settlement IV; exit at IV - 1.5 vol pts; 2026 charges + p75 spreads)

| Mapping | IS n | IS gross | IS cost | IS net | IS PF | IS Sharpe | mean delta | mean DTE |
|---|---|---|---|---|---|---|---|---|
| ITM | 89 | +9.58 | 2.04 | +7.54 | 1.25 | +0.34 | 0.54 | 16 |
| ATM | 89 | +8.55 | 1.97 | +6.58 | 1.21 | +0.29 | 0.49 | 16 |

Trades without an option price: {'no ITM strike': 1}; IV from the D-1 ATM strike (fallback) 0 times (counted across both mappings and the placebo twins).

**Part 2 pick (higher in-sample Sharpe): ITM.**

**Round B2 gate, Part 2 pick (k0.85/e/12:45/none/15m via ITM monthly option): FAIL**

| Gate | Value | |
|---|---|---|
| G1 in-sample PF > 1.15 | 1.25 (n 89, net +7.54 bps/trade, gross +9.58) | PASS |
| G2 in-sample Sharpe > 0.60 | +0.34 | fail |
| G3 deflated Sharpe > 0.50 (N 262) | 0.007 (monthly SR +0.083) | fail |
| G4 2024-26 net > 0 | -22.89 bps/trade (n 104, PF 0.27, Sharpe -3.46) | fail |
| G5 2025 net > 0 | -27.62 bps/trade (n 41, PF 0.17) | fail |

Reported, not gating (in-sample): NIFTY PF 0.76 (n 45); BANKNIFTY PF 1.81 (n 44); halves (split 2021-07-23) PF 2.30 / 0.56; monthly Sharpe +0.29 vs Alpha 50 +1.20; time-matched placebo 95th pct +1.23 vs net +7.54.

| Year | n | gross | net | PF |
|---|---|---|---|---|
| 2019 | 18 | +49.25 | +47.63 | 3.36 |
| 2020 | 12 | +69.01 | +65.20 | 3.73 |
| 2021 | 23 | -21.83 | -24.00 | 0.36 |
| 2022 | 19 | +18.27 | +16.46 | 1.80 |
| 2023 | 17 | -41.59 | -42.88 | 0.00 |
| 2024 | 35 | -15.61 | -17.27 | 0.43 |
| 2025 | 41 | -26.22 | -27.62 | 0.17 |
| 2026 | 28 | -21.89 | -23.00 | 0.24 |

| Index (all years) | n | net | PF |
|---|---|---|---|
| BANKNIFTY | 100 | -4.24 | 0.87 |
| NIFTY | 93 | -13.82 | 0.53 |

**Sensitivity to the IV-crush penalty (reported, NOT graded; the verdict above uses the pre-registered -1.5 vol points):**

| Mapping | IV penalty | IS net | IS PF | IS Sharpe | 2024-26 net | 2025 net |
|---|---|---|---|---|---|---|
| ITM | -1.5 vol pts | +7.54 | 1.25 | +0.34 | -22.89 | -27.62 |
| ITM | -0.5 vol pts | +21.80 | 2.08 | +1.01 | -6.91 | -10.69 |
| ITM | -0.0 vol pts | +28.96 | 2.80 | +1.36 | +1.09 | -2.22 |
| ATM | -1.5 vol pts | +6.58 | 1.21 | +0.29 | -24.19 | -28.97 |
| ATM | -0.5 vol pts | +22.10 | 2.08 | +1.00 | -7.27 | -11.08 |
| ATM | -0.0 vol pts | +29.88 | 2.86 | +1.37 | +1.20 | -2.13 |

*Hand-written after reading the B2 output above.*

### B2 verdict: FAIL. The signal has decayed; cost is no longer the main problem

- **Part 1 fails even at the optimistic 3.5 bps cost.**
  - In-sample it looks strong: PF 2.31, Sharpe 1.20, and it beats the placebo.
  - It is negative in 2024–26 (−1.97 bps per trade) and in 2025 (−4.95).
  - The DSR is 0.14, with only 89 in-sample trades.
  - Gross per trade by year: 2019 +53 and 2020 +83, but 2023 −16, 2025 −1.5 and 2026 −2.9. Two strong years carry the in-sample result.
- **Part 2 (ITM monthly option) fails all but G1.**
  - With the pre-registered −1.5 vol-point exit penalty, monthly vega costs about 25–30 bps of delta notional per trade. That outweighs the cost saving: charges plus spread come to 2.0 bps.
  - The sensitivity table (not graded) shows that **even with no IV penalty, 2025 is negative** (−2.2 bps) and 2024–26 is barely above zero (+1.1).
  - The penalty decides how large the loss is, not whether there is one.
- **What all three rounds show:**
  - B0 and B1 failed on cost.
  - B2 removes most of the cost, and the post-2023 gross edge is still about zero.
  - The rule beats random direction in 2019–2022 but not since. Each improvement so far raised in-sample numbers and left 2024–26 flat or negative.

### What is left to try, and how much it is worth

1. **Stop tuning this rule family here (Claude's recommendation).**
   - Every lever tried has been tested against 2024–26 three times: band width, exits, bar size, gap, expiry, last entry, and instrument.
   - A fourth round would in effect fit the seen period, and N is already 262.
2. **If the user wants one more angle, a regime test rather than a parameter test.**
   - Does the breakout work only when the market is volatile? 2020 and 2022 were the strong years, but so was 2021, which failed.
   - It would be pre-registered as a confirmation round: one rule, e.g. trade only when India VIX at D−1 is above its 1-year median, judged on 2024–26 net > 0.
   - Expectation: low, because the ATR% terciles in the B0 diagnosis were flat (PF 0.85 / 0.77 / 0.94).
3. **The k 0.70 variants were not picked**, but they were the only B2 configurations with positive 2024–26 net (+3.9 bps at 3.5 bps cost). Their 2025 was still negative. Choosing one now would be a pick on the seen period, so it is reported only.
