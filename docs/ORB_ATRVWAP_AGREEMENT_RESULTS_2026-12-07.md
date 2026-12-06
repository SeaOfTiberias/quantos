# ORB 18 filtered by ATR-VWAP agreement: results (2026-12-07)

Pre-registration: `docs/ORB_ATRVWAP_AGREEMENT_PREREG_2026-12-07.md` (ee67d8a, wording fix d0f7c5e), committed before this run. Code: `research/atr_vwap/orb_agreement.py`. ORB trades matched: 2276 of 2,279; dropped {'no index/futures-volume session': 3}.

**Verdict: FAIL**

| # | Test | Value | |
|---|---|---|---|
| 1 | 2023-26: agree beats the rest, Welch t >= 2 | agree -3.09% (n 319) vs rest -1.78% (n 1442) of premium per trade; t -0.73 | fail |
| 2 | 2021-06..2022: same sign | agree +2.23% (n 75) vs rest -2.91% (n 440); t +1.29 | PASS |
| 3 | 2023-26 agree-only PF > 1.0 and Sharpe > 0.5 | PF 0.80, Sharpe -0.96 | fail |
| 4 | >= 100 agree trades in 2023-26 | 319 | PASS |

## Reported, not graded

| Period | Class | n | mean net % of premium | PF (rupees) | net Rs total |
|---|---|---|---|---|---|
| 2021-06..2022 | agree | 75 | +2.23 | 1.02 | +2,195 |
| 2021-06..2022 | neutral | 440 | -2.91 | 0.72 | -189,092 |
| 2021-06..2022 | ORB unfiltered | 515 | -2.16 | 0.76 | -186,898 |
| 2023..2026-09 | agree | 319 | -3.09 | 0.80 | -101,069 |
| 2023..2026-09 | neutral | 1442 | -1.78 | 0.86 | -279,505 |
| 2023..2026-09 | ORB unfiltered | 1761 | -2.02 | 0.85 | -380,574 |
| all | agree | 394 | -2.08 | 0.84 | -98,874 |
| all | neutral | 1882 | -2.05 | 0.82 | -468,597 |
| all | ORB unfiltered | 2276 | -2.05 | 0.83 | -567,472 |

| Year | agree | neutral | oppose | agree mean % | rest mean % |
|---|---|---|---|---|---|
| 2021 | 27 | 111 | 0 | +6.73 | -2.01 |
| 2022 | 48 | 329 | 0 | -0.30 | -3.21 |
| 2023 | 72 | 394 | 0 | -7.22 | -3.23 |
| 2024 | 66 | 404 | 0 | +1.82 | -0.37 |
| 2025 | 109 | 362 | 0 | -2.99 | -1.52 |
| 2026 | 72 | 282 | 0 | -3.62 | -2.13 |

| Index, 2023-26 | agree n | agree mean % | rest mean % | t |
|---|---|---|---|---|
| NIFTY | 148 | -3.95 | -1.74 | -0.68 |
| BANKNIFTY | 171 | -2.35 | -1.83 | -0.28 |

*Hand-written after reading the output above.*

## Reading

- **FAIL.** In 2021–22, ORB trades taken when ATR-VWAP agreed did better than the rest: +2.2% vs −2.9% of premium, t 1.29. In 2023–26 they did **worse**: −3.1% vs −1.8%, t −0.73, on both indices. This is the same pattern as the stand-alone signal: real direction in 2019–22, none since.
- **The oppose class is empty.** An ORB breakout and a move the other way beyond 0.4 ATR can't both be true at entry, so the filter could only ever say "the breakout has already gone far". That kind of breakout-strength filter has failed before (the ORB arm-threshold test, 2026-09-21).
- **As pre-registered:** ATR-VWAP is kept only as the forward log, with no filter role. Not re-tuned.
