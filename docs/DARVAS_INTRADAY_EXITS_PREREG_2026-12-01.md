# Darvas entries, intraday exits, with and without pyramiding: pre-registration (signed off 2026-12-01)

**Asked by the user 2026-12-01:** keep the daily Darvas entry but manage the trade on a lower timeframe. The shape is the Darvas way:
- cut losers fast;
- once a trade is well up, protect a profit of at least 4-6%;
- after that, trail for the best result.

The user also asked to test **pyramiding** (adding to winners), which no earlier test here has done. The user chose Darvas over the turnaround entry: the turnaround entry failed on the stocks it picks, while Darvas failed on its exits and fills (stops filled at prices that never traded, c5dea3b).

**Status:** SIGNED OFF by the user 2026-12-01 ("go") on the draft in chat. The lock (+8% → +5%) and the adds (50% × 2) are frozen. Data check and 5 worked trades next, then one run.

**On record:** Darvas ATR-stop OOS turned from PASS to FAIL once gap-through stops were filled at the open (PF 1.46 → 1.09, 11-28). The trailing-stop and box-width versions also fail. This test changes the exits only, and must beat a random-entry placebo with the same exits.

## Data

- **Daily bars:** the frozen L1 snapshot `~/.quantos/l1_snap_20261113` (raw bhavcopy, adjusted with its actions; the latest segment per stock, as in the base-entry test). Last session 2026-11-12.
- **Intraday:** Fyers 5-minute bars from the VM's L1 store, copied 2026-12-01 to `~/.quantos/m5_vm_20261201` (534 stocks, from 2017-12).
  - Put on the daily scale with `M5Store.adjusted`.
  - Rolled up into 09:15-aligned **15-minute bars**.
- **Universe:** AMFI top 500 on the breakout day (`universe_lookup` from `scripts/measure_base_entry.py`).
- **Window:** breakouts 2018-02-01 .. 2026-10-31. Trades still open on 2026-11-12 are closed at that day's close and labelled.
- **Survivorship:** the 5-minute history exists only for stocks listed and in the VM's list today.
  - Entries on stocks without it are counted and reported, not traded.
  - Before the run, any such stock that is still listed is fetched (`scripts/fetch_m5.py --extra`, on the VM after 15:30 IST).
  - Delisted stocks cannot be fetched. This flatters the absolute result. The placebo uses the same stocks, so the comparison with it is fair.
- **Integrity check per trade:** the entry day's first 5-minute open must be within 1% of the daily adjusted open. Otherwise the trade is dropped and counted.
  - A held session with no 5-minute bars uses its daily bar as a single bar (stop at min(open, stop)), counted.

## Entry (unchanged Darvas rule)

- `analyse_symbol` with `WIDE_CFG` on the last 756 daily bars, as in the OOS backtest.
- Status **FRESH BREAKOUT** on day i.
- **Bucket B:** box width in (35%, 50%], the live rule.
- In the universe on day i.
- **Entry:** the open of session i+1, which is the first 15-minute bar's open.
- **Initial stop:** box ceiling − 2 × ATR(14) at day i, the existing Darvas ATR stop. A session that opens at or below it is skipped and counted.
- **1R** = entry − initial stop, per starting unit.

## Management on 15-minute bars (both arms)

On each bar, in this order:
1. **Stop:** if the bar's low ≤ the stop in force, exit at **min(bar open, stop)**. Gaps through the stop fill at the open.
2. **Lock:** the first time a bar **closes ≥ entry × 1.08**, the stop rises to at least **entry × 1.05**, from the next bar.

At each session close:
3. **Box trail:** run `analyse_symbol` on the daily bars to that day.
   - If it reports a box whose ceiling is above the highest ceiling seen so far (the breakout box's at entry), that is a **new box**.
   - The stop rises to that box's **floor** if the floor is higher, from the next session.

The stop is never lowered. There is no target and no time stop: the trade runs until the stop is hit or the data ends.

## Arm A: exits only

One unit. Net R = (exit − entry) / 1R − costs.

## Arm B: exits plus pyramiding

- **When an add is allowed:** after the lock is armed, each new box (step 3) allows one add.
- **What triggers it:** a 15-minute bar that closes above that new box's ceiling. The add is **0.5 unit** at the next bar's open.
- **Limit:** at most **2 adds**.
- **Stop:** all units share the one stop.
- **Risk check:** an add is skipped (and counted) if, at its fill, the open risk of all units would exceed 1R. Open risk is Σ unit × (fill − stop) in starting-unit R; locked profit counts as negative risk.

Net R = Σ unit × (exit − fill) / 1R − costs on every unit.

## Costs and tax

- **0.15% of notional on each buy and each sale**, every unit: about 0.3% round trip for equity delivery (STT, stamp duty, exchange charges, GST, DP).
- **2× costs** is reported and scored.
- **Tax** is reported only: net return per trade on the starting notional, after 20% STCG applied to each year's net gain.

## Placebo (random entry, same exits)

For every real trade, a random entry on the same stock:
- a session drawn uniformly from the same calendar month, entered at its open;
- the initial stop at the same percentage distance below entry as the real trade;
- the highest ceiling seen = the ceiling of the box `analyse_symbol` reports the day before, or the entry price if none;
- the same management, adds and costs.

200 seeds (seed 20261202).

## Pass criteria (each arm on its own; all must hold)

1. Mean net R > 0 with **t ≥ 2.5** on monthly means (entry month, months with ≥ 3 trades).
2. Mean net R > 0 in both halves (entries before and from 2022-01-01).
3. Mean net R > 0 at 2× costs.
4. The real mean net R exceeds the **95th percentile of the placebo** means. Otherwise the exit is doing the work and the entry carries nothing.
5. **Deflated Sharpe > 0.95** on the monthly means, with **N = 43 trials** (this is trials 42 and 43).

## Reported, not scored

- Mean % return per trade on the starting notional, before and after tax.
- Win rate, mean win and mean loss in R.
- Exits by reason (initial stop, lock, box trail, data end).
- Holding days, adds taken and adds skipped.
- Arm B minus Arm A on the same trades.
- The same trades under the old daily-bar ATR trail with gap fills at the open, as a reference.
- All box widths (not only Bucket B).
- Data coverage: entries without 5-minute data, integrity drops, daily-bar fallback sessions.

## What a pass means

A pass goes to a falsification round (criteria written before it runs). Then the user decides about paper or any size. Trading stays paused, and nothing changes the live Darvas paper executor or its frozen go/no-go.

A fail is reported as failed and not re-tuned in this round: no other lock level, add size, trail or timeframe.
