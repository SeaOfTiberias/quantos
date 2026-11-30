# E4 phase 2: the L-swing condor book on pledged-collateral margin (pre-registration, 2026-11-30)

**Status: signed off 2026-11-30** (the user set the haircut at 6% and left the wing distance to Claude; the ₹5L 60/40 book and the 25% drawdown bound stand as drafted). No code run yet, no data check, no P&L. Research only: trading is paused (2026-11-02), and nothing live changes whatever the result.

**Builds on:**
- phase 1, `docs/E4_LARGECAP_CONDOR_PREREG_2026-11-29.md`;
- its results and falsification, `docs/E4_LARGECAP_CONDOR_RESULTS_2026-11-29.md` (L-swing ALIVE, 13e812d; falsification passed, 8f2010e);
- the collateral note, 9b7927a.

## Question

Phase 1 showed that single short legs placed just outside the 20-session range are worth selling, as a cycle average across stocks. Phase 2 asks whether a **real book** of these trades makes money after costs, with real constraints:
- defined-risk condors;
- a stop;
- a cap on positions;
- margin drawn from pledged NIFTYBEES plus cash.

Specifically, does it make money without a margin shortfall or an unacceptable drawdown, including through March 2020?

## What phase 1 did that a live book can't: the results exclusion

Phase 1 skipped stock-cycles with a results broadcast inside the holding window, using the **actual** broadcast time. At entry (~21 days before expiry), the date is often not yet announced. Those excluded stock-cycles averaged **−81 bps**, so this matters.

Phase 2 uses an **ex-ante** rule built only from data known at E:

- **Predicted date** = the stock's results broadcast for the same fiscal quarter one year earlier, plus 364 days.
- **Skip the stock-cycle** if the predicted date falls in (E − 10 days, X + 10 days].
- **No prior-year event** (a new listing or a data gap): skip if (E, X] overlaps the SEBI deadline window for the quarter just ended. That window runs from the day after quarter end to 45 days after (60 for March).
- **Leakage**, reported: results that did land inside a traded window, their count and their P&L. This is a cost the live book will pay.

## The book (frozen)

**Signal:**
- At E (the first session ≤ 21 calendar days to the monthly expiry), the phase 1 universe (AMFI top 50 with a stock future at E) minus the ex-ante results skips.
- Per stock, L-swing as in amendment 1:
  - **put** = the highest traded strike below the 20-session low;
  - **call** = the lowest traded strike above the 20-session high;
  - each side is sold only if its |delta| is in [0.07, 0.15], with no walking.

