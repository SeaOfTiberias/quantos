# E4 phase 1 results: far out-of-the-money options on the 50 largest stocks

**Run:** 2026-11-30, 17:2x-17:5x IST, once, as signed off (pre-registration `docs/E4_LARGECAP_CONDOR_PREREG_2026-11-29.md`, amendment 1, h_otm = 0.0373 committed first in 80f5a3b). Script `scripts/measure_largecap_condor.py`, full output `research/e4/e4_full_run_2026-11-30.txt`. Research only; trading is paused; nothing live changes.

## Verdict

| Arm | Net mean bps/cycle | t | Both halves | At 2 × h_otm | Without best year | ALIVE | Lane carries information |
|---|---|---|---|---|---|---|---|
| **Delta (10-delta strangle, the baseline)** | −1.9 | −0.10 | no (−1.6 / −2.2) | −7.9 | −9.8 | **FAIL** | — |
| **L-swing (20-session low/high)** | **+17.4** | **3.39** | yes (+19.0 / +15.8) | +14.6 | +13.6 | **ALIVE** | **yes**: excess +8.9 bps, t 2.57 (bar 2.5), halves +2.0 / +15.9 |
| L-pivot (monthly S2/R2) | −4.0 | −0.25 | no | −7.7 | −8.8 | FAIL | no (excess −4.1, t −0.89) |
| L-map (L1 map v3 zones) | +8.3 | 0.62 | no (−5.4 / +22.7) | +5.6 | +4.2 | FAIL | no (excess +6.9, t 1.06; low power, 281 legs, stated before the run) |
| L-atr (F ∓ ATR14 × √n) | +6.5 | 0.53 | yes | +2.1 | +1.7 | FAIL | no (excess −0.0, t −0.00) |

1. **The plain 10-delta strangle fails all four checks.** Far out-of-the-money options on the largest stocks were not overpriced after costs over 2019-2026 (94 cycles, 7,391 legs): March 2020 alone cost 1,499 bps, and 2025-2026 are negative.
2. **The club's support/resistance rule, drawn as the 20-session swing range, passes.** Selling only the first traded strike outside the 20-session low/high, and only when its |delta| is in 0.07-0.15, is ALIVE on all four checks and beats delta-matched strikes on other stocks in the same cycle (t 2.57 against the Bonferroni bar of 2.5). The rule is the user's (the Passive Income Club's), not the system's.
3. **Pivot, map and ATR lanes fail.**

## Read with care (before anything is built)

- **The lane test passes narrowly.** t 2.57 against 2.5, and the first-half excess is only +2.0 bps; most of it is from 2023 on (+15.9).
- **Fewer, more selective legs.** L-swing sells 1,680 legs, about 18 per cycle against 78 for the baseline: the lane is usually so close to the price that the first strike outside it is above 0.15 delta, and the side is skipped.
- **Probable mechanism, unverified:** after a sharp fall the price sits at its 20-session low, the put side is skipped, and the stock is not sold puts into the fall. 2020 is the arm's *best* year (+44 bps) while the baseline lost 64.
- **Results months matter.** Excluded results stock-cycles average −81 bps (68 cycles). Any live rule must skip them.
- Per the falsify-before-building rule, independent checks run before any phase 2 or sizing: below.

## Falsification checks to run next (not part of the verdict; reported as they come)

1. Block bootstrap of the cycle excess (resampling cycles), for an interval that does not lean on the t-statistic.
2. Leave-one-year-out excess and net mean.
3. Puts and calls separately.
4. A placebo lane: the same rule with the 20-session window lagged by 20 sessions (stale levels). Expected excess about zero; if it is as large, the swing level is not what carries the effect.
5. Neighbouring windows (10 and 30 sessions), reported only, never chosen from.

**What counts as holding** (fixed 2026-11-30 before the checks run; `--falsify` mode, which reads only X, as the verdict does):

| Check | Holds if |
|---|---|
| 1. Bootstrap | the 95% interval of the cycle excess is above 0 |
| 2. Leave one year out | the excess stays > 0 with every single year removed |
| 3. Puts and calls | reported only; if one side carries the whole excess, the rule is described as that side's rule |
| 4. Lagged placebo | the placebo's excess has t < 2.0 **and** is less than half of L-swing's |
| 5. Neighbours | reported only; if both the 10- and 30-session windows show excess ≤ 0, the result is called fragile |

**The falsification passes** if checks 1, 2 and 4 hold. If it fails, L-swing gets no phase 2 in this round.

## Reported, not scored (baseline)

| Year | Cycles | Gross bps | Net bps | Put net bps/leg | Call net bps/leg |
|---|---|---|---|---|---|
| 2019 | 11 | +10.6 | +4.3 | +1.9 | +0.9 |
| 2020 | 12 | −52.7 | −63.7 | −120.8 | +28.3 |
| 2021 | 12 | +56.9 | +52.1 | +30.5 | +20.5 |
| 2022 | 12 | +7.8 | +1.5 | −11.5 | +7.4 |
| 2023 | 12 | +35.5 | +31.5 | +13.6 | +16.0 |
| 2024 | 12 | +7.6 | +2.1 | −3.8 | +11.9 |
| 2025 | 12 | −11.0 | −16.8 | −26.3 | +2.1 |
| 2026 | 11 | −21.4 | −27.8 | −14.5 | −15.5 |

- Legs finishing in the money: 6.5% against a mean |delta| sold of 0.100 (priced about right).
- Legs whose buy-back reached 4 × the credit at some close: 742 of 7,391.
- 10 worst cycles (net bps): 2020-03 −1,499; 2019-07 −282; 2026-01 −267; 2026-11 −208; 2024-01 −204; 2025-08 −204; 2022-06 −172; 2022-09 −147; 2025-06 −122; 2022-05 −116.
- AMFI rank 1-20 −2.9 bps (t −0.16); rank 21-50 −0.0.

L-swing by year (net bps): 2019 −1, 2020 +44, 2021 +31, 2022 +1, 2023 +14, 2024 +20, 2025 +17, 2026 +11. In the money 6.6% vs delta-matched controls 7.3%.

## Next

Falsification checks 1-5. Phase 2 (the condor portfolio with wings, pledged-NIFTYBEES margin, wrong-way stress) gets its own pre-registration only for L-swing, and only if the checks hold. Trading stays paused.
