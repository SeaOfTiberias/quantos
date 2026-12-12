# ST-RSI-R1-BB-v2, NIFTY and BANKNIFTY monthly calls: pre-registration (SIGNED OFF 2026-12-12)

**Asked by the user 2026-12-12:** pre-register a long-only intraday momentum candidate on NIFTY and BANKNIFTY, traded through monthly call options. All rules are frozen before the run, and there is no futures grid search.

**Kind:** a confirmation round with 2 strike trials per index (4 cells). A fail is reported as failed and is not re-tuned in this round. Under the grade-then-improve rule, the results doc ends with a proposed next round.

**Status:** signed off by the user's answers (2026-12-12, see the end). Nothing has been run on our data. Trading stays paused (momentum v1 is the only exception). Nothing here leads to an order.

**On record:**
- Every intraday index direction rule tested here has failed: ORB 18, the 10:10 breakout, the trend-day filter, EMT VWAP, the with-trend level plan, and ATR-30m-VWAP B0/B1/B2.
- ATR-30m-VWAP B2 used the same option machinery as this test (`docs/ATR_30M_VWAP_RESULTS_2026-12-06.md`). Its post-2023 gross edge was about zero.

## Where the idea comes from (the user's 18-year spot audit)

The audit was run outside this repo. Its numbers are the user's and have not been reproduced here. The replication diagnostic below checks them.

- **Signal on 5-minute spot, 2009–2026:** Supertrend(10,3) rising, RSI(14) > 70, close > daily pivot R1 and close > BB(20, 1 SD).
  - NIFTY: n 1,703, +7.94 bps gross, PF 1.55.
  - BANKNIFTY: n 1,705, +13.35 bps gross, PF 1.66.
  - 86–90% of the winners came from holds to the 15:15 exit (+52 to +67 bps mean). As in the ATR-VWAP export check, this is partly a selection effect: a trade reaches 15:15 only if nothing closed it earlier.
- **Dropping the 09:15 bar (a 09:30–13:30 window), 2019–2026 gross:**
  - NIFTY: +4.93 → +7.10 bps.
  - BANKNIFTY: +9.03 → +10.32 bps.
- **2024–2026 gross was +3.6 to +4.0 bps,** below the 8.39 bps futures cost. That is the reason for routing the trade through options.

**Consequence: no clean historical holdout.** The window and the motivation were chosen after reading 2019–2026, including 2024–2026. Under CLAUDE.md, 2024–2026 is therefore the *seen period*, not a holdout. The holdout is **forward paper from the day this document is frozen**. The gate below only decides whether a cell goes to forward paper. It does not decide whether anything goes to money.

## What B2 already tells us about the option leg (read before signing)

B2 priced the same way: a 1-strike-ITM monthly option, Black-76 from D−1 settlement IV, exit at IV − 1.5 vol points, 2026 charges and p75 spreads.

- **Its ITM option had a mean delta of 0.54, not 0.65–0.70,** at a mean of 16 DTE. NIFTY strikes are 50 apart and BANKNIFTY strikes are 100 apart, so one strike ITM is only just ITM.
- **Spot gross +25.9 bps became option gross +9.6 bps** in delta-adjusted bps, in-sample. Charges and spread were only 2.0 bps. Most of the drop was the −1.5 vol-point exit penalty: at 15 DTE, one vol point of monthly vega is about 8 bps of the index, or about 15 bps per unit of delta.
- **With no IV penalty, 2024–26 was +1.1 bps and 2025 was −2.2 bps** (sensitivity, not graded).

**What follows for this test.** The audit's 2024–26 spot gross is +3.6 to +4.0 bps. With an exit-side −1.5 vol-point penalty, the option leg would cost about 15–25 bps per delta unit and G4 would be expected to fail.

The user chose the opposite side (answer 1): the **entry** is priced 1.5 vol points below the D−1 settlement IV and the exit at that IV. Within each trade this models IV **rising** 1.5 points, a gain of roughly 15–25 bps per delta unit on every trade. **The graded numbers are therefore optimistic, and G1, G2 and G4 are expected to look better than the option leg really is.**
- G3 stays fair: the placebo trades get the same pricing, so the gift cancels in that comparison.
- The exit-side −1.5 and the flat-IV versions are reported next to every graded number.
- Forward paper on live option quotes removes the assumption entirely, and it is the holdout.

## Data

