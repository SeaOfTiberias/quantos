# ST-RSI round F: the user's Quantman setup with all four entry conditions (pre-registration, 2026-12-13)

**Asked by the user 2026-12-13.**
- **The screenshot:** the Quantman entry has **four** conditions, not two:
  - current close above Supertrend;
  - RSI above 70;
  - current close above pivot R1;
  - current close above the upper Bollinger band.
- **What rounds C and D tested:** only the first two. The earlier screenshot was read as defining pivots and Bollinger Bands without using them in a condition (`docs/ST_RSI_ROUND_C_PREREG_2026-12-12.md`, note on the premise).
- **This round tests the rule as configured:**
  - **Version A:** one trade a day, with Re-Execute off as in the screenshot.
  - **Version B:** Re-Execute on.
- The user chose both indices and both versions.

**This is a confirmation round. Nothing is tuned:**
- A fail is reported as failed and is not re-tuned here.
- Related rules (round C Q0, v2) have already been read on 2024–26. This rule has never been run on any period.
- A pass still goes to forward paper before any capital decision. The trading pause still holds except for momentum v1.

## The rule (as configured in Quantman)

**Indicators,** on 3-minute index candles, computed continuously across sessions as in round C:
- Supertrend(10, multiplier 2);
- RSI(14), Wilder;
- Bollinger Bands(20, 2 SD) on closes (upper = SMA20 + 2 × population SD);
- daily Traditional pivots from D−1: P = (H + L + C) / 3, **R1 = 2P − L**.
  - D−1 H/L/C come from the 3-minute bars, as round C builds its daily values.
  - Diagnostic 7 found that this source moves about 2 in 85 signal days against official daily bars.

**Entry:** a 3-minute close in 09:18–15:00 with **all four** true:
1. close > Supertrend line;
2. RSI(14) > 70;
3. close > D−1 R1;
4. close > upper BB(20, 2).

**Contract:**
- Buy 1 lot, current-week ATM **CE**, spot-based.
- "Current week" is the nearest expiry listed in the D−1 bhavcopy. Since BANKNIFTY weeklies ended (Nov 2024), that is the monthly contract.
- The strike is the spot at the signal close, rounded to the strike step.

**Exit:** the first 3-minute close < Supertrend, or 15:15. There is no stop-loss, target or trailing stop.

**Days:** all sessions, expiry days included.

**Versions:**

| Version | Trades a session |
|---|---|
| **A** (as configured) | One. After the exit, the strategy is done for the day. |
| **B** (Re-Execute on) | Up to 3. |

Rules for B's later entries:
- A later entry needs all four conditions on a 3-minute close **after** the previous trade's exit bar.
- Each entry is ATM at its own signal.
- Every trade counts separately in all statistics.

**Trials:** 2 versions × 2 indices = 4. The deflated Sharpe uses **N = 331 + 8 (round E, committed) + 4 = 343**.

## Data, fills and costs (as round C)
- **Option prices:** real 1-minute expired-option prices from ICICI Breeze.
  - Contracts not already cached are fetched on the VM, outside market hours.
  - If a strike is missing, the fetcher retries ±1 strike, and the strike actually used is recorded.
- **Fills:** the open of the option's 1-minute bar that starts at the 3-minute signal or exit close, within 3 minutes.
- **Costs:**
  - 2026-04-01 option charges (`core/options/vrp/costs`);
  - plus the p75 recorded half-spread on each side (NIFTY 0.33% / 0.25% for 0 DTE / 1+ DTE; BANKNIFTY 0.47% / 0.33%).
- **Units:** P&L in bps of index per option, and rupees at 2026 lot sizes (NIFTY 65, BANKNIFTY 30).
- **Window:** 2019-04-01 .. 2026-11-27, with discovery to 2023-12-31.

## Gates (each of the 4 cells graded on its own)
- G1: discovery PF > 1.15.
- G2: discovery trade Sharpe > 0.60.
- G3: discovery index move beats the 95th percentile of the time-matched index-path placebo (200 seeds, round C method).
- G4: 2024–26 net > 0.
- G5: DSR > 0.50 on monthly returns, N 343.

A cell that passes all five goes to 1-lot forward paper, reviewed at 40 trades. A fail ends with the next proposed round.

## Reported, not graded
- **Quantman reconciliation:** each cell with no spread, and with charges in force on each trade date. This is to set against Quantman's ₹3,14,954 (2019-04 .. 2026-06).
- By year, exit reason, DTE, and entry hour.
- The top 10 trades' share of the profit.
- Rupees per lot.
- Version B only: first, second and third trades of the day separately.
- Overlap with the round C pick (close > D−1 high): what share of days both fire.

## Order of work
1. This document is committed before any P&L.
2. **Data check:**
   - signals per index, year and version (index data only);
   - the list of Breeze requests not already cached;
   - the fetch on the VM.
3. The full run. Results go to `docs/ST_RSI_ROUND_F_RESULTS_<date>.md`, committed before they are reported, with Lab entries and trade files.
