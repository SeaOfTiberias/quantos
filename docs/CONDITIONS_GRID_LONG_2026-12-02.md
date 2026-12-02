# Strategy x conditions grid on 17 years of daily data: rules (2026-12-02)

Committed before any strategy code or result. Follows `docs/MARKET_CONDITIONS_MODEL_PLAN_2026-12-02.md` round 2b, which failed only because the saved trade histories were 3-7 years long.

**Kind of round: tuning.**
- Parts of 2019-2026 were already read for some of these strategies: Darvas 2023+ and the failed-breakout short 2019+.
- So every number here is labelled **tuned**. The real holdout is forward paper.
- Nothing reaches capital without the user's go-ahead.

## Data (all point-in-time)

- **Stocks:** `data_cache/l1_store`. Daily NSE EQ bars from 2010-01-04 to 2026-10-23, 3,793 symbols, including about 870 later delisted or merged. Split and bonus adjusted on read (`L1Store.adjusted`).
- **Universe for month M:** the top 500 by median traded value over the 60 sessions up to the last session of M-1, ETFs excluded (same rule as `L1Store.universe`).
- **F&O list for month M:**
  - 2010-01 .. 2019-01: FUTSTK symbols in NSE's F&O bhavcopy on the month's first trading day (`scripts/fetch_fo_lists_history.py`);
  - from 2019-02: as in round 3.
- **NIFTY:** daily closes from the conditions raw data (Yahoo ^NSEI).
- **Conditions:** `research/conditions/monthly_table.csv`, read at the month-end **before** the trade's entry month.

## Fills and costs (all strategies)

- Signals use day t's close. Entry is at day t+1's open.
- **Stops:** fill at the stop, or at the open if the open is already through it.
- **Targets:** fill at the target, or at the open if the open gaps beyond it.
- **Long cash delivery:** 0.25% round trip in charges (STT, exchange, stamp, GST) plus 0.10% slippage per side = **0.45% round trip**.
- **Short via stock futures** (round 3's constants): 0.03% a side + 0.05% on the sell, plus 0.05% slippage per side.
- **Judged metric for every trade: net return minus NIFTY's return over the same entry-to-exit window**, sign-adjusted for shorts. This is a NIFTY-hedged result, and the hedge is tradable with NIFTY futures.
  - **Why:** raw long returns mostly track the market, so a condition grid on raw returns would only find "the market went up", which the conditions model already showed can't be forecast.
  - Raw net is reported alongside.

## The four strategies (one fixed configuration each, no grid)

**S1. Darvas breakout (daily re-implementation of `core/darvas/weekly_discovery.py`).**
- **Boxes:** weekly boxes from completed W-FRI weeks only, using `_detect_box` as written (3 weeks of no new high and 3 weeks of no new low).
- **Entry on day t:** close > ceiling + 0.1 x ATR14, previous close <= ceiling, volume >= 1.5 x its 20-day average, and box width <= 35%.
- **Exits:**
  - stop = ceiling - 2 x ATR14 (the ATR-stop version);
  - target = ceiling + box height;
  - when a new box confirms with a higher ceiling, the stop rises to new ceiling - 2 x ATR14 (never lowered) and the target to the new ceiling + height;
  - no time stop; trades still open at the data end are marked at the last close.
- One position per symbol at a time.
- **Known difference from the live code:** the live code also counts the current, unfinished week. Using completed weeks only removes look-ahead and can lag a box by up to a week.

**S2. 12-1 momentum rotation.**
- At each month-end, rank the next month's universe by the return from 12 months ago to 1 month ago, and hold the top 20 equal weight for the next month (entry at the next open, exit at the following month-end's close).
- One "trade" = one stock-month. Costs apply only when a name enters or leaves.

