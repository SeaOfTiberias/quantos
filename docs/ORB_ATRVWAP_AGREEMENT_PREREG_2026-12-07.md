# ORB 18 filtered by ATR-VWAP agreement: pre-registration (2026-12-07)

**Asked by the user 2026-12-06:** "this was good at picking direction: is that something we can leverage by combining that with other strategies?" They answered "yes do both" to two proposals: this test, and a forward log of the ATR-VWAP direction call.

**Kind:** a confirmation round, one hypothesis and one trial. N on record becomes 262 + 1 = **263**. A fail is reported as failed and not re-tuned here.

## Why

The ATR-VWAP rule (B0, `docs/ATR_30M_VWAP_RESULTS_2026-12-06.md`) picked direction well in 2019–22. Measured from entry to 15:15 with no stops, the signed move was +10.8 bps, t 4.06, but only +1.2 bps (t 0.73) in 2023–26. That is too weak to trade alone. A filter only has to sort the trades another strategy already takes, so a small edge might still help.

ORB 18 is our other intraday index-options rule. Its verdict-run trades are in the Lab (`research/lab/trades/orb_18.csv`, 2,279 trades, 2021-06 .. 2026-09) and include trades of both 18 and the 18b gate's precursor rules. ORB fails on its own (calibrated convention, PF 0.84/0.82).

## Data and timing (nothing from the future)

- **ORB trades:** the Lab file above, with stratified costs, 1 lot, modelled premiums, and P&L in rupees per lot.
- **ORB direction (call or put):** the file does not record it. It is recovered by rerunning ORB's own `core/orb_scalping/signal.py::simulate_day` on the verdict run's cached candles (`data_cache/orb_fix2_candles.pkl`), matched on index and entry timestamp. Trades that don't match are dropped and counted.
- **ORB enters early** (median 09:40), mostly before B0's first 30-minute checkpoint (09:45). The filter therefore uses the **ATR-VWAP state on the last completed 5-minute close before ORB's entry bar**. Everything else follows B0 as written: Wilder ATR(14) to D−1, Open ± 0.4 × ATR, gap filter 0.6 ATR, and session VWAP on the 5-minute bars weighted by front-month futures volume. Data: `data_cache/index_5m`, `data_cache/futvol_5m`.
- **Classes at ORB entry:**
  - **agree:** that close is beyond the band in ORB's direction, and beyond VWAP in the same direction.
  - **oppose:** the same condition in the other direction.
  - **neutral:** anything else, including gap days and days without an ATR.

## Hypothesis and pass bar (all must hold)

Rule: **trade ORB only when ATR-VWAP agrees.**

1. **2023-01-01 .. 2026-09-30:** mean net per trade (as % of the option premium paid) of **agree** trades > that of all other trades, with Welch t ≥ 2.0.
2. **2021-06 .. 2022-12:** the same difference is > 0. It is the same rule in a different period, with no t required.
3. **2023–26, agree trades only:** PF > 1.0 and Sharpe > 0.5 on rupee net. This is the regular `has_positive_edge` bar, with Sharpe annualised by the set's own frequency.
4. **At least 100 agree trades in 2023–26.**

**Reported, not graded:**
- class counts by year;
- the oppose class on its own;
- results per index;
- agree vs other on the whole file;
- the rupee totals, filtered and unfiltered.

## What a pass or a fail means

- **Pass:** the filter goes into the ORB 18b paper review as a **shadow tag**. It is recorded on each paper trade and judged at 18b's own gate, not applied to orders. Nothing goes live without that gate and the user's go-ahead.
- **Fail:** reported. ATR-VWAP is then kept only as the forward log (below), with no filter role.

## Forward log (the second item; it has no verdict of its own)

From the next session, the 20:15 IST evening brief:
- computes that day's B0 signal for NIFTY and BANKNIFTY (30-minute checkpoints, futures-volume VWAP);
- records the direction, signal time and entry → 15:15 signed move;
- appends them to a log on the VM, `~/.quantos/atr_vwap_forward.jsonl`.

The brief shows the day's read and the running count, mean signed bps and t.

The first look is at **60 logged signals**, about 3 months. The question then is whether the forward signed move is > 0 with t ≥ 2.0. Until then the log is reported as counts only, with no means. It is a read, never an order.