**Structure:** each sold side becomes a vertical spread.
- **The wing** is the 5th listed strike further out than the short strike (the club's Strategy 2).
- If the wing did not trade at E, take the nearest traded strike further out, up to the 8th. If there is none, that side is not sold. Nothing is ever naked.
- A stock with both sides is an iron condor. A stock with one side is a single vertical.

**Book size and selection:**
- **Book capital B = ₹5,00,000**, held as 60% NIFTYBEES (pledged collateral) and 40% cash.
- **1 lot per stock**, at most **10 stocks** at once, at most **3 per sector** (current NSE sector lists, `data_cache/nse_sector_lists`).
- When more qualify, they are taken in AMFI rank order.
- Each new position must also pass the margin rule below at entry, or it is skipped (counted).

**Lot size:**
- The F&O bhavcopy's lot field where present (new format).
- Before that, NSE's minimum contract value rule: lot = ⌈₹5,00,000 / F at E⌉, rounded up to a multiple of 25.
- The data check compares the proxy with the real field where both exist and reports the error.

**Exits, all mechanical (a model never decides an exit):**
1. **Stop:** a spread is closed at the close of any session from E+1 to X where its buy-back cost reaches the credit plus **3 × the credit** (a loss of 3 × credit). We have no intraday option history, so a gap is filled at that close.
2. **Otherwise** the spread is closed at X's close: the close if traded, else settlement, else intrinsic, as in phase 1.

**Costs:**
- 2026 rates on every leg (`core/options/vrp/costs.py`), STT on sold premium.
- The phase 1 haircut max(h_otm × price, ₹0.025) per leg per side, with h_otm = 0.0373. The wings pay the same haircut.

## Margin and collateral (the user's design, 2026-11-30)

**Margin proxy per position:**
- (the wider spread's width × lot), plus 2% of F × lot as exposure margin.
- Before the run, checked against the broker's margin calculator on 5 live condors. If the proxy is more than 20% below the broker's figure, it is scaled up by the worst ratio, and that scale is committed before the run.

**Collateral, marked daily:**
- The NIFTYBEES holding is marked with the NIFTY near-month futures close (NIFTYBEES tracks NIFTY; the store has no NIFTYBEES bars). It is valued at (1 − haircut).
- **haircut = 6%**: the user's broker (ICICI Direct, Shares as Margin) takes NIFTYBEES at a 6% haircut (user, 2026-11-30).

**The rule, checked at every close:**
- margin needed ≤ collateral after haircut + cash;
- **and** cash ≥ 50% of margin needed (SEBI: non-cash collateral covers at most half).

A day that breaks either is a **shortfall day**. In the simulation it is closed from cash that is never part of the book. It is counted, not hidden.

## Verdict: phase 2 PASSES only if all hold

1. **Money:** the book's monthly net return (option P&L ÷ B) is > 0 with a **deflated Sharpe ratio > 0.95**:
   - **50 trials**: 46 on record (the Strategy Lab registry, 2026-11-30) plus the four wing distances computed in this run (4, 5, 6 and 8 strikes), counted even though only 5 is scored.
   - Bailey and López de Prado's formula, using the monthly returns' skew and kurtosis.
   - The variance of trial Sharpes is taken as 1/T (no per-trial Sharpes on record).
   - The code is new: deterministic and unit-tested before the run.
2. **Both halves:** mean monthly net return > 0 for cycles expiring before 2023-01-01, and from 2023-01-01.
3. **Wider spreads:** still > 0 with h_otm doubled and the floor at ₹0.05 (as phase 1 check 3).
4. **Drawdown:** the option book's maximum peak-to-trough drawdown is **≤ 25% of B**.
5. **No margin shortfall** on any day, at the frozen size:
   - over the whole history (2019-02 to 2026-11);
   - and on a stress overlay with the haircut doubled (12%) and the margin proxy × 1.5 on these days: 2020-02-20 to 2020-04-30, 2022-05-01 to 2022-07-15, and 2024-06-03 to 2024-06-07.

A failed check is reported as failed and not re-tuned in this round: no other wing, stop, size, cap or filter is tried.

## Reported, not scored

- **Wings 4, 6 and 8 strikes out** (8 = the club's Strategy 4), the same book otherwise. These are **neighbours, never chosen from**: picking the best of several wing distances on the same history would fit the noise. If 5 passes but 4 and 6 both fail check 1, the result is called fragile.
- **The dual RSI(14) regime filter** (weekly RSI over 3 years and daily over 2 years, both in 40-60), against the book without it. It is reported only: price-direction filters went 0 for 8 here. It cannot be adopted from this run.
- Puts-only and calls-only books (phase 1 found the information on the put side and the net on the call side).
- Positions by year; stops hit; the worst 10 cycles; months with a shortfall under stress; leakage from the results rule.
- **The combined account:** the option book plus the NIFTYBEES holding's own return, against NIFTYBEES alone.

## Before the run

1. Code `scripts/measure_e4_book.py`, with unit tests on synthetic rows:
   - wing choice and the walk-out limit;
   - spread pricing and the stop;
   - the ex-ante results rule;
   - the lot proxy;
   - the margin and collateral checks;
   - the DSR.
2. Margin proxy and haircut calibration (above), committed.
3. **Data check**, counts only: positions per cycle, sides skipped by reason, wings walked out, ex-ante skips against phase 1's actual exclusions, and the lot proxy error.
4. **Worked cases**, shown to the user: 5 cycles, legs, wings, margin and the stop path. No book P&L.
5. The full measurement runs once. Results go to `docs/E4_PHASE2_RESULTS_2026-11-30.md`, committed before they are reported.

Trading stays paused until the user lifts it, whatever the result.

## Amendment 1 (2026-12-01, before the data check reported and before any P&L): margin proxy

The broker check (ICICI Direct margin calculator, 1 lot, 29 Dec 2026 expiry, "final margin" with the margin benefit):

| Position | ICICI | Draft proxy (wider side) | Amended proxy (both sides) |
|---|---|---|---|
| RELIANCE 1260/1210 PE spread | ₹44,888 | ₹38,930 (13% under) | ₹38,930 (13% under) |
| RELIANCE 1260/1210 PE + 1520/1580 CE condor | ₹71,571 | ₹43,930 (39% under) | ₹68,930 (4% under) |

ICICI charges close to both sides of a condor. The draft proxy (wider side only) is 39% under, so the frozen rule would scale it by 1.63, which overstates single spreads by ~40%. Instead the proxy's shape changes: **margin = (sum of the open spreads' widths × lot) + 2% of F × lot**. It is within 20% of both broker figures, so **MARGIN_SCALE = 1.0**. More broker checks (other stocks), if the user sends them, can only raise the scale before the full run, never lower it.

## Amendment 2 (2026-12-01, from the data check's counts, before any P&L): book size and data window

The data check (`research/e4/e4_book_check_2026-12-01.txt`, counts only) on ₹5L: 6.2 positions a cycle; 439 stocks turned away for a full book and 173 for margin; about 13 stocks qualify per cycle before the caps. The ₹5L book cannot hold the 10 positions the design caps at. The user offered more capital (2026-12-01).

- **B = ₹10,00,000**, still 60% pledged NIFTYBEES and 40% cash (₹4L). Sizing: 10 positions at about ₹50k margin each (mostly single verticals) is about ₹5L normally and ₹7.5L on a stress day, which needs ₹3.75L cash under the half-cash rule. Backtest only; any live capital is the user's separate decision.
- Every other rule is unchanged. The verdict checks are relative to B (monthly return on B, drawdown ≤ 25% of B).
- **Data window:** a cycle whose E is after the local L1 store's last bar (2026-10-23) has no L-swing levels. It is dropped and reported (the 2026-11 cycle), not counted as a zero month.
- Reporting fixes: the lot proxy error is split at 2024-11-20 (SEBI's ₹15L contract value); "book full" is now counted only for stocks that otherwise qualify.

## Amendment 3 (2026-12-01, from the second data check and the worked cases, before any P&L)

- **Lot proxy:** against the real lot field where both exist under the ₹5L contract-value regime (550 stock-cycles, 2024-07 to 2024-11), ⌈₹5L / F⌉ was 32% short (median). That would understate every rupee figure from 2019 to mid-2024 by about a third. The proxy becomes ⌈₹7.35L / F⌉ (₹5L / 0.68) to a multiple of 25. Real lots are used wherever the field exists, as before.
- **Spread marks are clamped to [0, width].** On untraded days the settlement price can put the wing above the short (the worked cases showed −5.45 on HDFC 2022-12). A vertical's buy-back can't be negative or exceed its width.
- **Sectors:** 13 stocks missing from today's NSE sector lists (HDFC, LICI, ICICIPRULI, BANDHANBNK, IRFC, HDFCAMC, HAL, LTIM/LTI, DMART, BERGEPAINT, INFRATEL, HYUNDAI) get their NSE industry, so the 3-per-sector cap covers them; before, each was its own sector.
