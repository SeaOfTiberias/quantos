# E2 phase 1 results: implied-correlation premium on NIFTY (2026-12-01)

**Run:** 2026-12-01, once, as signed off (`docs/E2_DISPERSION_PREREG_2026-12-01.md`, amendment 1 af2967d; worked cases 1e0371e shown to the user first). Script `scripts/measure_e2_dispersion.py`; output `research/e2/e2_full_run_2026-12-01.txt`. 94 monthly cycles, 2019-02 to 2026-11, all measured (n = 18–20 stocks each). Research only; trading is paused.

## Verdict: DEAD (all three checks fail)

| Check | Result | Holds |
|---|---|---|
| Mean P > 0, t ≥ 2.0 | P = ρ_imp − ρ_real = **−0.003** (t −0.24) | no |
| > 0 in both halves | −0.029 / +0.022 | no |
| > 0 without the best year (2024) | −0.010 | no |

NIFTY's ATM implied vol was **not** rich relative to its 20 largest constituents' implied vols and their realised co-movement. The premium is about zero on average:
- **Calm months:** small positive gaps (2023–26: +0.012 to +0.047 by year).
- **Correlation spikes:** large negative gaps, such as 2020-03 at −0.40 and 2019-09 at −0.26.

## The cost screen (reported)

A ₹10L short NIFTY ATM straddle against vega-matched long straddles on the 20 stocks, E → X, no hedge:

| Measure | Per cycle |
|---|---|
| Gross | **−₹1,552** (t −1.17) |
| Costs | ₹1,399 |
| Net | **−₹2,951** (t −2.17) |

The trade loses before costs, and costs double the loss. The worst cycle was 2020-03, at −₹64,782.

## Reading (reported, not scored)

- **Stock options carried the larger variance premium in 7 of 8 years.** By year, the weighted stock implied-minus-realised variance (+2.7 to +18.3 bps of total variance) exceeds NIFTY's (−25.7 to +5.5). In India over 2019–26, stock options were the richer side, the opposite of the dispersion thesis. This is in total variance, where stocks are naturally larger, and isn't tested here.
- **Drops:** corporate actions (HDFCBANK 2019-09 split, BAJAJFINSV 2022-09, RELIANCE 2024-10 bonus), the 2020-03 crash movers (BAJFINANCE, AXISBANK), NESTLEIND's untraded ATM options through 2021, and HDFC's 2023-07 merger.
- **Low correlation levels (about 0.2–0.4):** these come from treating NIFTY as the 20-stock basket. The same bias applies on both sides and cancels in P.

## Outcome

- E2 is closed with no tradable rule. It's not re-tuned (no other constituent count, tenor or weighting), and there's no phase 2.
- The desk plan's three slates are now all measured: E3 dead (11-27), E1 dead after costs (11-30), E4 closed (12-01; the naked book is on forward paper tracking only), E2 dead (12-01).
