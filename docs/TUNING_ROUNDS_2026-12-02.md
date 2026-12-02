# Tuning rounds 1 and 2: grids committed before any number (2026-12-02)

These are the first rounds under the tuning-round rule (CLAUDE.md, user 2026-12-02, 318b2b1). Every configuration listed here counts as a trial. Nothing outside these lists is run in these rounds.

**Common rules (both rounds):**
- **In-sample:** entries before 2024-01-01. The best configuration is picked only on in-sample monthly t, among configurations with at least 150 in-sample trades.
- **Seen period:** 2024-01-01 .. 2026-10-31. The yearly totals of both base strategies have already been read, so this is not a clean holdout. The chosen configuration must still be > 0 there.
- **The real holdout** is forward paper trading from the day the chosen configuration is frozen.
- **Label:** results stay "tuned" until forward paper passes. No real capital; trading stays paused.

## Round 1: Darvas 15-minute exits plus a market trigger

**Base trades:** the 843 Bucket B trades of `docs/DARVAS_INTRADAY_EXITS_RESULTS_2026-12-02.md`, arm A and arm B, unchanged (cache `~/.quantos/research_darvas_intraday`). A trigger only decides whether a trade is taken. It is read at the close of the breakout day, and the entry is the next open, as before.

**Data for the triggers:**
- Breadth: the AMFI top 500 on that day, from the same L1 snapshot (adjusted daily closes, latest segment). Breadth = the share of members with at least 200 bars whose close is above their 200-day simple average.
- NIFTY: `~/.quantos/index_bars/NIFTY.csv` closes.

**Grid (17 triggers × 2 arms = 34 configurations):**

| Family | Trigger: take the trade only if | Settings |
|---|---|---|
| Breadth | breadth ≥ X | X = 40%, 50%, 60%, 70% |
| Breadth | breadth today > breadth 20 sessions ago | 1 |
| NIFTY trend | NIFTY close > its 200-day average | 1 |
| NIFTY stretch | NIFTY 252-session return ≤ Y | Y = 10%, 20%, 30% |
| NIFTY stretch | NIFTY close / 200-day average − 1 ≤ Z | Z = 5%, 10% |
| Recent hit rate | mean net R (same arm) of the last N Bucket B trades closed by the breakout day > 0 | N = 10, 20, 40 |
| Recent hit rate | the same, fed by trades of all box widths | N = 20, 50, 100 |

When there are fewer than N closed trades, the trade is taken.

**Trials for the deflated Sharpe:** 43 earlier + 34 = **77**.

**To go to forward paper,** the chosen configuration must meet all six:
1. In-sample mean net R > 0 and monthly t ≥ 2.5 (months with ≥ 3 trades).
2. In-sample mean > 0 at 2× costs.
3. In-sample mean above the 95th percentile of the random-entry placebo. This uses the existing 200 draws for the kept trades, unchanged.
4. Deflated Sharpe > 0.95 on in-sample monthly means, N = 77.
5. Both in-sample halves > 0 (split 2021-01-01).
6. Seen period 2024+ mean > 0.

## Round 2: turnaround flipped to short stock futures (WITHDRAWN, never run)

**Withdrawn 2026-12-02 before any number:** the user clarified that a flip means a new short strategy on failed breakouts, not reversing the turnaround trades (round 3). Its 12 configurations were never run and are not counted as trials. The text below is kept as committed.

**Base trades:** Arm 2 (turnaround) from `scripts/measure_base_entry.py`: same scan, same entry days, same data (`data_cache/l1_store`). Each trade is reversed into a short.

**Rules:**
- **Who qualifies:** only stocks with a stock future (FUTSTK) in that day's NSE F&O bhavcopy (`data_cache/nse_bhavcopy/raw`). The bhavcopy starts on 2019-02-11, so entries before that are dropped and counted.
- **Short:** sell at the entry open, using the cash price as the futures proxy.
- **Short stop (grid):** if a day opens at or above the stop, cover at the open. If the high reaches it, cover at the stop. The stop is checked before anything else that day.
- **Otherwise:** cover on the day and at the price where the long trade exited (its stop, trail, break-even, time limit or data end).
- **1R** = the long trade's risk (entry − long stop).
- **Stock-future costs:** 3 bp a side, plus 0.05% STT on every sell (the entry and each roll), on the notional. Rolls are the month-ends crossed.
- **Hedge:** long NIFTY futures, sized beta × notional. Beta is the 252-session OLS slope from `measure_base_entry_hedged.beta`. Costs are 1 bp a side plus STT on the sells. The index exit is the open on gap exits, the close on time or data-end exits, and otherwise the worse for the long (the lower of open and close).

