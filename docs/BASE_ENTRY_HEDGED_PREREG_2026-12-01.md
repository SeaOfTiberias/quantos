# Base entry and turnaround, hedged with a NIFTY short: pre-registration (2026-12-01)

**Asked by the user 2026-12-01** ("try the hedged version against nifty") after the base-entry test closed with no surviving rule (`docs/BASE_ENTRY_RESULTS_2026-11-30.md`). That run found the setups beat the same stocks bought on ordinary days (excess t 2.87 / 3.79 / 3.54) but lost money outright, and Arm 1b lost money from 2024. A short NIFTY future against each long turns "beats the market" into money if the stocks' gain is stock-specific and not just market beta. This is a new round with a new question. The setups, entries, stops and exits are **unchanged**; nothing in them is re-tuned.

Committed before any hedged number is computed. Research only; trading is paused.

## The trades

The same three arms, the same scan, seed, universe (AMFI top 500 in force), stressed delivery costs and data (local L1 store to 2026-10-23) as `scripts/measure_base_entry.py`:

- **Arm 1:** the user's VCP base (tight range, volume dry-up, volume-surge trigger).
- **Arm 1b:** a shallow base in an uptrend, entered the day the RSI/CCI/OBV confluence turns on.
- **Arm 2:** turnaround: 40% off the 52-week high, map CHoCH up, close above SMA50.

## The hedge

- **Size:** sell NIFTY near-month futures worth beta × the stock position at the same moment the stock is bought (the open of t+1).
  - Beta is the OLS slope of the stock's daily close-to-close returns on NIFTY's, over the 252 sessions up to and including t (signal bar; nothing after t).
  - It needs at least 200 paired returns, else beta = 1. Clipped to [0.25, 2.5].
  - The hedge is treated as fractional (a book nets its hedges across open positions into whole lots). That's a stated approximation.
- **Index prices:** NIFTY index bars (`~/.quantos/index_bars/NIFTY.csv`, NSE index close files) stand in for the future.
  - Entry: the NIFTY open on the stock's entry day.
  - Exit when the stock gaps through its stop at the open: the NIFTY open of that day.
  - Exit on an intraday stop, break-even or trail: the time is unknown, so use the **worse for the hedge** of that day's NIFTY open and close (the higher one, since the short covers). This is conservative.
  - Exit at the time limit or the data end: the NIFTY close.
- **Carry not credited.** A short future earns roughly the risk-free rate minus the index dividend yield over spot. It's left out (conservative) and reported separately, not scored.
- **Hedge costs,** per unit of hedge notional:
  - 1 bp per side for charges and slippage;
  - futures STT of 0.05% on every sell, at the 2026-04-01 rate applied throughout (conservative).
  - Each roll is a buy and a sell. The number of rolls is the count of month ends strictly between the entry day and the exit day.
  - Cost = (2 + 2 × rolls) × 1 bp + (1 + rolls) × 5 bp.

Hedged net R per trade = net R of the stock trade (unchanged) − beta × entry × [(NIFTY exit / NIFTY entry − 1) + hedge cost] / R. Here R is the stock trade's initial risk per share.

## Claims

The arms are scored separately. There are three claims, and each needs t ≥ 2.5 (kept from the earlier round's bar, which is stricter than Bonferroni over three):

| Claim | Arm |
|---|---|
| **H5** | Arm 1 hedged |
| **H6** | Arm 1b hedged |
| **H7** | Arm 2 hedged |

**A claim holds if all four of these hold:**

1. Mean hedged net R > 0, with the t on monthly means (months with ≥ 3 trades) ≥ 2.5.
2. Mean hedged net R > 0 in both halves (split 2022-07-01, as before).
3. Mean hedged net R > 0 from 2024-01-01 on. This is the regime that sank the unhedged version.
4. The bootstrap 95% interval of the monthly means (10,000 draws, seed 20261130) is above 0.

## Reported, not scored

- The beta = 1 hedge, and the carry-credited version (6.5% a year minus a 1.3% dividend yield, accrued over calendar days held).
- Hedged net R by year, with mean beta and mean hedge cost per trade.
- For Arm 1b: the late-entry placebo hedged the same way. If it matches the on-time trades, the edge is in the stock being in a base, not in the trigger day.

## What a pass means

A hold leads to a falsification round (criteria fixed before it runs), not to paper or live use. A fail closes the hedged version and isn't re-tuned (no other beta window, hedge index or exits).
