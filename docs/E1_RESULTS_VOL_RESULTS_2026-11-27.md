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

The first run printed only the verdict: the script had no code for the pre-registered "reported, not scored" tables. That code was added after the verdict (it cannot change it), and the run is repeated once to produce them; the repeat must reproduce the verdict above exactly. Tables follow below when it finishes.
