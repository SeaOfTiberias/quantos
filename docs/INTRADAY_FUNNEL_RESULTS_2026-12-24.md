# Intraday funnel on F&O stocks: results (confirmation round)

Pre-registration: `docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md` (signed off 2026-12-18, amended 2026-12-20). Code: `research/intraday_funnel/run.py`, `engine.py`; the rule is `core/ops/intraday_watch.py` as deployed. Bid-ask: `research/intraday_funnel/spread_calibration.json` (frozen 2026-12-24T14:36:02, 8550 quotes over 5 sessions; p75 by moneyness bucket: ITM 14.79%, 0-0.25 2.67%, 0.25-0.5 2.67%, 0.5-1.0 3.84%, 1.0-1.5 5.38%, >1.5 25.00%).

## Discovery 2019-03-01 .. 2024-12-31 (written before the holdout was priced)

Run 2026-12-24 15:06 IST. Options: 23460 contracts.

### Cell: long (bull call spreads)

| # | Test | Value | Bar | Verdict |
|---|---|---|---|---|
| R1 | Edge | PF 0.08, trade Sharpe -9.42, n 811, mean -0.351 R | PF > 1.0 and Sharpe > 0.5 | **FAIL** |
| R2 | Halves (split 2022-02-01) | PF 0.06 (n 280) / 0.09 (n 531) | both > 1.0 | **FAIL** |
| R3 | 2x costs | PF 0.01, mean -0.686 R | PF > 1.0 | **FAIL** |
| R4 | Timing placebo | real mean -0.351 R vs placebo p95 -0.252 (placebo mean -0.318; 541 of 811 priced per seed) | real > p95 | **FAIL** |
| R5 | Alpha 50 (70 months) | Sharpe -3.71 vs 1.29; vol-matched CAGR -60.6% vs 31.0% (1x -74.4%) | both above | **FAIL** |
| R6 | Deflated Sharpe, N 446 | 0.000 (monthly SR -1.078, SR0 0.361, T 70) | > 0.95 | **FAIL** |

Discovery R1-R6: FAIL on R1, R2, R3, R4, R5, R6.

Win rate 5.7%; net Rs -1,074,526 over 811 trades at one lot each (each risks at most Rs 5,000).

**Counts:** no structure 1696, traded 811, no option print 300, overlap 216, no strikes 25, no expiry 5, exit unpriced 3.
Late exit fills: 50. Not-fetched strikes met at entry: 0.

**Other structures on the same signals (reported):**

| Structure | n | PF | mean R | win |
|---|---|---|---|---|
| Debit spread (graded) | 811 | 0.08 | -0.351 | 5.7% |
| Single ATM option (R = net / premium) | 2485 | 0.48 | -0.063 | 22.1% |
| Stock futures, Rs 5,000 at the stop (charges only, no slippage) | 2840 | 1.06 | 0.041 | 32.8% |