- **Price:** 5-minute NIFTY 50 and NIFTY BANK index bars, `data_cache/index_5m/` (Fyers; timestamps are bar starts, IST). Daily bars are aggregated from them. Sessions with fewer than 60 bars (Muhurat, half days) are dropped.
- **Window:** 2019-02-12 .. 2026-11-30, from the first session with a prior-day F&O bhavcopy, as in B2. Indicators warm up on bars from 2019-01-01.
- **Options:** NSE F&O bhavcopy settlements, through the B2 cache (`research/atr_vwap/index_options.py`). The expiry dates are taken as printed in the bhavcopy, so holiday shifts and the NIFTY and BANKNIFTY weekly schedule changes are handled. BANKNIFTY weeklies end in Nov 2024.
- **Spreads:** recorded option-chain spreads exist only from 2026-07. Every year therefore uses the p75 of the recorded monthly spreads, the same as B2: **0.30% of mid for NIFTY and 0.32% for BANKNIFTY**, with a floor of 0.05 points. This is stated as a limit.

## Frozen rule

### Indicators (causal, on the continuous 5-minute series, across session boundaries, as TradingView computes them)
- **Supertrend(10, 3):** TradingView `ta.supertrend(3, 10)`, with ATR(10) as an RMA and bands at hl2 ± 3 × ATR that ratchet as usual. "Rising" means the uptrend state. A "flip to falling" is a bar close on which the state turns to downtrend.
- **RSI(14):** Wilder.
- **Bollinger upper band:** SMA(20) + 1.0 × population SD(20) of the closes.
- **Pivot R1 for day D:** P = (H + L + C) / 3 of D−1's daily bar, and R1 = 2P − L.
- **Daily ATR(14):** Wilder, on the daily bars to D−1.

### Sessions skipped
- Any day that is an expiry date of **any** option series on that index, weekly or monthly, as printed in the bhavcopy (the same rule as B2).
- Days without a D−1 daily bar, a D−1 ATR or a D−1 bhavcopy.

### Entry (long only, at most 1 trade per session per index)
- **Signal bars:** the 5-minute bars whose **close** falls in 09:30–13:30 IST inclusive, that is, bars starting 09:25 .. 13:25. The 09:15 and 09:20 bars never signal.
- **Signal:** on that close, Supertrend is rising, RSI(14) > 70, close > R1 and close > BB upper(20, 1.0).
- **Entry:** at the open of the next bar, the repo convention, with the spot entry at that open. The first qualifying bar of the session is the only entry.

### Exits (all intraday, nothing held overnight). Checked in this order on each bar after entry
1. **Stop (intrabar):** if the bar's low is at or below the stop, exit at the stop, or at the bar's open if it opened through the stop.
   - The initial stop is entry − 0.25 × ATR.
2. **Profit-lock trail:** Peak MFE is the highest high since entry minus entry, counting the entry bar.
   - Once Peak MFE ≥ 0.60 × ATR, the stop becomes max(stop, entry + 0.50 × Peak MFE) **from the next bar**.
   - The stop only ever moves up.
3. **Trend flip:** a bar close with Supertrend flipped to falling exits at the next bar's open.
4. **EOD:** exit at the 15:15 close (the bar starting 15:10).

## Option mapping: 2 trials per index

