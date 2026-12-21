# Intraday funnel on F&O stocks (daily pool, 5-minute arm and trigger): pre-registration (SIGNED OFF 2026-12-18)

**Asked by the user 2026-12-18:** test the intraday watcher's funnel before it is trusted with money. The watcher went live the same day as alerts only (`core/ops/intraday_watch.py`, fe5d52d).

**Kind:** a confirmation round. The rule is the watcher's code as deployed, frozen before any historical run. There are 2 graded cells: long and short. A fail is reported as failed and is not re-tuned in this round. Under the grade-then-improve rule, the results doc ends with a proposed next round drawn from the diagnostics.

**Status:** signed off by the user's answers (2026-12-18, see the end: Claude's recommendation on all four). Nothing has been run on history. The only data the rule has met is one session: the 2026-12-18 replay, which the rule was not fitted to (the thresholds came from the user's addendum). Nothing here leads to an order. The live watcher keeps sending alerts while this runs.

**On record:**
- Every intraday **index** direction rule tested here has failed on costs: ORB 18, the 10:10 breakout, the trend-day filter, EMT VWAP, the with-trend level plan, ATR-30m-VWAP, and ST-RSI v2 on index options (its pass was a pricing artifact).
- In ST-RSI v2 the edge came from **day selection** (it beat a time-matched placebo) and not from **intraday timing** (it lost to a same-session random-time placebo). This funnel claims both: the pool picks the day and the stock, and the 5-minute arm and trigger pick the time. The placebos below test each claim separately.
- Stock options have never been tested here intraday. On 2026-12-18 the live chains showed bid-ask spreads of 0.5–1.5% on strikes near the money, but 11% on SUNPHARMA's 2160 call.

## Data

- **Stock bars:** 5-minute Fyers bars in the M5 store (`~/.quantos/l1_store/m5`, 534 symbols, from 2017-12 for most names). Daily bars come from the L1 store (corporate-action adjusted). Timestamps are bar starts, IST. The 15:30 and 15:35 closing-auction bars are dropped.
- **F&O membership:** for each month, the stock-futures list of that month's first F&O bhavcopy (`data_cache/nse_bhavcopy/raw`, 2019-02-11 .. 2026-11-27, as in `scripts/conditions_grid_long.py`). A stock can enter the pool only on days it is in F&O. That is the same rule the live job applies with the latest bhavcopy.
- **Survivorship:** the M5 store holds the current top-500 universe plus earlier names. F&O stocks that left the market and are missing from the M5 store cannot be tested. The data check counts them; this is stated as a limit.
- **Options:**
  - **Listed strikes, lot sizes and expiries per day:** the F&O bhavcopy of D−1.
    - The new format (from 2024-07) prints the lot size.
    - The old format does not. There the lot is the GCD of the stock's open interest and change in open interest over its near-month future and options. This was fixed 2026-12-18 before any run, and checked against known lots: SBIN 3,000 in 2019 and 1,500 in 2023, RELIANCE 500 in 2019 and 250 in 2021, L&T 375 in 2019, 575 in 2021 and 300 in 2023.
  - **Prices:** real 1-minute option bars from ICICI Breeze (`get_historical_data_v2`, read-only), the source used in ST-RSI rounds C to G, cached under `data_cache/intraday_funnel/`. Breeze serves expired contracts. Whether it covers stock options as well as index options is checked first, in the data check.
  - **Bid-ask:** no history exists for stock options. Each leg pays half a **calibrated spread** on entry and on exit. The calibration is fixed before any P&L is computed: the p75 bid-ask % by moneyness bucket from live chains of the pool stocks, sampled at 10:00, 11:30 and 13:00 IST over 5 sessions with the existing chain calls. It is stated as a limit.
- **Charges:** 2026 rates (`core/options/vrp/costs.py`): STT on the sale premium, exchange, SEBI, stamp, GST and brokerage, on every leg.
- **Window:** 2019-03-01 .. 2026-12-17. The start leaves 20 sessions of 5-minute history for the volume baseline after the first bhavcopy.

## Frozen rule (as deployed in fe5d52d)

### Pool for day D (computed on D−1's close, no look-ahead)
- **Who qualifies:** a stock in F&O on D whose daily close on day j, one of the last 3 sessions up to D−1, went through the prior 20-session high (long) or low (short), on volume of at least 1.5× its 20-session average.
- **It must still hold:** D−1's close is still beyond that level, and on the trend side of SMA50.
- **Size:** at most 15 names, the freshest breakouts first, then by volume ratio. There are no manual adds in the test.

### Context for D
- **Pivots** from D−1's high, low and close: P, R1 and S1, traditional.
- **ATR:** Wilder ATR(14) on daily bars to D−1.
- **Volume baseline:** for each 5-minute bar start, the cumulative volume at that bar's close, averaged over the 20 sessions before D. A bar start must be present in at least half of those sessions.

### Five-minute state machine on D
Only bars closing 09:30–13:30 IST are considered. VWAP is the session's cumulative (typical price × volume) ÷ volume. A short mirrors everything below.

- **Invalidated:** a close below both VWAP and P ends the stock's day.
- **Armed:** all three of these hold on the bar's close:
  - the close is above VWAP and above P;
  - cumulative volume ÷ the baseline is at least 1.3;
  - |close − VWAP| < 0.6 × ATR.

  A bar that fails them returns the stock to the pool.
- **Trigger (ST-RSI-R1-BB-v2):** on an armed bar, all four of these:
  - Supertrend(10, 3) is in its uptrend;
  - RSI(14) > 70;
  - the close is above R1;
  - the close is above the upper Bollinger band (20, 1.0).

  The indicators run on the continuous 5-minute series, as in `research/st_rsi/engine.py`.
- **Cooldown:** 6 bars after a trigger. At most 2 triggers per stock per session.

### Entry and exits (the test adds these; the live watcher only alerts)
- **Entry:** at the next 5-minute bar's open, taken as the 1-minute option bars' first minute of that bar.
- **Missing option prints** (fixed 2026-12-18, before any run). Breeze returns only the minutes that traded: a 2021 SUNPHARMA call had 118 of 375 minutes. Each leg fills at the open of its **first traded minute within the 5-minute bar** of the event. If a leg has no trade in that bar, then:
  - at entry, there is no trade, and it is counted as "no option print";
  - at exit, the leg fills at its next traded minute, and the delay is reported.
- **Exits:** the v2 exits, frozen in `docs/ST_RSI_R1_BB_V2_PREREG_2026-12-12.md`, measured on the stock's 5-minute path. They are checked in this order on each bar after entry:
  1. **Stop:** entry − 0.25 × ATR, intrabar. The exit is at the stop, or at the open if the bar opened through it.
  2. **Profit-lock trail:** once the peak move since entry reaches 0.60 × ATR, the stop rises to entry + 0.50 × the peak move, from the next bar. The stop never moves down.
  3. **Trend flip:** a close with Supertrend flipped exits at the next bar's open.
  4. **End of day:** exit at the 15:15 close. Nothing is held overnight.
- **An overlapping trigger is not taken.** A second trigger on the same stock while the first trade is still open is ignored. The cooldown already makes this rare.

### Structure (graded): the watcher's debit spread
- **Expiry:** the stock's nearest monthly expiry at least 3 calendar days after D, as listed in D−1's bhavcopy.
- **Strikes:**
  - **Long leg:** the first listed strike at or beyond the entry price: above it for a call (the long side), below it for a put (the short side).
  - **Short leg:** the farthest listed strike within 1.5 × ATR of the entry price that meets all three of these:
    - (long leg's entry price − short leg's entry price) × lot ≤ ₹5,000, at that date's lot size;
    - that debit ≤ 0.5 × the width between the strikes;
    - the debit is greater than 0.
  - Entry prices are the 1-minute opens plus or minus half the calibrated spread.
  - **If no pair fits, there is no trade.** The skip is counted and kept in the diagnostics.
- **Exit:** both legs at the 1-minute open of the exit minute, less half the calibrated spread, plus charges.
- **Units:**
  - **Graded:** net % of the ₹5,000 risk unit, that is, net rupees per trade ÷ the trade's maximum loss. This is "R" for a defined-risk spread.
  - **Also reported:** rupees per lot, and bps of the stock's notional.

## Cells and trials

- **Cells:** long (bull call spreads) and short (bear put spreads), each graded on its own.
- **Trials:** N on record is 443 (ST-RSI round G). This round adds 2 graded cells, plus 1 for the funnel's thresholds (1.3 RVOL, 0.6 ATR, the 3-session pool and the v2 trigger, set before any test). That gives **N = 446**.

## Periods

- **Discovery:** 2019-03-01 .. 2024-12-31.
- **Locked holdout:** 2025-01-01 .. 2026-12-17. It gets one run, at the same time as discovery, and its numbers are reported only after the discovery gate has been written into the results doc. No stock-level funnel result from these years has been seen. That makes it a genuine holdout, which the index rounds did not have.

## Gate (per cell; every line must hold)

| # | Test | Bar |
|---|---|---|
| R1 | Edge, discovery | PF > 1.0 and trade Sharpe > 0.5, net (`has_positive_edge`) |
| R2 | Stability | PF > 1.0 in both halves of discovery, split at the middle session |
| R3 | Cost stress | PF > 1.0 in discovery at 2× costs (charges and spread) |
| R4 | **Timing placebo** | Discovery mean net R per trade above the 95th percentile of a **same-session placebo**. For each real trade: the same stock, the same day and the same side; the entry is at a random 5-minute bar close in 09:30–13:30, not necessarily armed. Same structure, exits and costs. 200 seeds, seed 20261218. This tests the user's claim that the 5-minute timing adds value. |
| R5 | Beats NIFTY Alpha 50 | Monthly net P&L at one trade-unit (₹5,000 risk) per trigger, on a ₹2 lakh book. The monthly Sharpe exceeds Alpha 50's over the same months, **and** the return scaled to Alpha 50's volatility exceeds Alpha 50's CAGR. |
| R6 | Deflated Sharpe | > 0.95 on discovery monthly returns at N 446 |
| R7 | **Holdout** | 2025-01 .. 2026-12-17: PF > 1.0 and mean net R > 0, net |

**Reported, not graded:**
1. **Selection placebo:** a random F&O stock of the same day (not in the pool), same clock time and side, same structure. This asks whether the pool adds anything over the market's move.
2. **Ablation:** the v2 trigger on pool stocks **without** the armed filters; and the armed state alone (enter on the first armed bar, no v2 trigger).
3. **Other structures on the same signals:** a single at-the-money option, and stock futures (₹5,000 risk at the 0.25 ATR stop, fractional lots allowed in the test). This shows what the spread gives up and what it saves.
4. **A 3-session hold variant:** the spread held to D+2's 15:15 close, with a daily-close stop at the breakout level. This is the advisory's way of trading. Diagnostic only.
5. **Breakdowns:** by year, side, exit reason, entry-time bucket, pool source (breakout age 0/1/2), RVOL tercile, distance from VWAP, spread width and bid-ask bucket.
6. **Counts:** triggers, trades, skips (no structure, missing option data, missing 5-minute data), and the stocks missing from the M5 store.
7. **MFE and MAE** in R, and how much of the peak the trail kept.
8. **The 2026-12-18 live session:** the replay's triggers, priced the same way. This is a worked example and is not part of either period.

## Order of work

1. **Data check (no P&L):**
   - triggers per year and side;
   - pool sizes;
   - M5 coverage of F&O members;
   - Breeze availability for 10 sample stock-option contracts, from 2019 and 2025;
   - the number of Breeze requests and the time they take, at about 25 per minute;
   - the 5-session spread calibration.
2. **Five worked days per side:** the pool, the 5-minute path, the arm, the trigger, the strikes, the premiums, the exits and the R. Each is checked by hand against the chart before the full run.
3. **The full run:** both cells, the gate, the placebos and the diagnostics.
   - Results go to `docs/INTRADAY_FUNNEL_RESULTS_<date>.md` and are committed before they are reported.
   - A Lab entry goes in `research/lab/strategies.json`.

## What a pass or a fail means

- **Pass (R1–R7 on a cell):** that cell's alerts become a **forward paper book** priced on live quotes: buy at the ask, sell at the bid, on the watcher's own chain snapshot. Each trade goes in the ledger (who=system, paper). The book is reviewed at 40 closed trades. Real money needs that review **and** the user's go-ahead, under the advisory terms (₹5,000 a trade, ₹20,000 a month).
- **Fail:** reported as failed, with the failing lines. The watcher stays on as alerts for discretionary use. The results doc ends with the next round, drawn from the diagnostics (for example the hold variant, or a selection-only rule if R4 fails but the selection placebo passes).

## Answers (user, 2026-12-18, before any run: "go with your recommendations on all four")

The questions as asked, each answered with Claude's recommendation:

1. **Exits.** The watcher alerts but has no exit. The test uses v2's intraday exits: a 0.25 ATR stop, the profit-lock trail, the Supertrend flip and 15:15. The other choice is to grade the 3-session hold (item 4) instead. Claude recommends intraday, since that is the watcher's purpose; the hold is reported either way.
2. **Shorts.** Should the short side (bear put spreads) be graded as a cell, or only reported? Claude recommends grading it: the live watcher alerts on shorts too.
3. **Spread calibration.** The plan is 5 live sessions of pool-stock chains, so step 3 cannot start before about 2026-12-25. The faster choice is a fixed 1.5% of premium per side, with 3% as the stress test. Claude recommends the calibration, because cost is what killed every intraday rule before.
4. **Gate R4** (timing placebo) is graded; the selection placebo is not. Is that the right way round? The user's point on 2026-12-18 was that the timing is what was missing.

**Data check, item 1 done 2026-12-18:** Breeze returned 1-minute stock-option bars for 4 of 5 probes: SUNPHARMA 2019, 2021 and 2025 (calls and puts), and L&T 2023. A BIOCON 2026-11 probe returned nothing, either from the code or from the strike; it is checked in step 1.

**Settled:**
1. **Exits:** v2's intraday exits are graded; the 3-session hold is reported only.
2. **Shorts:** graded as their own cell.
3. **Spread:** calibrated from 5 live sessions of pool-stock chains, sampled by the watcher at 10:00, 11:30 and 13:00 IST. The full run (step 3) waits for it.
4. **Gate:** the timing placebo (R4) is graded; the selection placebo is reported.

## Amendments (before any P&L)

- **2026-12-20, spread calibration sample (user: "use the 18th's partial session too if it helps").** The 5 sessions are the 4 full sessions 2026-12-21..24 (all three slots) plus 2026-12-18, which was sampled at 13:00 only because the sampler went live that afternoon. All rows are pooled into the p75 by moneyness bucket. The 18th adds about 750 of about 12,000 rows, so its 13:00-only timing moves the calibration little. This changes when step 3 can start (2026-12-24 after 13:00 IST instead of 2026-12-28), not the rule, the gate or any cost already fixed. No P&L has been computed.
- **2026-12-21, step-3 implementation details (before the calibration was run and before any P&L).** The prereg left these open. They are fixed in `research/intraday_funnel/calibrate.py` and `run.py`, with synthetic tests only:
  - **Spread %:** (ask − bid) ÷ mid. Rows with a zero bid or ask, or with the ask below the bid, are not quotes. They are counted and not used.
  - **Moneyness buckets:** out-of-the-money distance in ATRs for the option's own right. The buckets are ITM, 0–0.25, 0.25–0.5, 0.5–1.0, 1.0–1.5 and above 1.5 ATR. Each takes its p75. A bucket with fewer than 30 quotes takes the p75 of all quotes.
  - **Which bucket a fill pays:** half the p75 of the leg's moneyness at that moment. Entry fills use the entry price; exit fills use the stock's exit price.
  - **Order, enforced in code:**
    - `run.py` refuses to price anything until `spread_calibration.json` is committed.
    - `discovery` prices only 2019-03..2024-12.
    - `holdout` runs once, only after the discovery doc is committed, and refuses if the calibration changed.
  - **Long leg with no print** in the entry bar: no trade, counted as "no option print". It is never moved to the next strike.
  - **Timing placebo seeds:** 20261218 + s, s = 0..199. Each seed's mean is taken over the placebo trades that priced. The p95 is the 190th of the 200 sorted means.
  - **Reported structures:**
    - **Single option:** the listed strike nearest the entry.
    - **Futures:** sized to ₹5,000 at the 0.25 ATR stop, net of 2026 charges with no slippage.
  - **Not computed in step 3:** the selection placebo, the two ablations, the 3-session hold on the spread and the 2026-12-18 session. They need option bars outside the fetch and are listed as pending in the results doc. None of them is graded.