**Grid (4 stops × 3 hedges = 12 configurations):**
- Short stop: none, entry + 1R, entry + 1.5R, entry + 2R.
- Hedge: beta × notional, 1 × notional, none.

**Trials:** 77 + 12 = **89**.

**To go to forward paper,** the chosen configuration must meet all six:
1. In-sample mean net R > 0 and monthly t ≥ 2.5.
2. In-sample mean > 0 at 2× costs (stock and hedge).
3. Monthly bootstrap 95% CI > 0 in-sample.
4. Deflated Sharpe > 0.95, N = 89.
5. Both in-sample halves > 0 (split 2021-07-01).
6. Seen period 2024+ mean > 0.

**Reported, not scored:** coverage (dropped for no futures or before the bhavcopy), the carry net of the hedge, and exits by reason.

## Round 3: short failed breakouts in F&O stocks (new strategy, user 2026-12-02)

**Idea (user):** find Darvas or momentum breakouts in F&O stocks, then short the ones that fail.

**Data:**
- Daily bars: the L1 snapshot `~/.quantos/l1_snap_20261113` (adjusted, latest segment).
- F&O membership: the stock has a stock future (FUTSTK) in the first NSE F&O bhavcopy of the breakout's month (`data_cache/nse_bhavcopy/raw`, from 2019-02).
- Window: breakouts 2019-02-11 .. 2026-10-31.

**Breakouts (2 sources):**
- **Darvas:** FRESH BREAKOUT, all box widths, from the round-1 cache (the same `analyse_symbol` entries, AMFI top 500). Level = the box ceiling.
- **Momentum:** a close above the highest high of the prior 252 sessions, close > previous close, volume ≥ 1.5 × its 20-day average. Level = that prior 252-session high.
- While a breakout's watch window is open, a new breakout from the same source on the same stock is ignored.

**Failure and short:**
- **Failure:** within W sessions after the breakout day, the first daily close below level − m × ATR(14), using a simple 14-day mean true range.
- **Short:** at the next open, with futures and the cash price as the proxy.
- **Stop:** the highest high from the breakout day through the failure day, + 0.1 ATR. A session that opens at or above the stop is skipped and counted.
- **1R** = stop − entry.
- **Exit:** a gap above the stop fills at the open; a high at or above the stop fills at the stop; otherwise the close after T sessions.
- **Costs:** 3 bp a side + 0.05% STT on every sell, + rolls at month-ends.
- **Hedge (grid):** none, or long NIFTY futures of beta × notional, as in round 2.

**Grid:** source {Darvas, momentum} × W {5, 10} × m {0, 0.5} × T {10, 20} × hedge {none, beta} = **32 configurations**. Trials for the deflated Sharpe: 77 + 32 = **109**.

**In-sample:** breakouts 2019-02-11 .. 2023-12-31. **Holdout:** 2024-01-01 .. 2026-10-31. This strategy has never been run, so this is a clean holdout. Holdout numbers are computed **only** for the chosen configuration.

**Pick:** the highest in-sample monthly t among configurations with at least 150 in-sample trades.

**Placebo:** for each real short, a random session in the same calendar month on the same stock, shorted at its open with the same % stop distance, the same T and the same hedge. 200 seeds, seed 20261203.

**To go to forward paper,** the chosen configuration must meet all of these in-sample:
1. Mean net R > 0 with monthly t ≥ 2.5 (months with ≥ 3 trades).
2. Mean > 0 at 2× costs.
3. Above the placebo's 95th percentile.
4. Deflated Sharpe > 0.95 at N = 109.
5. Both halves > 0 (split 2021-07-01).

In the holdout it must have:
6. Mean > 0 with monthly t ≥ 1.5.
