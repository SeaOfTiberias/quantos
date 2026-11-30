# E1 phase 1 results: selling the stock straddle across results

**Run:** 2026-11-30 evening IST, once, as signed off 2026-11-27 (`docs/E1_RESULTS_VOL_PREREG_2026-11-27.md`; h = 0.00744 committed first in 80f5a3b). Script `scripts/measure_results_straddle.py`; output `research/e1/e1_full_run_2026-11-30.txt`. Research only; nothing live changes.

## Verdict: DEAD

| Check | Value | Pass |
|---|---|---|
| 1. Net mean > 0, monthly-cluster t ≥ 2.0 | net **+0.35 bps** per event, t **0.11** (69 months, 5,137 events) | **no** |
| 2. Net mean > 0 in both halves | +0.37 / +0.33 bps | yes |
| 3. Event gross beats its control, paired t ≥ 2.0 | event gross +14.1 bps vs control +6.6 bps, paired t 2.80 (4,912 pairs) | yes |

**There is a results-day premium, and costs take all of it.** Straddles sold the evening before results lose more value overnight than the same straddle on an ordinary day (+14.1 against +6.6 bps gross), but after 2026 costs and the calibrated spread the event trade nets +0.35 bps, indistinguishable from zero. All three checks were needed; check 1 fails, so E1 is **dead**, reported as failed and not re-tuned: no other strike, expiry, timing, cost, haircut, window or stock filter is tried. E1 closes; per the desk plan the desk moves to E2 (dispersion).

## Reported, not scored

The first run printed only the verdict: the script had no code for the pre-registered "reported, not scored" tables. That code was added after the verdict (it cannot change it), and the run is repeated once to produce them; the repeat must reproduce the verdict above exactly. The repeat (same evening) reproduced the verdict dict exactly; `research/e1/e1_full_run_2026-11-30.txt` now holds the repeat's output.


| Year | Events | Gross bps | Net bps | Net at 2h bps |
|---|---|---|---|---|
| 2019 | 477 | +6.4 | -6.9 | -18.0 |
| 2020 | 477 | +14.8 | -0.2 | -12.6 |
| 2021 | 562 | +36.2 | +22.6 | +11.3 |
| 2022 | 659 | -0.7 | -12.9 | -23.0 |
| 2023 | 683 | -1.0 | -11.2 | -19.7 |
| 2024 | 674 | +16.0 | +4.5 | -5.0 |
| 2025 | 849 | +26.1 | +15.3 | +6.3 |
| 2026 | 756 | +1.2 | -9.7 | -18.8 |

All: gross +12.3 bps, net +0.3, net at 2h -9.6; mean cost 12.0 bps.
As % of premium: gross +1.21%, net -0.57%.

| Days P to expiry | Events | Net bps |
|---|---|---|
| <= 10 | 1262 | +2.1 |
| 11-20 | 1710 | -4.0 |
| > 20 | 2165 | +2.7 |

| Broadcast | Events | Net bps |
|---|---|---|
| after hours | 3817 | -1.5 |
| before or during hours | 1320 | +5.6 |

Top 10 stocks (>= 8 events), net bps: IEX +121 (21), ADANIPOWER +108 (8), BSOFT +81 (14), DMART +78 (8), IRCTC +75 (20), BERGEPAINT +73 (22), ABFRL +73 (16), BHEL +69 (31), UNITDSPR +69 (10), TATACOMM +67 (15)
Bottom 10: BALKRISIND -81 (26), CDSL -82 (8), APLAPOLLO -90 (8), CUB -91 (16), MUTHOOTFIN -95 (32), LTTS -107 (16), DIXON -109 (20), ADANIENSOL -120 (8), ADANIGREEN -125 (8), INDIAMART -148 (13)

Realized / implied move (quartiles): 0.16, 0.36, 0.67; share > 1: 12.1%

10 worst events (net bps): TATAMTRDVR 2019-10-25 -3358, OFSS 2024-01-17 -2102, GODREJCP 2021-05-11 -1575, CYIENT 2025-01-23 -1504, LTTS 2021-07-14 -1368, INDUSINDBK 2024-10-24 -1331, KAYNES 2026-05-13 -1260, DIXON 2023-01-25 -1248, WIPRO 2020-07-14 -1202, INDIAMART 2022-01-24 -1106

Control (ordinary-day straddle, same stock, 10 sessions earlier): 4912 pairs, net mean -3.8 bps, gross +6.6; event gross in those pairs +14.1.

### Reading

- **Gross +12.3 bps against a mean cost of 12.0 bps.** The trade is a wash after costs; at 2 × h it loses 9.6 bps.
- **Tails:** the 10 worst events lose 11-34% of spot-bps (TATAMTRDVR 2019-10 −3,358 bps); realized move exceeded the full straddle in 12.1% of events.
- The realized/implied ratio is not a mispricing measure here: the straddle prices its whole remaining tenor, not one night (as the pre-registration says).
- The stock table is reported only. No stock list is picked from it; E1 is closed.
