# ST-RSI round G results: trailing exits on the round F rule (tuning round), 2026-12-13

**Basis:**
- Pre-registration: `docs/ST_RSI_ROUND_G_PREREG_2026-12-13.md` (f9a1bcf), committed before any number was read.
- Run: `python -m research.st_rsi.round_g full`.
- Full tables: `research/st_rsi/round_g_full_2026-12-13.txt` (and `.json`).
- N = 443. Net is in bps of index per trade, at 2026 costs, on real Breeze option prices.
- Discovery is 2019-23; 2024-26 has been seen. Every number here is **TUNED**.

**Checks before the run:**
- Worked trades (`round_g check`, 2019-23 only) were checked by hand against the definitions before the summary was read: 4 index-trail trades and 5 premium-trail trades.
- The engine change leaves rounds C and F unchanged (`tests/acceptance/test_builder_parity.py`, 4/4).

## The pre-registered verdict per cell

The pick is the configuration with the best 2019-23 Sharpe.

| Cell | Pick | Baseline Sharpe → pick | 2024-26 net, baseline → pick | Verdict (pre-registered rule) |
|---|---|---|---|---|
| NIFTY buy CE A | index trail, trigger 0.6, keep 0.75 | 1.63 → 1.81 | +1.33 → +1.49 | improves, holds up |
| NIFTY buy CE B | index trail, trigger 0.6, keep 0.75 | 1.59 → 1.71 | +1.41 → +1.58 | improves, holds up |
| NIFTY sell PE A | premium SL 30, trail 20/20 | 1.88 → 2.08 | +1.38 → +1.79 | improves, holds up |
| NIFTY sell PE B | premium SL 30, trail 10/10 | 1.96 → 2.14 | +1.33 → +1.94 | improves, holds up |
| BANKNIFTY buy CE A | index trail, trigger 1.0, keep 0.75 | 1.26 → 1.29 | +1.25 → +1.35 | no improvement (fails G5, DSR 0.19): keep no trail |
| BANKNIFTY buy CE B | index trail, trigger 0.3, keep 0.5 | 1.96 → 2.06 | +1.30 → +1.42 | improves, holds up |
| BANKNIFTY sell PE A | index trail, trigger 1.0, keep 0.75 | 1.45 → 1.46 | +1.58 → +1.61 | improves, holds up |
| BANKNIFTY sell PE B | index trail, trigger 0.3, keep 0.5 | 2.23 → 2.28 | +1.49 → +1.21 | improves 2019-23, does not hold up in the seen years |

## What it means (hand-written after reading the tables)

**The trails do not change the edge. They reshape it a little, and the size of the change is what twelve noisy tries would produce.**

1. **The improvements are as large as the spread across the grid.**
   - In every cell, the 12 configurations move the 2019-23 Sharpe by between about −0.25 and +0.20.
   - They move the 2019-23 net per trade by at most +0.45 bps; most lower it.
   - The best of 12 tries being +0.1 to +0.2 of Sharpe above the baseline is what choosing the maximum of twelve noisy draws gives.
2. **The picks do not agree with each other.** Five different settings win across seven cells. A real effect from trailing should favour a similar setting across the cells.
3. **Trades the trail closed earn about what the baseline exit gave on the same signal.**
   - NIFTY buy CE A pick: +49.1 vs +48.0 bps on 26 trades.
   - The index trail rarely fires on this rule, because the Supertrend exit usually comes first.
4. **The only consistent pattern is the premium stop on NIFTY sell PE.**
   - All 6 premium configurations raise the 2024-26 net in both versions: +0.30 to +0.61 bps a trade.
   - The 2019-23 change ranges from −0.35 to +0.20.
   - This is a stop-loss on a short put cutting the worst losers, read on seen years.
   - It does not appear on BANKNIFTY sell PE, where the premium configurations lower 2019-23 in every cell.

**Recommendation:** no trail cell goes to paper. Round F stays as it is, with no trail, and the round F paper book is unchanged.
- If a candidate is wanted, the only one with a consistent reading is **NIFTY sell PE with a 30% premium stop**. It is a weak case, with no 2019-23 gain, and would need the user's go-ahead as a separate tuned paper cell.
- Per the pre-registration this round is not re-tuned.

## Bookkeeping

- The trial count is now **N = 443**.
- The Builder's base count moves from 347 to 443.
- Lab entry: `st_rsi_g_trail` (FAIL as a change: no robust improvement).
