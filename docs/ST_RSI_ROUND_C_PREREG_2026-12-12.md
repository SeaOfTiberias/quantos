# ST-RSI round C: the Quantman rule on real weekly option prices, plus a trend-day tuning grid (pre-registration, 2026-12-12)

**Asked by the user 2026-12-12**, after the v2 results (`docs/ST_RSI_R1_BB_V2_RESULTS_2026-12-12.md`): "lets look at ways to improve this – this is one strategy for which I have seen verified P&Ls… you have to replicate it in a way that it works – what might possibly be true is we might need to deploy it on trending days." The user answered yes to three questions: send the Quantman rules, use ICICI Breeze history, and go ahead with round C.

**Kind:**
- **Stage Q0** replicates the user's Quantman rule as written. It is a confirmation run, one trial per index.
- **Stage C** is a **tuning round** under CLAUDE.md. Its grid is committed here, the pick is made on 2019–2023 only, and results are labelled "tuned".
- 2024–26 has been seen (by the audit, v2 and the user's P&L), so **the holdout is forward paper** from the freeze.

Trading stays paused (momentum v1 is the only exception). Nothing here leads to an order.

## Why this round is different from v2

1. **It uses the real rule.** The Quantman setup ("ST copy-3", screenshots 2026-12-12) is simpler than the rule we tested in v2, and on a different bar size:
   - **3-minute candles.**
   - **Entry:** current close is above Supertrend(10, **2**) **and** RSI(14) > 70.
   - **Exit:** current close is below Supertrend.
   - Pivot points and BB(20, 2) are defined in the setup but appear in **no** condition.
   - **Leg:** buy 1 lot, **current-week** expiry, spot-based **ATM CE**, no stop loss, no take profit.
   - Trailing stop, re-entry and re-execute are all **off**.
2. **The verified P&L lives on expiry days.** All five top contracts in the user's 2024-25 P&L were bought on their own expiry day. Three of them match our signal on strong up-days (+75 to +112 bps of index to 15:15). v2 excluded expiry days by design.
3. **It uses real option prices, not a model.** ICICI Breeze serves 1-minute bars for expired weekly options back to 2019. This was checked on 2026-12-12: NIFTY 2019-05-09 CE 11300, NIFTY 2024-09-12 CE 24850 (161.75 → 538.70) and BANKNIFTY 2024-06-19 CE 51100 all came back with 375 rows. This removes the IV assumption that decided v2.

## Data

- **Index:** 3-minute NIFTY 50 and NIFTY BANK bars from Fyers (`data_cache/index_3m/`, 2019-01-01 .. 2026-12-11). Daily bars are aggregated from them. Sessions with fewer than 100 bars are dropped.
- **Expiries:** every option expiry listed in the NSE F&O bhavcopy of D−1 (`research/atr_vwap/index_options.py` cache, to 2026-11-27). The **current week** is the nearest listed expiry on or after D, so an expiry day trades its own 0-DTE contract.
  - BANKNIFTY weeklies end in Nov 2024. After that, BANKNIFTY's "current week" is its monthly.
- **Options:** 1-minute bars of the traded strike from ICICI Breeze (`get_historical_data_v2`, NFO options, read-only), one call per (index, day, expiry, strike). They are fetched after market hours or at weekends, throttled, and cached. A strike with no data is retried one step away; those cases are counted.
- **Window:** 2019-04-01 (Quantman's start) .. 2026-11-27 (the last bhavcopy). **Discovery** runs to 2023-12-31; the **seen period** is 2024-01-01 .. 2026-11-27.

## Stage Q0: the Quantman rule as written (one trial per index)

- **Indicators:** on the continuous 3-minute series, as TradingView computes them:
  - Supertrend(10, 2), with an RMA ATR;
  - RSI(14), Wilder.
  - "Close above Supertrend" means the close is above the Supertrend line.
- **Entry:**
  - The **first** 3-minute close in the session with close > Supertrend and RSI > 70.
  - Bar closes from 09:18 to 15:00 IST are eligible.
  - At most one trade per session (re-entry is off).
- **Exit:** the first later 3-minute close with close < Supertrend, or 15:15 at the latest.
- **Contract:** the current-week CE at the listed strike nearest the index at the signal close (NIFTY steps of 50, BANKNIFTY steps of 100).
- **Fills:** at the **open of the 1-minute option bar starting at the signal close** (for a 3-minute bar 09:18–09:21, the 09:21 minute). The same rule applies at exit; at 15:15 it is the 15:15 minute's open.
- **Costs:**
  - 2026 option charges (`core/options/vrp/costs.py`, STT 0.15% on the sale premium).
  - **Plus half the spread on each side**, at the p75 of the recorded ATM current-expiry spreads (VM chains, Oct–Dec 2026), with a floor of 0.05 points:

| | 0 DTE | 1+ DTE |
|---|---|---|
| NIFTY | 0.33% of mid | 0.25% |
| BANKNIFTY | 0.47% | 0.33% |

- **P&L units:**
  - Graded: net option points per unit ÷ index at entry × 10⁴, called **bps of index per option**. It is not delta-adjusted, so a 0-DTE ATM call and a 7-DTE call are compared on the same rupee-per-unit basis.
  - Also reported: rupees per lot at 2026 lot sizes (NIFTY 65, BANKNIFTY 30), and % of premium.

**Claude's fill-ins** (the screenshots do not show them; the user can correct them before the run): the entry window 09:18–15:00, the square-off at 15:15, the one-minute-bar fill convention, and the spread model.

## Stage C: tuning grid (committed now)

The grid has 24 configurations **per index**, 48 in all.

| Dimension | Values | Why |
|---|---|---|
| Expiry days | all days (Q0); **expiry day only**; skip expiry days | the verified P&L sits on 0-DTE expiry days; v2 skipped them |
| Trend-day filter (known at the signal bar) | none; **narrow CPR**: D−1 CPR width (\|TC − BC\| / pivot) below the 30th percentile of the previous 60 sessions; **with the daily trend**: D−1 close > daily SMA(20); **beyond range**: the signal close > D−1 high | the user's hypothesis that it works on trending days; narrow CPR is the Pivot Boss trend-day read |
| Exit | Q0 (Supertrend close or 15:15); Q0 + an index stop at entry − 0.25 × D−1 ATR(14) (intrabar on the 3-minute low, exiting at the next 1-minute option open) | caps the losing days the P&L statement shows (82 loss days against 63 profit days) |

- **Filters and entries:** a filter applies to each candidate bar, so the first bar that passes all conditions is the entry. This can be later than Q0's entry.
- **Fixed:** everything else in Q0.
- **Pick, per index:** the highest discovery trade Sharpe among configurations with at least 60 discovery trades that pass G1 and G2 in discovery.
- **Trials:** N on record is 269. Adding 2 (Q0) and 48 (the grid) gives **N = 319**.

## Gate (Q0 graded as a replication; the Stage C pick graded as "tuned")

| # | Test | Bar |
|---|---|---|
| G1 | Discovery PF, net | > 1.15 |
| G2 | Discovery trade Sharpe, net (parser convention) | > 0.60 |
| G3 | Discovery placebo: the mean index move of the trades (signal-close fill to exit, same exits) above the 95th percentile of a time-matched placebo | random session of the same index and year, entry at the same clock time, same exit rule; 200 seeds, seed 20261213 |
| G4 | 2024-01-01 .. 2026-11-27 net per trade | > 0 |
| G5 | Discovery deflated Sharpe on monthly returns, N 319 | > 0.50 |

**G3 is graded on the index path, not on the options.** A placebo needs option prices for random days and times, which would cost tens of thousands of Breeze calls. The index placebo still tests the question that matters: whether the signal picks better moves than chance.

## Reported, not graded
- By year, by exit reason, by DTE (0 / 1–2 / 3+), by entry time, and by trend filter.
- The concentration of the profit: the top 5 and top 10 trades' share of net profit, with and without them.
- The user's five P&L contracts, shown where the rule trades them.
- The rupee equity curve at 1 lot, next to Quantman's ₹3.15 lakh (2019-04 .. 2026-06, sizing unknown).
- Data gaps: strikes retried, days with no option data.

## Order of work
1. **This document, committed before any P&L.**
2. **The data check:**
   - signals per index and year for every configuration (index data only, no P&L);
   - the Breeze request list;
   - the fetch (about 3–4 thousand calls), with counts of missing data.
3. **Five worked trades per index,** including the user's 2024-09-12 NIFTY trade.
4. **The full run.** Results go to `docs/ST_RSI_ROUND_C_RESULTS_<date>.md`, committed before they are reported, with Lab entries.

## What a pass or a fail means
- **A pass** (Q0, or the Stage C pick per index): 1-lot forward paper on live option quotes, in the ledger (who=system, paper), with a 15:15 hard flat. Review at 40 closed trades. Real money needs that review and the user's go-ahead.
- **A fail:** reported with the diagnosis. The results doc ends with a proposed next round, not a bare FAIL.
