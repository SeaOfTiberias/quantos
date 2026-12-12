# ST-RSI round D: the put mirror, and BANKNIFTY re-entry (pre-registration, 2026-12-12)

**Asked by the user 2026-12-12**, after round C (`docs/ST_RSI_ROUND_C_RESULTS_2026-12-12.md`, fbb5276):
- **Part P:** "can we flip this to see if it also works for buying puts?"
- **Part B:** "rewrite for BN as suggested": re-entry on, and a first entry no earlier than 10:00.
- The NIFTY paper job for the round-C pick is built separately and does not depend on this round.

**Note on the premise:** round C's rule uses Supertrend(10, 2) and RSI(14) on 3-minute bars, with the D−1 range as the trend-day filter. Quantman defines pivot points and Bollinger Bands but uses **neither** in a condition, and neither is used here.

**Data and costs as in round C:**
- 3-minute index bars;
- current-week contracts as listed in the D−1 bhavcopy;
- real 1-minute option prices from ICICI Breeze (puts fetched for this round);
- 2026 charges plus the p75 half-spread, with fills at the open of the 1-minute bar starting at the signal close.

The put spread uses the call figures, because the recorded p75 was measured on calls; put spreads are reported next to them.

The window is 2019-04-01 .. 2026-11-27, with discovery to 2023-12-31. The same five gates apply (G1 PF > 1.15, G2 Sharpe > 0.60, G3 index-path time-matched placebo, G4 2024–26 net > 0, G5 DSR > 0.50), with **N = 319 + 4 + 8 = 331**.

## Part P: buying puts, the exact mirror (a confirmation round, 2 configurations × 2 indices = 4 trials)

| | P0 (mirror of Q0) | P1 (mirror of the round-C pick) |
|---|---|---|
| Entry | the first 3-minute close (09:18–15:00) with close < Supertrend(10, 2) **and** RSI(14) < 30 | the same, **and** close < **D−1 low** |
| Exit | the first close > Supertrend, or 15:15 | the same, plus an index stop at entry + 0.25 × D−1 ATR(14) (intrabar, on the 3-minute high) |
| Contract | current-week ATM **PE**, spot-based, bought | the same |
| Days | all (expiry days included) | all |

- One trade per session.
- P&L is in bps of index per option, the same unit as round C.
- **The placebo is direction-aware.** It uses the index move signed for a put: entry minus exit.
- **Both indices are graded separately.** Every cell that passes G1–G5 goes to 1-lot forward paper. These are mirrors of rules picked on the long side, so a pass is labelled **"mirror, untuned"**.
- **Expected headwind:** the index drifted up over 2019–26, so puts start with a drift against them. The placebo controls for this.

## Part B: BANKNIFTY re-entry and entry time (a tuning round, 8 configurations, BANKNIFTY only)

| Dimension | Values |
|---|---|
| Re-entry | off (as round C); **on**: after an exit, a later signal in the same session may enter again, at most **2 entries a session** |
| First entry | 09:18 (as round C); **10:00 or later** (signal closes 10:00–15:00) |
| Trend filter | none; beyond range (signal close > D−1 high) |

- **Fixed:** calls, all days, the Q0 exit plus the 0.25 ATR stop (the round-C pick's exit), and ATM current week.
- **Re-entry rules:**
  - A second entry needs a fresh signal on a bar close **after** the first trade's exit bar.
  - Its strike is ATM at its own signal.
  - Both trades count as separate trades in every statistic.
- **Pick:** the highest discovery Sharpe among configurations with at least 60 discovery trades that pass G1 and G2 in discovery. It is then graded on G1–G5 and labelled **"tuned"**.
- A pass goes to 1-lot forward paper. A fail ends with the next proposed round.

## Reported, not graded
- For both parts: by year, exit reason, DTE, entry hour, and the concentration of the profit (the top 10 trades' share).
- The rupees at 1 lot.
- Part P: put spreads from the recorded chains (Oct–Dec 2026), set against the call figures used.
- Part B: first trades against second trades, net per trade.

## Order of work
1. This document, committed before any P&L.
2. The request list for puts (both indices) and BANKNIFTY re-entry/late-entry calls not already cached, then the Breeze fetch on the VM, after market hours.
3. The full run. Results go to `docs/ST_RSI_ROUND_D_RESULTS_<date>.md`, committed before they are reported, with Lab entries.
