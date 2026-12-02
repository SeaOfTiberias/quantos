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
