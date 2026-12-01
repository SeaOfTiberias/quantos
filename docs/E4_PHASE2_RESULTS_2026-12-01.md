# E4 phase 2 results: the L-swing condor book on pledged-NIFTYBEES margin

**Run:** 2026-12-01, 05:5x IST, once, as signed off. Pre-registration `docs/E4_PHASE2_PREREG_2026-11-30.md` with amendments 1-3, all committed before any P&L. Script `scripts/measure_e4_book.py` (a31e862 .. 9f619fb). Full output `research/e4/e4_book_full_run_2026-12-01.txt`. Research only; trading is paused; nothing live changes.

## Verdict: FAIL (4 of 5 checks fail)

The book was ₹10L (60% pledged NIFTYBEES, 40% cash), 93 monthly cycles 2019-02 .. 2026-10, with 669 spreads and 88 stops.

| Check | Result | Holds |
|---|---|---|
| 1. Money: mean > 0 and DSR > 0.95 (N 50) | mean **−3.2 bps/month** on B (t −0.18); SR −0.019/month vs SR0 0.236; DSR 0.006; skew −1.92, kurtosis 7.8 | **no** |
| 2. Both halves > 0 | +18.0 (to 2022) / **−24.9** (2023 on) | **no** |
| 3. > 0 at 2 × h_otm | −24.4 | **no** |
| 4. Max drawdown ≤ 25% of B | ₹1,98,794 (19.9%) | yes |
| 5. No margin shortfall | 0 days normal; **27 days under stress** (Feb-Apr 2020) | **no** |

Over the whole period, the option book lost ₹30,120. 60/40 NIFTYBEES and cash alone ended at ₹16.52L; with the book it ended at ₹16.22L. All in NIFTYBEES it ended at ₹20.87L.

## Reported, not scored (none can be adopted from this run)

| Book | Mean bps/month | t | DSR | Max DD ₹ | Total ₹ | Stops | Shortfall (normal / stress) |
|---|---|---|---|---|---|---|---|
| wing 5 (scored) | −3.2 | −0.18 | 0.006 | 1,98,794 | −30,120 | 88 | 0 / 27 |
| wing 4 | +0.6 | 0.04 | 0.013 | 1,98,695 | +5,564 | 92 | 0 / 23 |
| wing 6 | −8.9 | −0.47 | 0.002 | 2,22,954 | −82,590 | 91 | 1 / 28 |
| wing 8 | −18.3 | −1.09 | 0.000 | 2,01,308 | −1,70,158 | 62 | 1 / 31 |
| puts only | −6.6 | −0.40 | 0.003 | 2,31,477 | −61,543 | 72 | 0 / 0 |
| calls only | +0.9 | 0.07 | 0.015 | 1,30,579 | +8,696 | 37 | 2 / 36 |
| RSI filter | −12.9 | −0.99 | 0.000 | 1,70,113 | −1,20,165 | 63 | 0 / 6 |

No wing distance works. The nearest neighbour (4 strikes) is flat at t 0.04, and wider wings are worse. The club's RSI filter makes the book worse.

By year (₹): 2019 −45,176; 2020 +1,18,339; 2021 +40,270; 2022 −29,011; 2023 +6,394; 2024 −20,129; **2025 −87,183**; 2026 −13,623.

- Worst cycles: 2019-09 −78,196; 2025-10 −49,354; 2025-04 −46,981; 2022-06 −46,747; 2024-03 −41,557.
- Leakage from the ex-ante results rule: 23 positions, −₹11,069.

## Why phase 1's edge did not survive as a book (reading, not tested)

- **Phase 1 measured naked legs, held to X.** The book pays for a wing on every spread: the wing's premium plus a second leg's spread and costs. On these far strikes, the wing takes about a third to a half of the short leg's premium (the user's 2026-11-30 prices show the same).
- **The stop turns drawdowns that would have recovered into realised losses.** 88 stops in 669 spreads.
- **The results rule has to be ex ante.** It skips 45% of stock-months and still leaks 23 positions.
- **2023 onwards is negative.** That is the period where phase 1's lane excess was concentrated (+15.9 bps), so per-leg information did not translate into book P&L.

## Consequence

The L-swing lane passed phase 1 and its falsification as a statement about **single legs**. It **fails as a tradable book** with wings, a stop, caps and real margin. Per the pre-registration, nothing is re-tuned in this round: no other wing, stop, size, cap or filter. E4 closes with no tradable rule. Trading stays paused.