**S3. Short failed Darvas breakouts in F&O stocks** (round 3's chosen configuration: Darvas, W10, 0.5 ATR, T10).
- An S1 breakout in a stock that is in the F&O list for that month.
- **Failure:** a close below ceiling - 0.5 x ATR14 within 10 sessions of the breakout. Short at the next open.
- **Exits:** stop at the highest high since the breakout + 0.1 x ATR14; otherwise close out at the 10th session's close.
- Before 2019-02, cash prices stand in for futures prices, with futures costs applied.

**S4. Buy short-term dips in uptrends.**
- **Entry on day t:** close > SMA200, the 5-day return is <= -5%, and the stock is among the 5 lowest 5-day returns that day in the universe.
- **Exits:** sell at the next open after a close above SMA5, or after 10 sessions at the 10th session's close; emergency stop at entry - 3 x ATR14.
- One position per symbol at a time.

## Condition labels (6 labels x on/off = 12 cells per strategy, 48 cells)

| Label | "On" when (month-end before entry) |
|---|---|
| trend | `nifty_vs_sma10` > 0 |
| high vol | `rv3_z` > 0 (63-day realised vol vs its trailing 60 months) |
| FII buying | `fii3` > 0 |
| rates rising | `in10y_chg3` > 0 |
| geopolitics rising | `gpr_ind_chg3` > 0 |
| after a strong year | `nifty_r12` > 0.15 (the user's "bad years came after strong runs") |

## Selection and check

- Trades are averaged per entry month (the hedged metric), as in round 2b.
- **Selection period 2010-01 .. 2018-12.** A cell is **chosen** if:
  1. its mean monthly hedged return is > 0;
  2. cell minus the rest has Welch t >= 2.0 on months.
- **Check period 2019-01 .. 2026-10, run once for each chosen cell.** It **holds** if:
  1. its mean is > 0;
  2. cell minus the rest is > 0 (t reported).
- **Chance count:** 48 cells, so about 1.2 pass the selection t by luck. The report states this.
- Also reported for each strategy: the unconditioned hedged and raw results per period and per year, the trade count, and the share of stop exits.

## What follows

- **Any held cell:** forward paper inside the weekly conditions read (plan step 4), labelled tuned.
- **Two or more held cells on different strategies:** a "book by conditions" is drafted for paper.
- **No held cell:** the conditions approach is closed on this data, and that is reported plainly.

## Result (2026-12-02, TUNED): no condition edge; momentum works in every condition

Full output: `research/conditions/grid_long_results_2026-12-02.md`. Momentum checks: `research/conditions/grid_long_momentum_checks_2026-12-02.txt`. Data through 2026-11-12 (the L1 snapshot).

**The grid:**
- 48 cells. One reached t >= 2 in 2010-2018 (about 1.2 expected by chance), and it had a negative mean, so it wasn't chosen.
- 0 cells chosen and 0 held. **No strategy here has a condition under which it turns good.**
- "After a strong year" made no difference to any strategy (t -0.4 .. +0.4).

**Each strategy on its own** (hedged = minus NIFTY over the same window, net of costs):

| Strategy | Trades | Hedged per trade | 2010-18 monthly (t) | 2019-26 monthly (t) |
|---|---|---|---|---|
| S1 Darvas, ATR stop | 8,575 | -0.42% (raw +0.15%) | -0.88% (-3.4) | -0.70% (-3.0) |
| S2 12-1 momentum, top 20 | 3,800 stock-months | **+1.40%** (raw +2.25%) | **+1.08% (+2.0)** | **+1.57% (+2.8)** |
| S3 Failed-breakout short | 1,412 | +0.08% | -0.29% (-1.0) | +0.26% (+1.0) |
| S4 Dip buy in uptrend | 15,882 | -0.22% | -0.34% (-3.0) | -0.11% (-1.0) |

**On 17 years:**
- Darvas loses to NIFTY in 12 of 17 years. That confirms S7-3 and the ATR-stop FAIL over a much longer window.
- Dip-buying loses, and the failed-breakout short is about zero.

**Momentum falsification checks** (run because the momentum result was positive):
- **Top 20 vs the whole universe equal-weighted:** +1.4% a month in both halves (t 2.7 and 2.8).
- **Random placebo:** top 20 beats every one of 200 random 20-stock portfolios.
- **Deciles:** the returns rise almost monotonically from the worst decile to the best (-0.8% to +1.3% a month).
- **Outliers:** the median stock-month is slightly negative, and trimming the top and bottom 1% barely changes the mean. The edge is momentum's usual fat right tail, not data errors.
- **Bad years:** 2016, 2018, 2019, 2022 and 2025, at -1% to -2% a stock-month against NIFTY.

**Reading:**
- The only thing that works on this data is plain cross-sectional momentum, and it works across conditions rather than in one of them.
- This agrees with candidate 11 (momentum turnover, on VM paper since 2026-07-27) and the 07-21 review ("52w RS momentum still wins").
- It is not a new discovery, and it is labelled tuned.
- Its use is a sizing and risk question (momentum crashes), not a timing one.
- Nothing goes to capital without the user's go-ahead.
