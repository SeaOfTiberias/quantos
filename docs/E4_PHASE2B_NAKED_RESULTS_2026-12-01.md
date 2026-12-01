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

## Corporate-action fix and corrected run (2026-12-01, after the scored run; disclosed)

**Fix (`corp_action` in `scripts/measure_e4_naked.py`, tests added):** a stock is skipped at entry if either of these holds:
- a split or bonus in `data_cache/l1_store/actions.json` has its ex-date in (E, X];
- its future moves > 20% overnight on a day the sold strike's mark equals intrinsic value (the strike left NSE's file: re-struck contracts; demergers are not in actions.json).

These events are announced weeks ahead, so a live book would avoid them. It removes 3 stock-cycles: BAJAJFINSV 2022-09 (split + bonus), POWERGRID 2023-09 (bonus) and TATAMOTORS 2025-10 (demerger). The scored run above is unchanged and remains the pre-registered verdict.

**Corrected run** (`research/e4/e4_naked_full_run_corrected_2026-12-01.txt`):

| Book | Mean bps/month | t | DSR | Max DD | Total ₹ | Shortfall days (normal / stress) |
|---|---|---|---|---|---|---|
| naked, no stop | **+123.3** | **7.16** | **0.999** | 14.9% | 11,46,854 | **8 / 27** |
| tight stop (loss 2× credit) | +70.4 | 3.32 | 0.780 | 12.1% | 6,54,398 | 0 / 23 |
| stock closes through strike | +76.8 | 4.06 | 0.916 | 16.4% | 7,14,322 | 5 / 28 |
| puts only | −37.4 | −0.69 | 0.000 | 53.8% | −3,47,613 | 11 / 12 |
| calls only | +30.7 | 1.15 | 0.189 | 32.3% | 2,85,159 | 11 / 38 |
| B ₹20L | +63.6 | 7.10 | 1.000 | 7.5% | 11,83,550 | **0 / 0** |
| at 2 × h_otm | +109.8 | 6.31 | 0.996 | 14.9% | 10,21,398 | 11 / 31 |

The corrected ₹10L book holds checks 1–4 and **still fails check 5** (margin calls in Sept–Oct 2019 and 2020). The ₹20L variant holds all five, but it was a reported variant and is not promoted to a verdict. **E4 stays closed as a research claim; the corrected book goes to forward paper tracking (user, 2026-12-01).**

### Slot-order check (criteria fixed before it runs)

The puts-only book was ruined by one BANDHANBNK put in March 2020 (−₹3.68L). The full book avoided it only because AMFI-rank order filled the 10 slots with other stocks first. To measure how much the result rests on that ordering:
- run the corrected ₹10L book and the ₹20L book with the candidates shuffled within each cycle;
- 500 seeded shuffles (seed 20261201).

**Reported:**
- the 5th, 50th and 95th percentile of total ₹;
- the share of shuffles with max drawdown > 25% of B;
- the share with a cash-wiping loss (cumulative P&L below −40% of B at any close);
- the share with any normal-day shortfall.

**The result is called order-robust if,** for the ₹20L book:
- the 5th-percentile total > 0;
- drawdown > 25% in < 5% of shuffles;
- a cash-wiping loss in < 1% of shuffles.

Otherwise the paper track runs, but the backtest is described as resting on stock order.

### Slot-order check: result (2026-12-01, run once; `research/e4/e4_naked_shuffle_2026-12-01.txt`, script `research/e4/e4_naked_shuffle.py`)

| Book | Total ₹ p5 / p50 / p95 | Max DD > 25% | Cash-wiping loss (< −40% of B) | Any normal-day shortfall | Max DD median / p95 |
|---|---|---|---|---|---|
| ₹10L | −5,64,905 / +6,42,215 / +10,92,017 | 82.0% | **23.2%** | 100% | 38.1% / 66.5% |
| ₹20L | −5,44,245 / +6,93,597 / +10,84,977 | 50.0% | **1.8%** | 68.4% | 25.0% / 43.9% |

**NOT order-robust** (₹20L: 5th percentile < 0, drawdown > 25% in 50%, wipe-out in 1.8%; all three criteria fail).
- The corrected backtest's t 7.16 rests on the AMFI-rank order keeping the 10 slots away from the few legs that blow up (BANDHANBNK and PIDILITIND puts in March 2020 among them).
- Rank order isn't pure luck: it prefers the largest companies, and shuffling admits more rank 30–50 names. This check can't separate the two.
- The median ordering still makes about ₹6.4–6.9L, but a book that is wiped out in about 1 in 4 orderings at ₹10L isn't one to put money into on this evidence.

The paper track runs as scored (rank order, ₹10L), with the return on ₹20L also shown. It is evidence-gathering only.