- **Contract:** a call on the nearest **monthly** expiry at least 3 calendar days after D, where "monthly" is the last expiry of its calendar month as printed in the bhavcopy (as in B2). The strike is fixed at entry.
- **Forward:** F = index × (D−1 settlement of that expiry's future ÷ D−1 index close).
- **Trial 1, 1-strike-ITM:** ATM is the listed strike nearest F. Trial 1 takes the next listed strike below ATM. Its expected delta is about 0.55 (B2: 0.54).
- **Trial 2, about 1% premium:** of the listed strikes, the one whose **modelled mid at entry** is closest to 1.0% of the index at entry. Ties go to the lower strike.
  - No historical bid or ask exists, so the modelled mid is used.
  - At 15 DTE an ATM monthly is worth about 1.0% of spot. This trial is therefore near ATM mid-month, OTM early in the month and ITM near expiry, with a delta of about 0.4–0.65. It is not the 0.65–0.75 in the request; the strike rule is kept as written (answer 2).
- **IV:** Black-76 IV implied from the strike's **D−1 settlement**, using D−1's forward and time to expiry. If no IV can be implied (settlement at or below intrinsic), the D−1 ATM IV is used and those cases are counted.
- **Pricing:** Black-76, r = 0, along the 5-minute index path, with time measured to 15:30 on expiry day.
  - **Entry is priced at IV − 1.5 vol points** (user's choice, answer 1).
  - **Exit is priced at IV.**
  - This is favourable to the trade (see "What B2 already tells us"). Two other pricings are reported, not graded: exit at IV − 1.5 with entry at IV (B2's convention), and both sides at IV − 1.5 (a lower day level with no change during the trade).
- **Costs:** charges from `core/options/vrp/costs.py` at 2026 rates, on the buy leg and the sell leg (STT 0.15% on the sale premium, plus exchange, SEBI, stamp, GST and brokerage), plus half the p75 spread on each side.
- **P&L units:**
  - Graded: **bps of delta-adjusted notional**, net per share ÷ (entry delta × index at entry) × 10⁴, the same as B2.
  - Also reported: % of premium, and rupees per lot at the lot size of the day.

## Trials

N on record is 263. This round adds:
- the 4 graded cells (2 strikes × 2 indices);
- 2 for the window choice made in the audit (full day vs 09:30–13:30).

That gives **N = 269**. The audit looked at more variants than that, so the DSR is optimistic.

## Gate to forward paper (graded per cell: index × trial)

**Discovery** is 2019-02-12 .. 2023-12-31. The **seen period** is 2024-01-01 .. 2026-11-30.

| # | Test | Bar |
|---|---|---|
| G1 | Discovery PF, net | > 1.15 |
| G2 | Discovery trade Sharpe, net (parser convention, annualised by the set's own frequency) | > 0.60 |
| G3 | Discovery placebo: net mean per trade above the **95th percentile** of a time-matched placebo | see below |
| G4 | Seen period 2024–26: net expectancy per trade | > 0 |
| G5 | Discovery deflated Sharpe on monthly returns, N 269 | > 0.50 (as in B2) |

**Placebo (G3):**
- For each real trade, take a random non-skipped session of the **same index and calendar year**.
- Enter at the **same clock time** as the real entry, long, with the same contract rule, strike rule, exits, pricing and costs.
- Use 200 seeds, starting at seed 20261212.
- A second placebo, with a random entry time inside 09:30–13:30 on the **same session**, is reported but not graded. It asks whether the signal's timing adds anything on the days it picks.

**Which cell advances:**
- Every cell that passes G1–G5 goes to forward paper.
- If both trials pass on one index, only the one with the higher discovery Sharpe advances.
- Each cell is judged on its own. A pass on one index says nothing about the other.

## Reported, not graded

1. **Replication of the audit:** the spot signal, held to 15:15 with no stop, for 2019–26, full day vs 09:30–13:30. It is set against the user's +4.93/+7.10 (NIFTY) and +9.03/+10.32 (BANKNIFTY) bps. This tests our engine, not the rule.
2. **Spot P&L with the frozen exits** (gross, plus at a flat 3.5 bps and at the futures 8.39 bps), so the cost of the option leg can be seen.
3. **Option-leg decomposition per trade:** delta, gamma, theta, the IV penalty, charges and spread.
4. **IV sensitivity:** the graded pricing (entry −1.5, exit flat), flat IV on both sides, both sides at −1.5, and exit-side −0.5 and −1.5 as in B2. Every gate line is shown under each, ungraded except the first.
5. **Breakdowns:** by year, exit reason, entry time bucket, DTE tercile and entry delta. Also counts of signals, of skipped days and of the IV fallback.
6. **Realised intraday IV change on the signal days covered by the recorded chains** (2026-07 onward): the count and the mean ATM IV change from entry to exit. The sample is small; it shows whether −1.5 vol points is the right size.
7. **Five worked days per index before the full run:** indicators, the trigger bar, the strike, the premiums, the stop and trail path, and the exit.

## Order of work

1. **Data check:** sessions kept and skipped, signal counts by year and index, and whether the replication matches. No option P&L at this step.
2. **Five worked days per index.**
3. **The full run:** every cell, the gate and the diagnostics in one run.
   - Results go to `docs/ST_RSI_R1_BB_V2_RESULTS_<date>.md` and are committed before they are reported.
   - A Lab entry goes in `research/lab/strategies.json` with the trade files.

## What a pass or a fail means

- **Pass:**
  - The cell goes to **1-lot forward paper** on live option quotes, using the frozen rule and the same strike rule. Each paper trade is in the ledger (who=system, paper), with a 15:15 hard flat.
  - **The forward paper is the holdout.** It is reviewed after a fixed number of closed paper trades (open question 4), on G1, G2 and G4 using the real fills and quotes, after **40 closed trades per advancing cell** (about 8–12 months).
  - Real money needs that review **and** the user's go-ahead.
- **Fail:** reported as failed. The results doc ends with a proposed next round, drawn from the diagnostics. It is not re-tuned in this round.

## Answers (user, 2026-12-12, before any run)

1. **IV:** price the entry at the lower IV (D−1 settlement IV − 1.5 vol points); the exit is priced at the D−1 settlement IV. The other pricings are reported, not graded.
2. **Strikes:** kept as strike rules (1 strike ITM; the strike whose modelled mid is nearest 1% of the index), not delta targets (Claude's recommendation).
3. **G5 (DSR > 0.50 at N 269):** kept as a gate (Claude's recommendation).
4. **Forward-paper review:** after 40 closed trades per advancing cell (Claude's recommendation).
