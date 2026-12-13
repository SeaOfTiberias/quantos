# ST-RSI round E: v2 on index futures (tuning round, pre-registration, 2026-12-13)

**Asked by the user 2026-12-13** ("yes please lets do futures"), after diagnostics 7 and 8 in `docs/ST_RSI_R1_BB_V2_RESULTS_2026-12-12.md` (686fd72, 5d95272):
- The user's TradingView trade lists replicate this engine.
- Those lists trade the index itself, at 3.5 bps a round trip.
- v2 as frozen, on real futures bars at 2026 costs, fails:
  - BANKNIFTY: 2019–23 net +3.00 bps (PF 1.10); 2024–26 −3.10.
  - NIFTY: +0.72 and −7.15.
- A round trip now costs about 8–9 bps. That is the futures STT of 0.05% on the sale since 2026-04-01, plus slippage.
- **This round tests two changes meant to raise the gross per trade:**
  - dropping the Supertrend-flip exit, which closes small moves that still pay the full cost;
  - round C's trend-day filter.

**The years 2024–26 have already been read**, as spot and as futures under the frozen rule. G4 is reported as before, but **the holdout is forward paper** from the day the rule is frozen. A pass is labelled **"tuned"**.

## Fixed (v2 as signed off, `docs/ST_RSI_R1_BB_V2_PREREG_2026-12-12.md`)

**Signals, on 5-minute index bars:**
- Supertrend(10, 3) rising;
- RSI(14) > 70;
- close > D−1 pivot R1;
- close > BB(20, 1 SD) upper.

**Timing:**
- Signal bar closes 09:30–13:30.
- One trade per session.
- Expiry days are skipped.
- The window is 2019-04-01 .. 2026-11-30, with discovery to 2023-12-31.

## Instrument, fills and costs
- **Instrument:** the front-month index future (`data_cache/futvol_5m`, Fyers continuous 5-minute bars). One lot: NIFTY 65, BANKNIFTY 30.
- **Entry:** the futures open of the bar after the signal bar.
- **Stop:** the futures entry − 0.25 × the index's D−1 ATR(14). It is checked intrabar on the futures low, and fills at the stop, or at the open if the bar gaps through.
- **Trail:**
  - It arms when the futures MFE reaches 0.60 × ATR.
  - From the next bar, the stop is max(stop, entry + 0.5 × MFE).
- **Supertrend flip:**
  - the index Supertrend closes falling;
  - the exit is at the next futures bar's open.
- **15:15:** the close of the futures 15:10 bar.
- **Costs:**
  - the 2026-04-01 futures charges (`core/pairs/costs.py`) on every trade;
  - slippage 1 bp in, 1 bp out, 2 bps on stop exits.
- **Units:** P&L in bps of futures notional at entry.

## Grid (8 configurations: 2 indices × 2 × 2)

| Dimension | Values |
|---|---|
| Trend filter | F0 none (v2); **F1** signal close > D−1 high |
| Exit | X0 the v2 stack (stop, trail, flip, 15:15); **X1** no flip exit (stop, trail, 15:15) |

**N = 331 + 8 = 339** in the deflated Sharpe.

## Gates and pick
- **Gates (as in rounds C and D):**
  - G1: discovery PF > 1.15.
  - G2: discovery trade Sharpe > 0.60.
  - G3: discovery net beats the 95th percentile of a time-matched placebo. The placebo is 200 seeds; each takes a random entry bar in the same session's signal window and walks the same exits on futures.
  - G4: 2024–26 net > 0.
  - G5: DSR > 0.50 on monthly returns, N 339.
- **Pick, per index:** among configurations with at least 60 discovery trades that pass G1 and G2, take the highest discovery Sharpe. It is then graded on G1–G5.
- **Pass:** a 1-lot forward paper job on Fyers futures quotes. It is reviewed at 40 trades, with no means read before that. Paper only, no orders. The trading pause still holds except for momentum v1.
- **Fail:** the v2 futures route is closed, and the report proposes the next round.

## Reported, not graded
- All 8 cells.
- Each cell at 1.5× costs, and at the charges in force on each trade date.
- By year, exit reason and entry hour.
- The top 10 trades' share of the profit.
- Rupees per lot.

## Prior, stated before the run
- **The cost hurdle is high.** At 2026 costs it is about 8.5 bps a trade, and frozen v2 makes +5.2 bps on BANKNIFTY futures in 2024–26 before costs.
- **A pass needs a large lift.** Both changes together must add more than about 3 bps a trade in 2024–26 without losing discovery. I expect a fail on NIFTY and, more likely than not, on BANKNIFTY too.

## Order of work
1. This document is committed before any P&L.
2. The run. The data is already cached; no fetch is needed.
3. Results go to `docs/ST_RSI_ROUND_E_RESULTS_<date>.md`, committed before they are reported, with Lab entries and trade files.
