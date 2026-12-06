# ATR-30m-VWAP-v2, NIFTY and BANKNIFTY futures: pre-registration (SIGNED OFF 2026-12-06, revision 3)

**Asked by the user 2026-12-06:** test the ATR-30m-VWAP-v2 intraday breakout on NIFTY and BANKNIFTY front-month futures under the repo's rules, "not to fail but to find ways to improve". TradingView exports for both indices were attached.

**Revision 2 (user, 2026-12-06):** "I didn't really say just tune: apply our regular criteria (PF, beating Alpha 50 etc.), but if it fails don't just stop with the message saying failed; actively look at ways to improve."

The test therefore has two stages:
- **Stage A** grades the rule as written against the regular bar.
- **Stage B** looks for improvements. It runs whatever Stage A's verdict, and it does not end at the first failed grid.

**Revision 3 (user answers, 2026-12-06):** (1) the same strategy was tried in TradingView on 5, 15 and 30-minute bars, and 30 was the most profitable: 3 trials, and the 30-minute choice is itself a selection; (2) test on 30-minute bars, and other bar sizes may be tried in the improvement rounds.

**Status:** signed off by the user's answers. Nothing has been run on our data. Trading stays paused (momentum v1 is the only exception); nothing here leads to orders.

**On record:** intraday direction rules have all failed here: ORB 18 (calibrated decay convention), the 10:10 breakout (15), the trend-day filter (21), EMT VWAP (PF 0.77), and the with-trend level plan (−0.179 R, 2026-12-01). 18b is still accruing on paper.

## What the TradingView exports already show

Read on 2026-12-06, before this document (`research/atr_vwap/tv_export_check_2026-12-06.txt`, script `tv_export_check.py`):

1. **Gross edge, in bps of the index per trade:**
   - NIFTY: +4.4 bps over 732 trades (2021-07 .. 2026-12).
   - BANKNIFTY: +5.1 bps over 956 trades (2020-01 .. 2026-12).
2. **2026 costs are larger than the edge.** Futures charges at 2026 rates are about **5.9 bps** a round trip (`core/pairs/costs.py`: STT 0.05% on the sell side, plus exchange, SEBI, stamp, GST and brokerage), with slippage on top. Before October 2024 they were about 2.2 bps.
3. **The BANKNIFTY run is sized at 75 lots** (2,250 units a trade), so its "+8,399%" is a sizing artifact. The commission is a flat Rs 80 per trade.
4. **NIFTY held 31 trades overnight** (Aug–Nov 2026), so the 15:15 exit failed there. Those 31 trades are 22% of all NIFTY points. BANKNIFTY held one overnight (Muhurat, 2025-10-21 to 10-23).
5. **The run was on 30-minute bars, not 5-minute bars,** with each entry filled at the signal bar's close and no slippage.
6. **The 84% win rate on EOD-flat exits is a selection effect.** A trade reaches 15:15 only if it never closed back across VWAP and never hit its stop, so the profit sits in that bucket by construction.

**Consequence:** every year 2020–2026 has been read, at least in aggregate, so there is **no clean historical holdout**. Under CLAUDE.md, the holdout for anything tuned is **forward paper from the day the configuration is frozen**.

## Data

- **Price:** 5-minute NIFTY 50 and NIFTY BANK **index** bars from Fyers, `data_cache/index_5m/`, to 2026-11-30. Daily bars are aggregated from them. Sessions with fewer than 60 bars (Muhurat, half days) are dropped, so nothing is held overnight.
- **Volume for VWAP:** the index has none. VWAP is weighted by the **continuous front-month future's 5-minute volume** (Fyers `cont_flag=1`), matched on timestamp, as in EMT (`docs/EMT_VWAP_METHODOLOGY.md`).
  - How far back Fyers serves it is **unknown**, and the data check measures it first.
  - If coverage starts after 2021, the window shrinks to the covered sessions, stated before any P&L.
  - A volume-free proxy (TWAP) is not substituted without the user's OK.
- **P&L** is scored on the index as the futures proxy, ignoring intraday basis drift (stated in the results).
- **Benchmark:** NIFTY Alpha 50 daily closes, `data_cache/indices/NIFTYALPHA50.csv` (2018-03 ..). It is a price index without dividends, which slightly flatters the strategy.

## Base rule B0 (the user's rules, as written)

