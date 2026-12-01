# E4 phase 2b results: naked L-swing legs as a book (2026-12-01)

**Run:** 2026-12-01, once, as pre-registered (`docs/E4_PHASE2B_NAKED_PREREG_2026-12-01.md`, dfdef95, before any P&L). Script `scripts/measure_e4_naked.py`; outputs `research/e4/e4_naked_check_2026-12-01.txt` and `research/e4/e4_naked_full_run_2026-12-01.txt`. The book was ₹10L (60% pledged NIFTYBEES, 40% cash), with 93 monthly cycles from 2019-02 to 2026-10 and 730 naked legs, held to X with no stop. Research only; trading is paused.

## Verdict: FAIL (checks 1 and 5)

| Check | Result | Holds |
|---|---|---|
| 1. Mean > 0, DSR > 0.95 (N 60) | **+88.7 bps a month** on B (t 2.86); SR 0.298 vs SR0 0.243; **DSR 0.623**; skew −4.17, kurtosis 27 | **no** |
| 2. Both halves > 0 | +158.8 / +17.0 | yes |
| 3. > 0 at 2 × h_otm | +73.9 | yes |
| 4. Max drawdown ≤ 25% of B | ₹2,20,825 (22.1%) | yes |
| 5. No margin shortfall | **8 normal days** (Sept–Oct 2019) and **27 stress days** (2020) | **no** |

**The book made ₹8.25L** on ₹10L over 7.7 years. The 60/40 account ends at ₹24.8L, against ₹16.5L for 60/40 alone and ₹20.9L for all NIFTYBEES.

It still fails, for two reasons:
- **It doesn't clear the luck bar:** after 60 tries on this family, its Sharpe isn't distinguishable from the best of 60 random ones.
- **It would have hit margin calls:** in Sept–Oct 2019 (the corporate-tax-cut rally ran through short calls) and in the March 2020 crash.

## Variants (reported, never chosen from)

| Book | Mean bps/month | t | DSR | Max DD | Total ₹ | Stops | Shortfall days (normal / stress) |
|---|---|---|---|---|---|---|---|
| naked, no stop (scored) | +88.7 | 2.86 | 0.623 | 22.1% | 8,24,783 | 0 | 8 / 27 |
| tight stop (loss 2× credit) | +32.3 | 0.94 | 0.119 | 32.6% | 3,00,743 | 98 | 0 / 23 |
| phase 2 stop (loss 3× credit) | +30.3 | 0.86 | 0.102 | 33.1% | 2,81,699 | 78 | 1 / 26 |
| stock closes through strike | +38.8 | 1.17 | 0.176 | 31.3% | 3,60,667 | 71 | 5 / 28 |
| puts only | −37.4 | −0.69 | 0.000 | 53.8% | −3,47,613 | 0 | 11 / 12 |
| calls only | +30.7 | 1.15 | 0.189 | 32.3% | 2,85,159 | 0 | 11 / 38 |
| B ₹20L | +46.3 | 2.94 | 0.643 | 11.0% | 8,61,478 | 0 | 0 / 0 |
| margin × 1.5 | +87.2 | 2.90 | 0.627 | 22.1% | 8,10,588 | 0 | 15 / 54 |

## Reading

1. **Stops destroy the edge, as expected.** The user's tight stop cuts the return by about two thirds and *deepens* the drawdown (32.6% against 22.1%). It sells the spikes that recover, and it doesn't stop the gaps.
2. **The tail is real and path-dependent.**
   - The puts-only book lost **₹3.68L on one BANDHANBNK put in March 2020** (77× credit) and ₹1.17L on PIDILITIND. That wiped its cash, and it never traded again.
   - The scored book escaped that put only because other stocks happened to fill its 10 slots that month.
   - Skew −4.2 and kurtosis 27 describe a book that earns steadily until one month takes a large share of everything.
3. **Bigger capital removes the margin calls** (₹20L: 0 shortfall days, drawdown 11%), but the return on capital halves, and it still fails the luck bar (DSR 0.643).

## Data defect found (makes the result look worse, not better)

The two worst legs are **corporate-action artifacts**, not losses:
- **TATAMOTORS PE 650, Oct 2025:** demerger on 2025-10-14; the future went from 660 to 396.
- **POWERGRID PE 240, Sept 2023:** 1:3 bonus on 2023-09-12; the future went from 265 to 192.

After the event, NSE adjusts the strikes. The cache can't find the old strike, so it values it as intrinsic value against the adjusted future, which makes fake losses of ₹2.01L and ₹1.18L (about ₹3.2L in all).
- **Check 5 fails without them:** the normal-day shortfalls are in Sept–Oct 2019.
- **Check 1 might move:** the effect on DSR is unknown and wasn't re-run, because that would be a post-result change.
- **Earlier phases:** the same fallback exists in phase 1 and phase 2 (spreads capped at width there). Open item: corporate-action handling in `measure_largecap_condor.exit_price`.

## Outcome

- Per the pre-registration, a fail **closes E4 for good**: no other stop, margin, capital or fourth structure in this round.
- This is the strongest result the desk has produced: positive in 7 of 8 years and robust to doubled spreads. It still fails, because its tail and its margin calls are what a real account would live through.
- No capital or live decision follows. Trading stays paused.