**MFE / MAE** (spread marked at each bar's last traded minute, before exit costs): median MFE 0.04 R, median MAE -0.20 R. Trades that reached the 0.60 ATR lock: 180; median share of the stock's peak move kept 50.0%.

**By year:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 2019 | 62 | 0.02 | -0.283 |
| 2020 | 114 | 0.08 | -0.320 |
| 2021 | 92 | 0.06 | -0.435 |
| 2022 | 148 | 0.02 | -0.363 |
| 2023 | 237 | 0.12 | -0.355 |
| 2024 | 158 | 0.11 | -0.335 |

**By exit reason:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| eod | 108 | 0.02 | -0.474 |
| flip | 104 | 0.33 | -0.183 |
| stop | 464 | 0.07 | -0.323 |
| trail | 135 | 0.05 | -0.479 |

**By entry time:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 09:30-10:30 | 614 | 0.08 | -0.361 |
| 10:30-11:30 | 100 | 0.06 | -0.352 |
| 11:30-12:30 | 52 | 0.17 | -0.283 |
| 12:30-13:35 | 45 | 0.06 | -0.295 |

**By breakout age:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0 | 578 | 0.06 | -0.371 |
| 1 | 171 | 0.16 | -0.281 |
| 2 | 62 | 0.06 | -0.359 |

**By RVOL tercile:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| high | 273 | 0.06 | -0.410 |
| low | 270 | 0.17 | -0.274 |
| mid | 268 | 0.02 | -0.370 |

**By distance from VWAP (ATR):**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0.2-0.4 | 390 | 0.09 | -0.346 |
| <0.2 | 223 | 0.10 | -0.317 |
| >=0.4 | 198 | 0.05 | -0.400 |

**By spread width (ATR):**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0.5-1.0 | 407 | 0.04 | -0.313 |
| <0.5 | 323 | 0.09 | -0.442 |
| >=1.0 | 81 | 0.29 | -0.180 |

**By long-leg bid-ask bucket:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0-0.25 | 468 | 0.11 | -0.349 |
| 0.25-0.5 | 300 | 0.05 | -0.353 |
| 0.5-1.0 | 43 | 0.00 | -0.366 |

**By trigger of the day:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 1 | 652 | 0.09 | -0.338 |
| 2 | 159 | 0.05 | -0.406 |

### Cell: short (bear put spreads)

| # | Test | Value | Bar | Verdict |
|---|---|---|---|---|
| R1 | Edge | PF 0.27, trade Sharpe -2.58, n 324, mean -0.231 R | PF > 1.0 and Sharpe > 0.5 | **FAIL** |
| R2 | Halves (split 2022-02-01) | PF 0.16 (n 96) / 0.31 (n 228) | both > 1.0 | **FAIL** |
| R3 | 2x costs | PF 0.06, mean -0.504 R | PF > 1.0 | **FAIL** |
| R4 | Timing placebo | real mean -0.231 R vs placebo p95 -0.171 (placebo mean -0.204; 225 of 324 priced per seed) | real > p95 | **FAIL** |
| R5 | Alpha 50 (70 months) | Sharpe -2.07 vs 1.29; vol-matched CAGR -40.9% vs 31.0% (1x -28.7%) | both above | **FAIL** |
| R6 | Deflated Sharpe, N 446 | 0.000 (monthly SR -0.603, SR0 0.361, T 70) | > 0.95 | **FAIL** |

Discovery R1-R6: FAIL on R1, R2, R3, R4, R5, R6.

Win rate 12.7%; net Rs -286,566 over 324 trades at one lot each (each risks at most Rs 5,000).

**Counts:** no structure 406, traded 324, no option print 309, overlap 119, no strikes 54, no expiry 4, exit unpriced 2.
Late exit fills: 42. Not-fetched strikes met at entry: 0.

**Other structures on the same signals (reported):**

| Structure | n | PF | mean R | win |
|---|---|---|---|---|
| Debit spread (graded) | 324 | 0.27 | -0.231 | 12.7% |
| Single ATM option (R = net / premium) | 723 | 0.39 | -0.084 | 24.1% |
| Stock futures, Rs 5,000 at the stop (charges only, no slippage) | 1099 | 1.10 | 0.054 | 38.7% |

**MFE / MAE** (spread marked at each bar's last traded minute, before exit costs): median MFE 0.09 R, median MAE -0.21 R. Trades that reached the 0.60 ATR lock: 56; median share of the stock's peak move kept 50.0%.

**By year:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 2019 | 41 | 0.14 | -0.215 |
| 2020 | 20 | 0.07 | -0.321 |
| 2021 | 21 | 0.12 | -0.207 |
| 2022 | 95 | 0.20 | -0.230 |
| 2023 | 66 | 0.47 | -0.178 |
| 2024 | 81 | 0.29 | -0.267 |

**By exit reason:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| eod | 61 | 0.36 | -0.197 |
| flip | 76 | 0.16 | -0.210 |
| stop | 156 | 0.16 | -0.283 |
| trail | 31 | 0.79 | -0.085 |

**By entry time:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 09:30-10:30 | 223 | 0.20 | -0.272 |
| 10:30-11:30 | 45 | 0.86 | -0.036 |
| 11:30-12:30 | 30 | 0.26 | -0.217 |
| 12:30-13:35 | 26 | 0.05 | -0.234 |

**By breakout age:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0 | 224 | 0.32 | -0.223 |
| 1 | 73 | 0.19 | -0.214 |
| 2 | 27 | 0.05 | -0.342 |

**By RVOL tercile:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| high | 109 | 0.18 | -0.321 |
| low | 105 | 0.30 | -0.184 |
| mid | 110 | 0.36 | -0.186 |

**By distance from VWAP (ATR):**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0.2-0.4 | 154 | 0.39 | -0.178 |
| <0.2 | 111 | 0.21 | -0.224 |
| >=0.4 | 59 | 0.13 | -0.380 |

**By spread width (ATR):**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0.5-1.0 | 195 | 0.33 | -0.172 |
| <0.5 | 88 | 0.22 | -0.327 |
| >=1.0 | 41 | 0.20 | -0.303 |

**By long-leg bid-ask bucket:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 0-0.25 | 174 | 0.24 | -0.272 |
| 0.25-0.5 | 127 | 0.34 | -0.171 |
| 0.5-1.0 | 23 | 0.18 | -0.249 |

**By trigger of the day:**

| Bucket | n | PF | mean R |
|---|---|---|---|
| 1 | 281 | 0.24 | -0.234 |
| 2 | 43 | 0.45 | -0.211 |

## Not computed in this run

These reported (ungraded) items need option bars outside the fetch (other stocks, other days):
the selection placebo, the two ablations (trigger without the armed filters; armed state alone), the 3-session hold on the spread, and the 2026-12-18 live session.


## Post-run checks (ungraded, added 2026-12-24 after the discovery run)

- **Verdict: FAIL, both cells, at discovery.** A confirmation round: not re-tuned.
- **Holdout not run.** Both cell verdicts need R1-R6 and R7, so the holdout cannot change them. 2025-01-01 .. 2026-12-17 stays unread for any later tuning round.
- **Strike check (false alarm).** The trades file shows `entry_stock` adjusted and strikes unadjusted; 223 of 1,135 traded rows look mismatched (strike / stock outside 0.67-1.5x) only because of that. The run prices strikes and moneyness at `entry x raw_f` (e.g. AARTIIND 2021-05-06: 887.9 x 2.0 = 1,775.8, strike 1780). No fault.
- **Where the loss comes from.** On the 912 traded rows without a split factor, the spreads at print prices (no bid-ask, no charges) average +0.103 R (long, PF 2.72) and +0.097 R (short, PF 1.95). The placebo, priced the same way, lands within 0.03-0.05 R of the real signals after costs, so the print-price gain is not timing value. The calibrated half-spread is the cost: the single ITM bucket (p75 14.8%) applies to legs only just in the money, so winners that finish in the money pay about 7.4% of premium per leg at exit. That bucket is part of the frozen definition and was not changed.
- **Futures on the same signals** (reported, ungraded): PF 1.06 long / 1.10 short, charges only, no slippage.