- **ATR:** Wilder ATR(14) of the daily bars to D−1 (TradingView's `ta.atr`).
- **Bands:** Open = the 09:15 open; Upper = Open + 0.4 × ATR; Lower = Open − 0.4 × ATR.
- **Gap filter:** skip D if |Open − previous close| > 0.6 × ATR.
- **Bars:** 30-minute bars (09:15–09:45, 09:45–10:15 …), aggregated from the 5-minute bars.
- **VWAP:** session VWAP from 09:15 on the 30-minute bars (as TradingView computes it), typical price (H+L+C)/3, futures volume.
- **Checkpoints:** the closes of the 30-minute bars ending at 09:45, 10:15 … 14:45.
- **Signal:** long if close > Upper and close > VWAP; short if close < Lower and close < VWAP; one entry per session.
- **Entry:** the open of the next bar (the price just after the signal close; TradingView filled at the close itself).
- **Hard stop:** entry ∓ 0.25 × ATR, filled at the stop price, or at the open of a bar that opens through it. The stop is checked before the VWAP rule.
- **VWAP exit:** a 30-minute close back across VWAP exits at the next bar's open.
- **Stop path:** the stop is the only intrabar exit, so it is checked on each bar's high or low; a touch fills at the stop (or at the open if the bar opened through it). The 30-minute bars are not walked through their 5-minute bars, to match TradingView.
- **EOD:** exit at 15:15 (the close of the 14:45–15:15 bar).

## Costs (all verdicts)

**2026 rates on every trade:** charges from `core/pairs/costs.py` at 2026-04-01, one lot at the lot size of the day.

Slippage per trade:
- 1 bp at entry;
- 1 bp on VWAP or EOD exits;
- 2 bps on stop exits.

That is about 8 bps a round trip in total. Each trade is also reported at its own historical rates, but those are not graded.

## The regular bar

A rule passes only if every line holds. Both indices are pooled, at one lot each.

| # | Test | Bar |
|---|---|---|
| R1 | Edge (`core/backtest/parser.py` `has_positive_edge`) | Profit factor > 1.0 **and** Sharpe > 0.5, net. Sharpe is annualised by the trade set's own frequency. |
| R2 | Each index | PF > 1.0 on NIFTY and on BANKNIFTY separately |
| R3 | Stability | PF > 1.0 in both halves of the window, split at the middle session |
| R4 | Cost stress | PF > 1.0 at 2× costs |
| R5 | **Beats NIFTY Alpha 50** | Risk-adjusted, on the same months. The strategy's monthly Sharpe must exceed Alpha 50's, **and** its return scaled to Alpha 50's volatility must exceed Alpha 50's CAGR. |
| R6 | Placebo | Mean net per trade above the 95th percentile of a **time-matched placebo**: random direction at each real entry timestamp, with the same stop, VWAP rule and 15:15 exit; 200 seeds, seed 20261206. |
| R7 | Selection | Deflated Sharpe > 0.95 at N = trials on record (see Stage B) |

**R5 in money terms:** one lot of each index on a Rs 10 lakh account, about 3.5× notional. Futures margin for both lots is about Rs 4–5 lakh. Net CAGR on the Rs 10 lakh and maximum drawdown are reported next to Alpha 50's over the same dates. They are not graded, because leverage choice would make them say anything.

## Stage A: the rule as written

- **Rule:** B0 only, one run.
- **Window:** the full covered window to 2026-11-30.
- **Bar:** R1–R7. R7 uses N = 109 on record + 3 TradingView runs (5, 15, 30-minute) = 112; Stage A is the 30-minute TradingView run, not a new trial.
- **Why this counts as a confirmation run:** it is the user's own rule. The 30-minute bar size was picked from three in TradingView; R7 charges for that. Our engine is independent of TradingView's, but the period has been seen in aggregate.
- **Outcomes:**
  - A PASS goes to **forward paper**, not to money. It also goes on to Stage B.
  - A FAIL is reported as failed, together with the diagnosis below, and goes on to Stage B.

**Diagnosis, always reported with Stage A (no verdict attached):**
- **Where the profit is:** gross vs net per trade; costs as a share of gross.
- **Breakdowns:** by exit reason, entry checkpoint, side, index, year, weekday, expiry day vs other days, gap size, and ATR as a % of price (terciles).
- **Excursions:** MFE and MAE per trade in ATR units.
  - How often a stopped trade later moved +1 ATR its way, which tests whether the stop is too tight.
  - How much of the MFE the exit gave back, which tests whether the VWAP exit is too quick.
- **Replication check:** B0 with fills at the signal close, compared with the TradingView trade lists (share of matching entry days and directions). This tests our engine, not the rule.

## Stage B: improvement rounds (tuning rounds under CLAUDE.md)

Every round:
- commits its grid before any number of that round is seen;
- counts every configuration as a trial;
- picks on **in-sample (before 2024-01-01) only**, by the highest in-sample R1 Sharpe among configurations with at least 150 in-sample trades that also pass R1–R4 in-sample;
- grades the pick on R1–R7 in-sample;
- then computes the pick (and only the pick) on 2024-01-01 .. 2026-11-30, the "seen period", where it must have PF > 1.0 and Sharpe > 0.5;
- labels the result "tuned". Its holdout is forward paper.

### Round B1 (committed now): 144 configurations

| Dimension | Values | Why |
|---|---|---|
| Band k | 0.4, 0.6, 0.8 | a wider breakout takes fewer, stronger days and pays the cost less often |
| Exits | (a) 0.25 ATR stop + VWAP exit; (b) 0.5 ATR stop + VWAP exit; (c) 0.25 ATR stop, no VWAP exit; (d) 0.5 ATR stop, no VWAP exit | the VWAP exit cuts trades early; a wider stop or no VWAP exit lets trend days pay for more |
| Last checkpoint | 14:45, 12:45 | late entries have little day left to earn more than the cost |
| Trend filter | none; with the daily trend only (long if D−1 close > 20-day SMA, short if below) | breakouts against the higher timeframe fail more often (the level-plan and map lessons) |
| Bar size | 5, 15, 30 minutes | the user asked for it; signals, VWAP and exits all on that bar size (checkpoints: every bar close from 09:45 to the last checkpoint) |

Fixed: the gap filter at 0.6 ATR, ATR(14), the 15:15 exit, one entry per session. B0 is (0.4, a, 14:45, none, 30 min). On 5 and 15-minute bars the 0.25 ATR stop is hit more by noise; that is what the grid measures.

Trials: 109 + 3 (TradingView) + 144 = **256** (conservative: the TradingView runs overlap three grid cells, counted twice).

### After B1: the next round is written, not a stop

If B1's pick fails, the results doc ends with a **proposed round B2**:
- drawn from Stage A's diagnosis and B1's full grid table;
- with every idea and its reason;
- committed before it is run, with trials carried forward.

Candidate directions already in view (none of them is committed yet):
- **Fewer, better days:** an opening-range or first-hour volatility filter; skipping expiry days; requiring the move to hold for two checkpoints.
- **Exits:** an ATR trail instead of VWAP; partial exit at 1 ATR; a time stop.
- **Instrument:** the ITM option or a debit spread. Option STT is charged on premium, so per trade the cost in index bps can be lower for a defined-risk spread. This needs the option-chain history (from 2026-09 only) or a modelled premium, and that limit is stated.
- **Sides and indices:** one side only, or one index only, if the diagnosis shows the edge lives there. Each is a trial.

The rounds stop when the user stops them or when the diagnosis gives no new reason to try. That is reported as "no improvement found, here is what was tried", not as a bare FAIL.

## Before the run

1. **Data check:** futures-volume coverage by year, sessions kept and dropped, signal counts per checkpoint. No P&L.
2. **Five worked days per index:** bands, VWAP, the trigger bar, entry, stop and exit.
3. **Then Stage A and round B1 in one run.** Results go to `docs/ATR_30M_VWAP_RESULTS_<date>.md`, committed before they are reported, with entries in `research/lab/strategies.json` (B0, and the B1 pick).

## What a pass means

- **Pass (Stage A or a Stage B pick):** forward paper, 1 lot per index, in the ledger (who=system, paper), with a 15:15 hard flat.
  - Reviewed after 60 closed trades, about 3–4 months, against the same bar R1–R5.
  - Real money needs that review and the user's go-ahead.
- **Instrument:** futures stay primary unless a B round shows a cheaper structure.

## Open questions

None. Answered 2026-12-06 (revision 3).

## Correction (2026-12-06, after the run)

The "Instrument" line under *What a pass means* said the ITM option variant was deferred because 2026 option STT makes it "no cheaper per unit of delta". That is wrong. Option STT (0.15%) is charged on the premium, not on the notional: for a 1-strike-ITM monthly option it is under 1 bp of the index per unit of delta, against 5 bps for futures. The option variant is proposed as round B2 part 2 in `docs/ATR_30M_VWAP_RESULTS_2026-12-06.md`.

## Revision 4: round B2, lean (user, 2026-12-06, before any B2 run)

The 48-configuration B2 proposed in the results doc is **replaced** by the user's lean design: 4 signal configurations plus 2 option mappings, **6 trials, N = 256 + 6 = 262**.

The frozen filters below were chosen after reading B0/B1 diagnostics, which covered 2024–26. That selection is not fully counted in N, so the DSR is somewhat optimistic. Forward paper remains the real holdout.

### Frozen (not searched)
- **Bars:** 15 minutes, aligned at 09:15.
- **Last entry checkpoint:** the bar close at 12:45 IST.
- **Gap filter:** skip D if |Open − previous close| > **0.35** × ATR(14).
- **Expiry skip:** skip D if it is an expiry date of **any** option series on that index, weekly or monthly. The dates are taken as printed in that day's NSE F&O bhavcopy, so holiday shifts and NIFTY/BANKNIFTY schedule changes are handled.
- **Unchanged from B0:** ATR(14) Wilder to D−1, the VWAP on futures volume, one entry per session, entry at the next bar's open, the stop checked first, and the 15:15 exit.

### Part 1: signal grid (4 configurations)
- **Band k:** 0.70, 0.85.
- **Exits:**
  - (a) 0.25 ATR stop + VWAP exit.
  - (e) (a) plus a **profit-lock trail**. Once the trade's best move (bar high or low) reaches +0.60 ATR, from the next bar the stop becomes entry + side × (best − 0.30 ATR), ratcheting only toward profit. The trail distance (0.30 ATR) is Claude's fill-in, since the user gave only the 0.60 ATR trigger.
- **Cost:** a flat **3.5 bps** a round trip (the option-equivalent estimate) on every trade, instead of the futures 8.39. The 2× check is at 7 bps.
- **Pick:** the highest in-sample (to 2023-12-31) trade Sharpe.

### Part 2: option mapping on the Part 1 winner (2 trials)
- **Instrument:** a 1-strike-ITM or an ATM **monthly** option of that index; a call for longs, a put for shorts.
- **Contract:** the nearest monthly expiry at least 3 calendar days after D. Monthly is the last expiry of its calendar month, as printed in the bhavcopy.
- **Strikes:**
  - ATM is the listed strike nearest the forward.
  - 1-strike-ITM is the next listed strike into the money: below ATM for calls, above ATM for puts.
- **Forward:** F = index × (the D−1 settlement of that expiry's future ÷ the D−1 index close).
- **IV:** Black-76 implied volatility from the strike's **D−1 NSE settlement price**, with D−1's forward and time to expiry. If none can be implied (settlement at or below intrinsic), the D−1 ATM IV is used and counted.
- **Prices:** Black-76, r = 0, along the 5-minute index path, with time to expiry measured to 15:30 on expiry day.
  - Entry is priced at IV.
  - **Exit is priced at IV − 1.5 vol points** (the user's intraday IV-crush penalty).
- **Exit timing:** the same as Part 1, driven by the index.
- **Costs:**
  - Charges from `core/options/vrp/costs.py` at 2026 rates: buy leg plus sell leg, with STT 0.15% on the sale premium.
  - Plus half the quoted spread on each side: p75 of the recorded monthly spreads (2026-07 onwards), 0.30% of mid for NIFTY and 0.32% for BANKNIFTY, with a floor of 0.05 points.
- **P&L unit:** bps of delta-adjusted notional, net per share ÷ (|entry delta| × index at entry) × 10⁴.
- **Pick:** ITM or ATM, whichever has the higher in-sample trade Sharpe.

### Gate to 1-lot forward paper on live option quotes (user, replaces R1–R7 for this round)
For the **Part 2 pick** (Part 1 is graded the same way and reported):
1. In-sample (2019 to 2023-12-31): PF > **1.15**.
2. In-sample: trade Sharpe > **0.60** (the parser convention).
3. In-sample: deflated Sharpe > **0.50** on monthly returns, at N = 262.
4. Seen period 2024-01-01 .. 2026-11-30: net expectancy per trade > 0.
5. Calendar 2025: net expectancy per trade > 0.

R1–R7 (including Alpha 50 and the placebo) are still computed and reported, but they do not gate this round. The user's reason: Alpha 50 was designed for unlevered swing/portfolio strategies, and 2024–26 has already been seen.
