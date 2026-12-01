# E4 phase 2b: naked L-swing legs as a book, no wing: pre-registration (2026-12-01)

**Asked by the user 2026-12-01:** "Why can't we try E4 without the protective wing? Replace the wing with a tight stop loss?"

Phase 1 measured **naked** L-swing legs held to X: +17.4 bps per cycle, t 3.39, falsification passed. Phase 2 (`docs/E4_PHASE2_RESULTS_2026-12-01.md`) failed as a book once a wing was bought and a 3× credit stop was added. Phase 2b asks whether the naked legs, the version that passed, survive as a book with real margin, caps and stress.

This is a new structure on the same edge, which makes it the third try (phase 1 legs, phase 2 spreads, phase 2b naked). The multiple-testing count is raised below.

Committed before any book P&L. Research only; trading is paused; no capital decision.

## Legs (unchanged from phase 1 and 2)

- **Universe:** the top 50 by AMFI rank with stock futures.
- **Entry:** E is the session after the previous expiry; X is the session before this expiry.
- **Strike:** the first traded strike outside the 20-session low (puts) or high (calls), only if |delta| is in [0.07, 0.15].
- **Both sides:** if both sides qualify, both are sold (a strangle).
- **Data:** the cached cycle data (`data_cache/e4_book_cycles.pkl`), lot sizes (real or the ₹7.35L proxy), the ex-ante results rule, sector caps (3), at most 10 stocks, the half-spread h_otm and costs (`p1.leg_cost`).

## What changes

1. **No wing.** Each side is one short option.
2. **Scored version: no stop.** It's held to X, as in phase 1. The reasons it isn't a tight stop:
   - far out-of-the-money stock options fill badly in a spike;
   - their premiums jump on implied volatility without the stock moving;
   - phase 2's stop already turned recoverable moves into losses;
   - a stop doesn't help against gaps, which are the real risk.

   The gap risk is carried by margin, caps and the stress test.
3. **Margin per short leg = frac × F × lot,** with F updated daily.
   - **Calibration:** ICICI quoted 2026-12-01 RELIANCE 1260 PE short, quantity 500: **₹73,515.68**, against F ≈ ₹1,391.70 (spot 1,383.4 plus about 0.6% near-month carry; the live quote was unavailable). That gives k_ref = **0.1056**.
   - **Volatility scaling:** frac_i = k_ref × max(1, σ_i / σ_med), where σ_i is the standard deviation of the stock's daily close-to-close log returns over the 60 L1-store sessions up to and including E, and σ_med is the median σ across that cycle's universe. Riskier stocks are charged more, never less. RELIANCE is treated as a median-volatility stock (conservative for it).
   - **A strangle is charged both legs in full** (conservative; brokers usually charge less).
   - Mark-to-market losses reduce cash, as in phase 2.
4. **Collateral and stress** as phase 2:
   - B = ₹10L: 60% pledged NIFTYBEES (6% haircut), 40% cash;
   - cash ≥ 50% of margin;
   - stress windows 2020-02-20..04-30, 2022-05-01..07-15 and 2024-06-03..07, with the haircut at 12% and margin × 1.5.

## Pass criteria (phase 2's five, unchanged)

1. Mean monthly return on B > 0 and deflated Sharpe > 0.95, with **N = 60** (phase 2's 50 plus phase 2's seven variants, plus this structure, rounded up).
2. Both halves > 0 (split 2023-01-01).
3. > 0 at 2 × h_otm (floor ₹0.05).
4. Max drawdown ≤ 25% of B.
5. No margin shortfall, normal or stress.

## Reported, never chosen from

- **The user's tight stop:** close at the close when the buy-back is ≥ 3 × credit (a loss of 2 × credit).
- **Phase 2's stop:** buy-back ≥ 4 × credit.
- **A stop on the stock:** close the leg at the close when the stock future closes beyond the short strike.
- **Sides:** puts only; calls only.
- **Capital:** B = ₹20L, the same caps (the user's offer to raise capital; not a decision).
- **Margin:** × 1.5.
- **Tails:**
  - the 10 worst single legs (₹ and multiple of credit);
  - by-year totals;
  - the worst cycles;
  - results leakage;
  - the combined 60/40 account against NIFTYBEES alone.

## Outcome rules

- A **pass** leads to falsification checks (criteria fixed before they run) and nothing live. The pause, capital and the order rule are untouched.
- A **fail** closes E4 for good: no other stop, margin or size in this round, and no fourth structure on this edge.
