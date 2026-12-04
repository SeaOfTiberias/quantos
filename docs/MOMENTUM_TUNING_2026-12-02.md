# Momentum: beat NIFTY 200 Momentum 30 (tuning round, grid committed 2026-12-02 before code)

## Why

The 17-year grid (`docs/CONDITIONS_GRID_LONG_2026-12-02.md`, cba22fc) found 12-1 momentum (top 20 of the top 500) is the one edge that held in every condition.

**Head to head with the NIFTY 200 Momentum 30 index (price index, TradingView), 2020-11 .. 2026-10:**

| | CAGR | Vol | Max DD |
|---|---|---|---|
| Ours, net of 0.45% round trip | +34.7% | 30.1% | -36.4% |
| Momentum 30 index | +15.5% | 18.6% | -29.0% |
| NIFTY | +12.1% | 14.2% | -14.8% |

- Ours beats the index by +1.5% a month (t 2.1), in 57% of months.
- The goal now is the version that beats it **best per unit of risk**, and to find out where our extra return comes from (smaller stocks or method).

## Grid (144 configurations, all counted as trials in the deflated Sharpe)

| Knob | Values |
|---|---|
| Universe | top 200, top 500 by 60-session median traded value (point-in-time) |
| Score | 12-1 return; 6-1 return; blend = mean of the cross-sectional z-scores of 12-1 and 6-1 |
| Volatility adjustment | none; score / 252-day realised volatility (the index's method) |
| Holdings | 10, 20, 30, equal weight |
| Buffer | none; keep a holding while its rank <= 2N |
| Rebalance | monthly; quarterly (Jan, Apr, Jul, Oct) |

## Engine

- Month-end close to month-end close on split- and bonus-adjusted prices.
- Ranks use data to the previous month-end.
- A stock that stops trading earns 0 after its last close.
- **Costs:** 0.225% for each name entering and each name leaving (0.45% round trip).

## Selection and check

- **Tune on 2011-02 .. 2018-12 only.** Pick the configuration with the best in-sample net Sharpe (monthly, annualised).
- **Report for the pick:**
  - deflated Sharpe with N = 144;
  - one run on 2019-01 .. 2026-10 (CAGR, vol, max drawdown, Sharpe);
  - the head-to-head against the Momentum 30 index on 2020-11 .. 2026-10.
- **Also reported:** the best top-200 configuration (the like-for-like comparison with the index), and the whole grid's in-sample ranks.

**Label:** 2019-2026 has been read for the baseline configuration, so the pick's results are **tuned**. The true holdout is forward paper from the day the rule is frozen. Candidate 11's paper run on the VM (since 2026-07-27) is the natural home for it.

## Result (2026-12-02, TUNED): volatility-adjusted 12-1 momentum beats the Momentum 30 index in every year since 2021

Full output: `research/momentum/tuning_results_2026-12-02.md`; stress checks: `research/momentum/stress_2026-12-02.txt`.

**Pick (best in-sample Sharpe): top 500, 12-1 return / 252-day volatility, 30 names equal weight, monthly.**

| Period | CAGR | Vol | Sharpe | Max DD |
|---|---|---|---|---|
| In-sample 2011-02 .. 2018-12 | +32.5% | 22.8% | 1.36 | -26.0% |
| Check 2019-01 .. 2026-10 (tuned) | +33.6% | 24.4% | 1.32 | -29.0% |
| Head to head 2020-11 .. 2026-10 | +37.7% | 23.3% | 1.50 | -29.0% |
| Momentum 30 index, same months | +15.5% | 18.6% | 0.87 | -29.0% |
| NIFTY, same months | +12.1% | 14.2% | 0.87 | -14.8% |

- The pick beats the index by +1.57% a month (t 3.35) and is ahead in 64% of months.
- Year by year it beats the index in 2021, 2022, 2023, 2024, 2025 and 2026 to date.
- Deflated Sharpe with 144 trials: 0.85.
- **What drives it** (mean in-sample Sharpe across the grid):
  - volatility adjustment 0.90 vs 0.61 without (the biggest single lever, and the index's own method);
  - top 500 0.88 vs top 200 0.63 (smaller stocks add return);
  - 12-1 lookback 0.88 vs 6-1 0.68;
  - monthly rebalancing 0.83 vs quarterly 0.69;
  - the number of holdings and the buffer barely matter.
- **Like-for-like with the index (top 200 only):** 10 names, vol-adjusted, still beats the index by +1.42% a month (t 2.54). So the method beats the index on its own universe; smaller stocks add more on top.
- **Stress:**
  - at triple costs the pick still makes +28% CAGR, Sharpe 1.15 on 2019-26;
  - capping every stock-month at +57% (the 99th percentile) leaves Sharpe 1.28.
  - The edge is not a few lucky stocks and not cost-fragile.

**Caveats, to address while building:**
- The engine trades at the month-end close, on the same close the ranks use. Live, the order fills the next session.
- Stocks in ASM/GSM surveillance or locked at their upper circuit can't always be bought; that isn't modelled yet.
- A drawdown of about -26% to -30% is normal for this strategy.

**Next:**
1. Freeze this rule and start forward paper (the true holdout).
2. Round 2 to improve it: crash protection, the next-day fill, ASM/circuit exclusions, sector caps.

## Frozen rule and paper book (2026-12-02)

- **momentum_v1** = the round-1 pick, frozen in `core/momentum/vol_momentum.py` (tests: `tests/unit/test_vol_momentum.py`).
- **Paper book:**
  - `scripts/run_paper_momentum_v1.py`, Rs 10 lakh notional;
  - rebalances on the first session of each month at that session's open, from the previous month-end's ranking;
  - first fill on 2026-12-03 (the session after the freeze), so the book is fully forward;
  - VM timer at 20:30 IST weekdays, after the L1 refresh.
- **Live ranking vs backtest:** for November 2026 the live code matches the backtest on 27 of 30 names; the 3 differences are at ranks 26-30.

## Round 2 grid (committed 2026-12-02 before round-2 code)

**Realism added to every configuration:**
- **Next-day fill.** The ranking uses the month-end close. Buys and sells fill at the open of the first session of the next month, and the holding runs to the next month's first open.
- **Upper-circuit skip.** A name whose fill-day open is >= 4.9% above the prior close with open = high (locked at the upper circuit) is skipped. The next-ranked name is taken instead.
- **ASM/GSM:** no history is available, so it isn't modelled.

**Sector cap: dropped.** Industry labels exist only for current index members, not for delisted or smaller stocks, so a cap would be applied unevenly.

**Knobs (8 configurations; cumulative trials 152):**

| Knob | Values |
|---|---|
| Crash protection | none; **trend half** = hold 50% (rest in cash at IN10Y/12) when NIFTY < its 10-month average at the signal month-end; **vol target** = exposure = min(1, 20% / the strategy's trailing 6-month realised vol), the rest in cash; **bear half** = 50% when NIFTY's 12-month return < 0 |
| Rank buffer | none; keep a holding while its rank <= 60 |

Fixed: top 500, 12-1 / 252-day vol, 30 names, monthly.

**Selection:**
- Best in-sample (2011-02 .. 2018-12) net Sharpe.
- Reported for the pick: check 2019-01 .. 2026-10, the head-to-head against the Momentum 30 index, worst drawdown, and DSR with N = 152.
- Also reported: the realism cost alone (same-close vs next-open vs next-open + circuit skip) on momentum_v1.
- Labelled **tuned**.
- If a round-2 configuration beats v1 on Sharpe and drawdown in both periods, it becomes **momentum_v2** with its own forward paper book. v1 keeps running unchanged.

## Round 2 result (2026-12-02, TUNED): realism costs little; v1 stays by the committed rule; the trend overlay is the best candidate, picked after the fact

Full output: `research/momentum/round2_results_2026-12-02.md`.

**Realism cost on momentum_v1:**

| Fill | In-sample | Check 2019-26 |
|---|---|---|
| Same month-end close (round 1) | +32.5%, Sharpe 1.36 | +33.6%, Sharpe 1.32 |
| Next open + upper-circuit skip | +31.6%, Sharpe 1.32 | +33.1%, Sharpe 1.33 |

- Trading the next morning instead of at the ranking close costs about 1% a year in-sample and nothing in the check.
- The circuit skip barely matters.

**The grid (all with the next-open fill and the circuit skip):**
- The **rank buffer hurts** everywhere, by 5-6 points of CAGR: momentum decays faster than the turnover it saves.
- **The committed rule picked "bear half"** (best in-sample Sharpe, 1.42; DSR 0.88). On 2019-26 it fell to Sharpe 1.16 with the same -29.9% drawdown. It does not beat v1 in both periods, so **v1 stays.**
- **"Trend half"** means half in cash when NIFTY is below its 10-month average.
  - It beats v1 on Sharpe and drawdown in **both** periods: in-sample 1.38 vs 1.32 and -23.0% vs -25.9%; check 1.54 vs 1.33 and **-18.2% vs -29.9%**, giving up 1.6 points of CAGR.
  - It ranked second in-sample (1.38 vs 1.42), so the committed rule didn't pick it. Choosing it now would use the 2019-26 result to choose.
  - So it **cannot count as checked**: its only valid test is forward paper. It is labelled "picked after the check".
- **Vol targeting** helps in-sample only (Sharpe 1.41 to 1.19 on check).

**Decision:**
- momentum_v1 keeps its paper book unchanged.
- The trend-half overlay is proposed as a second paper book (momentum_v1 + trend half), labelled "picked after the check". Its first fill would be the next first-session-of-month after it is deployed.
- Deploy outside market hours, on the user's OK.

## Second paper book: momentum_v1 + trend half (user OK 2026-12-02)

- Rule: momentum_v1 unchanged, but for the month hold 50% cash when NIFTY's close at the signal month-end is below the mean of its last 10 month-end closes. Exposure is set at each monthly rebalance. Moving exposure costs 0.225% on the equity moved. Cash earns nothing in the paper book, which is harsher than the backtest (that credited the 10-year yield).
- Label: **picked after the check.** It ranked 2nd in-sample, so its 2019-26 numbers are not a test. Forward paper from 2026-12-03 is its only test.
- Code: `vol_momentum.trend_exposure` plus an `exposure_fn` hook in `run_day`. With exposure 1.0 every step is identical to v1 (unit test).
- Runner: `scripts/run_paper_momentum_v1.py --variant trend_half`, state `~/.quantos/paper_momentum_trend_half/state.json`.
- Timer: `quantos-paper-momentum-trend.timer`, 20:35 IST weekdays.
- Signal at the first fill: NIFTY closed November 2026 at 26,151 against a 10-month average of 23,921, so December is fully invested and identical to v1.
- Comparison: v1 against trend half on return, Sharpe and worst fall, read at the same time as v1's review. No P&L verdict before 12 months, since the overlay only matters in a downtrend.

## Round 3 grid: better ranking signals (committed before code, 2026-12-02)

Goal: a v2 ranking that keeps v1's return with smaller crashes, starting from the two best-documented improvements on plain 12-1 momentum.

**Fixed (as v1 with round-2 realism):** top 500 by liquidity, 30 names, equal weight, monthly, next-session open fill, upper-circuit skip, 0.225% a side. Same in-sample window 2011-02..2018-12.

**Signals (5):**
1. `v1`: 12-1 return / 252-day vol (baseline).
2. `residual`: residual momentum. Regress each stock's monthly returns on NIFTY's over the 36 months to the end of month m-1 (at least 24). Score = sum of the residuals for months m-12..m-2, divided by their standard deviation.
3. `52w high`: month-end close / highest daily close of the last 252 sessions (adjusted, same segment).
4. `v1 + 52w`: mean of the cross-sectional z-scores of 1 and 3 within the month's universe.
5. `residual + 52w`: mean of the z-scores of 2 and 3.

**Overlay (2):** none, trend half (50% cash when NIFTY < its 10-month SMA at the signal month-end).

**Trials:** 10 configurations, cumulative DSR N = 152 + 10 = 162.

**Pick:** highest in-sample Sharpe. It becomes a third paper book (momentum_v2 candidate) only if all three hold:
- (a) its in-sample Sharpe beats v1 with the same overlay by at least 0.05;
- (b) its in-sample worst fall is no deeper than that v1's;
- (c) on 2019-26 its Sharpe is no more than 0.10 below that v1's.

**Why (c) is a veto only:** 2019-26 has already been read in rounds 1 and 2, so it can stop a pick but not choose one. The real test is forward paper. Results are labelled "tuned".

If nothing passes, v1 and trend half stay as they are, and round 3 is reported as failed.

## Round 3 result (2026-12-02): FAIL, v1 stays

Full table: `research/momentum/round3_results_2026-12-02.md` (`scripts/momentum_round3.py`).

| Signal (no overlay) | In-sample Sharpe / worst fall | 2019-26 Sharpe / worst fall |
|---|---|---|
| v1 (12-1 / vol) | 1.32 / -25.9% | 1.33 / -29.9% |
| residual | 0.64 / -33.6% | 1.16 / -28.6% |
| 52w high | 0.92 / -17.7% | 0.83 / -27.4% |
| v1 + 52w | 1.24 / -26.2% | 1.21 / -30.6% |
| residual + 52w | 0.88 / -25.8% | 1.16 / -29.6% |

- The best in-sample configuration is v1 / trend half (Sharpe 1.38). That is the existing second paper book, so criterion (a) fails by construction and no third book is made.
- With trend half, every signal's 2019-26 worst fall is about -17% to -18%. The overlay, not the ranking, is what cuts crashes.
- Caveat: residual momentum needs 24-36 months of history and the stock data starts in 2010, so it held fewer than 30 names in 23 early months. On 2019-26, with full history, it still trails v1 (+26.7% vs +33.1% a year). Per the round rules, no re-tune.
- DSR N is now 162.

## Data correction: unadjusted corporate actions (2026-12-04)

Found while reading the v1 trade list: the L1 snapshot's `actions.json` misses some splits and demergers (JSWSTEEL 1:10 split Jan 2017, GFLLIMITED demerger Aug 2019, PHILIPCARB 1:5 split Apr 2018 filed only under its new name PCBL). The store logs each one as an unexplained drop, but the momentum panels join price history straight across it, so it appeared as a fake loss of 80-90%.

- **Fix:** `scripts/infer_gap_actions.py` (8 tests) turns each logged drop between consecutive sessions into an adjustment: a known split/bonus ratio within 2% (31), otherwise the observed ratio, i.e. a demerger whose value the holder keeps (59). Left alone: tick noise under Re 1 (75) and drops after more than 7 days without a bar (3, possible suspensions). Most NSE stocks have a daily price limit of at most 20%, so a drop of 35% or more between consecutive sessions is a corporate action. List: `research/momentum/inferred_actions_l1_snap_20261113.csv`. `actions.json` is not changed; the corrected panels are separate files (`momentum_panel_corp.pkl`, `momentum_panel_open_corp.pkl`).
- **momentum_v1, round-2 realism (next open, circuit skip, 0.45% round trip), rule unchanged:**

| | In-sample 2011-02..2018-12 | Check 2019-01..2026-10 | All |
|---|---|---|---|
| Original panels | +31.6%, Sharpe 1.32, DD -25.9% | +33.1%, Sharpe 1.33, DD -29.9% | +32.4%, Sharpe 1.32, DD -30.3% |
| Corrected | +32.9%, Sharpe 1.38, DD -25.9% | +34.1%, Sharpe 1.37, DD -28.5% | +33.5%, Sharpe 1.37, DD -28.5% |

- The holdings differ in 26 of 189 months (30 names in all). This is a data correction, not a tuning round: the rule and the pick are unchanged. Earlier results in this doc and in the round 2/3 files used the original panels and were not rerun.
- The live ranker (`core/momentum/vol_momentum.py`) uses only the bars after a symbol's latest break, so an unadjusted split there excludes the name until it has 12 months of new history; it never shows a fake loss.
- Trade lists: `research/lab/trades/momentum_v1.csv` (corrected) and `momentum_v1_uncorrected.csv` (`scripts/momentum_v1_trades.py [--uncorrected]`).
