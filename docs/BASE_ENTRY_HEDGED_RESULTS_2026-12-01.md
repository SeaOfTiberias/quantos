# Base entry and turnaround, hedged with a NIFTY short: results (2026-12-01)

**Run:** 2026-12-01, once, as pre-registered in `docs/BASE_ENTRY_HEDGED_PREREG_2026-12-01.md` (20728e5, committed before any hedged number). Script `scripts/measure_base_entry_hedged.py`; output `research/base_entry/base_entry_hedged_full_run_2026-12-01.txt` (coverage check: `base_entry_hedged_check_2026-12-01.txt`). The trades are the 30 Nov run's, unchanged. Each long is hedged with a short NIFTY future of 252-session beta × notional, with conservative index exits, no carry, and futures STT and rolls charged. Research only; trading is paused.

## Verdict: all three FAIL (every check)

| Claim | Trades hedged | Unhedged net R | Hedged net R | t (monthly) | Halves | 2024+ | Bootstrap 95% |
|---|---|---|---|---|---|---|---|
| **H5** Arm 1, VCP base | 1,478 | +0.145 | **−0.042** | −0.63 | +0.028 / −0.095 | −0.249 | [−0.193, +0.104] |
| **H6** Arm 1b, base + confluence | 2,383 | +0.216 | **+0.023** | 0.43 | +0.056 / −0.003 | −0.177 | [−0.099, +0.167] |
| **H7** Arm 2, turnaround | 1,540 | +0.082 | **−0.172** | −5.12 | −0.210 / −0.116 | −0.206 | [−0.402, −0.178] |

Coverage: 98% of trades hedged. The rest are entry or exit days missing from the NIFTY file. Median beta is 0.77 / 0.79 / 1.01; mean hedge cost is 16 / 17 / 22 bp of notional.

## Reading

1. **The unhedged profit was the market.** Take out beta × NIFTY's move over each hold and almost nothing is left. Arm 1b falls from +0.216 R to +0.023 R; turnarounds go clearly negative.
2. **The 30 Nov "beats the control" finding doesn't carry over.** The control was the same stock bought on ordinary days, and those days also lost money. Beating them didn't mean beating the index.
3. **The good years were market years.** 2021 and 2023 (Arm 1b unhedged +0.48 / +0.93 R) shrink to +0.19 / +0.43 hedged. 2024–25 stay negative after hedging, so the recent losses are stock-specific, not market-driven.
4. **Turnarounds underperform the index** in 6 of 9 years (hedged). Their beta is above 1, so they fell more than the market when it fell.

## Reported, not scored

- **Beta = 1 hedge:** worse in every arm (−0.133 / −0.055 / −0.226 R).
- **Carry credited** (5.2% a year): Arm 1b +0.094 R (t 1.46), Arm 1 +0.024, Arm 2 −0.100. Even with the most favourable cost treatment, nothing reaches the bar.
- **Arm 1b late-entry placebo, hedged:** −0.010 R (t −0.41), against +0.023 on time. There is nothing to separate.

## Outcome

- H5–H7 fail.
- The hedged version is closed and not re-tuned: no other beta window, index (e.g. sector or midcap), carry assumption or exit.
- Together with the 30 Nov results, the base-entry and turnaround family has **no surviving rule, hedged or unhedged**.
