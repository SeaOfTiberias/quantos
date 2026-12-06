# ATR-30m-VWAP-v2, NIFTY and BANKNIFTY futures: tuning round 4 (pre-registration, DRAFT 2026-12-06)

**Asked by the user 2026-12-06:** test the ATR-30m-VWAP-v2 intraday breakout on NIFTY and BANKNIFTY front-month futures under the repo's rules, "not to fail but to find ways to improve". TradingView exports for both indices were attached.

**Status:** DRAFT, for the user's sign-off. Nothing has been run on our data. Trading stays paused (momentum v1 is the only exception); nothing here leads to orders.

**On record:** intraday direction rules have all failed here: ORB 18 (calibrated decay convention), the 10:10 breakout (15), the trend-day filter (21), EMT VWAP (PF 0.77), and the with-trend level plan (−0.179 R, 2026-12-01). 18b is still accruing on paper. This rule must beat those odds and a time-matched placebo.

## What the TradingView exports already show

Read on 2026-12-06, before this document (`research/atr_vwap/tv_export_check_2026-12-06.txt`, script `tv_export_check.py`):

1. **Gross edge, in bps of the index per trade:**
   - NIFTY: +4.4 bps over 732 trades (2021-07 .. 2026-12).
   - BANKNIFTY: +5.1 bps over 956 trades (2020-01 .. 2026-12).
   - Break-even is about 5 bps a round trip for both.
2. **2026 costs are larger than the edge.** Futures charges at 2026 rates are about **5.9 bps** a round trip (`core/pairs/costs.py`: STT 0.05% on the sell side, plus exchange, SEBI, stamp, GST and brokerage). Slippage comes on top. Before October 2024 the charges were about 2.2 bps.
3. **The BANKNIFTY run is sized at 75 lots.** Each trade is 2,250 units, not one lot, so its "+8,399%" is a sizing artifact. The commission is a flat Rs 80 per trade.
4. **NIFTY held 31 trades overnight** (Aug–Nov 2026), so the 15:15 exit failed there. Those 31 trades are 22% of all NIFTY points. BANKNIFTY held one overnight, 2025-10-21 to 10-23 (Muhurat).
5. **The run was on 30-minute bars, not 5-minute bars.** Entries are stamped 09:15, 09:45 … 14:15, and durations count 30-minute bars. Each entry fills at the close of the signal bar, with no slippage.
6. **The win rate on EOD-flat exits (84%) is a selection effect, not evidence of trend days.** A trade reaches 15:15 only if it never closed back across VWAP and never hit its stop. All the profit sits in that bucket by construction.

**Consequence:** every year 2020–2026 has been read, at least in aggregate. There is **no clean historical holdout**, so the 2024–2026 "held-out confirmation" proposed with the request is not one. Under CLAUDE.md, the holdout is **forward paper from the day the configuration is frozen**.

## Why a tuning round

The user asked to improve the rule. The base rule as exported is net negative at today's costs. Improvement has to come from a **larger gross edge per trade**: fewer, longer, wider trades rather than more of the same.

That makes this a tuning round:
- the grid below is committed before any number;
- every configuration counts as a trial;
- the pick is made on in-sample years only;
- the result stays "tuned" until forward paper passes.

## Data

- **Price:** 5-minute NIFTY 50 and NIFTY BANK **index** bars from Fyers, `data_cache/index_5m/`, 2019-01-01 .. 2026-11-30. Daily bars are aggregated from them. Sessions with fewer than 60 bars (Muhurat, half days) are dropped, so nothing is held overnight.
- **Volume for VWAP:** the index has none. VWAP is weighted by the **continuous front-month future's 5-minute volume** (Fyers `cont_flag=1`), matched on timestamp, as in EMT (`docs/EMT_VWAP_METHODOLOGY.md`).
  - EMT fetched only one year. How far back Fyers serves continuous futures volume is **unknown**. The data check measures it first.
  - If coverage starts after 2021, the window shrinks to the covered sessions, stated before any P&L.
  - A volume-free proxy (TWAP) is **not** substituted without the user's OK.
- **P&L** is scored on the index as the futures proxy. Intraday basis drift is ignored, and this is stated in the results.

## Base rule B0 (the user's rules, as written)

- **ATR:** Wilder ATR(14) of the daily bars to D−1 (TradingView's `ta.atr`).
- **Bands:**
  - Open = the 09:15 open;
  - Upper = Open + k × ATR;
  - Lower = Open − k × ATR;
  - k = 0.4.
- **Gap filter:** skip D if |Open − previous close| > 0.6 × ATR.
- **VWAP:** session VWAP from 09:15, typical price (H+L+C)/3, futures volume.
- **Checkpoints:** the closes of the 5-minute bars ending at 09:45, 10:15 … 14:45.
- **Signal:**
  - long if close > Upper and close > VWAP;
  - short if close < Lower and close < VWAP;
  - one entry per session.
- **Entry:** the open of the next 5-minute bar.
- **Hard stop:** entry ∓ 0.25 × ATR, filled at the stop price; a bar that opens through the stop fills at its open. The stop is checked before the VWAP rule.
- **VWAP exit:** a 5-minute close back across VWAP exits at the next bar's open.
- **EOD:** exit at the 15:15 bar's open.

## Costs (verdict)

**2026 rates on every trade:** charges from `core/pairs/costs.py` at 2026-04-01, one lot at the lot size of the day.

Slippage per trade:
- 1 bp at entry;
- 1 bp on VWAP or EOD exits;
- 2 bps on stop exits.

That is about 8 bps a round trip in total. Each trade is also reported at its own historical rates, but those are not scored.

## Grid (24 configurations, both indices pooled under one configuration)

| Dimension | Values | Why |
|---|---|---|
| Band k | 0.4, 0.6, 0.8 | a wider breakout takes fewer, stronger days |
| Exits | (a) 0.25 ATR stop + VWAP exit; (b) 0.5 ATR stop + VWAP exit; (c) 0.25 ATR stop, no VWAP exit; (d) 0.5 ATR stop, no VWAP exit | the VWAP exit cuts trades early; a wider stop or no VWAP exit lets the trend days pay for more |
| Last checkpoint | 14:45, 12:45 | late entries have little day left to earn more than the cost |

Fixed throughout:
- the gap filter at 0.6 ATR;
- ATR(14);
- the 15:15 exit;
- one entry per session.

B0 is (k 0.4, exits a, 14:45).

**Trials for the deflated Sharpe:** 109 on record (`docs/TUNING_ROUNDS_2026-12-02.md`) + 24 = **133**. TradingView variants tried before "v2" are trials too: the user is asked for that count (open question 1), and N is raised by it.

## Split and pick

- **In-sample:** sessions before 2024-01-01, from the first session with futures volume.
- **Pick:** the highest in-sample monthly t of net bps per trade (both indices pooled), among configurations with at least 150 in-sample trades.
- **Seen period:** 2024-01-01 .. 2026-11-30. TradingView covered it, so it is not a holdout. It is computed **only** for the chosen configuration, and that configuration must be > 0 there.

## To go to forward paper (all must hold for the chosen configuration)

In-sample:
1. Mean net bps per trade > 0, with monthly t ≥ 2.5 (months with ≥ 3 trades).
2. Mean > 0 for NIFTY and for BANKNIFTY separately.
3. Mean > 0 at 2× costs.
4. Mean > 0 in both in-sample halves (split at the middle session, fixed by the data check).
5. Above the 95th percentile of the **time-matched placebo**:
   - each real trade is replaced by a random direction entered at the same timestamp;
   - the stop, VWAP rule and 15:15 exit are the same;
   - 200 seeds, seed 20261206.
6. Deflated Sharpe > 0.95 on in-sample monthly means, at N = 133 or higher.

Seen period:

7. Mean net > 0 in 2024–2026.

## Reported, not scored

- Every configuration's in-sample mean, t and trade count; the full grid is shown.
- For the chosen configuration and for B0:
  - by index, year, side, entry checkpoint and exit reason;
  - net at historical rates;
  - rupees per lot at the lot sizes of the day.
- **Replication check:** B0 on 30-minute bars with fills at the signal close, compared with the TradingView trade lists (share of matching entry days and directions). This tests our engine, not the rule.

## Before the run

1. Data check: futures-volume coverage by year, sessions kept and dropped, signal counts per checkpoint. No P&L.
2. Five worked days per index: bands, VWAP, the trigger bar, entry, stop and exit.
3. Then one run. Results go to `docs/ATR_30M_VWAP_RESULTS_<date>.md`, committed before they are reported, with an entry in `research/lab/strategies.json`.

## What a pass or a fail means

- **Pass:** forward paper, 1 lot per index, in the ledger (who=system, paper), with a 15:15 hard flat. It is reviewed after 60 closed trades, which is about 3–4 months at 2026 frequencies. Real money needs that review and the user's go-ahead.
- **Fail:** reported as failed, with no re-tune in this round.

**Instrument:** futures stay primary. The ITM option variant is deferred until a pass, because 2026 option STT (0.15% of premium on the sale) makes it no cheaper per unit of delta.

## Open questions for the user (answer before sign-off)

1. How many variants were tried in TradingView before v2 (bands, stops, timeframes)? Each is a trial.
2. Should the grid run on 5-minute checkpoints (the rules as written) or 30-minute bars (what the export ran)? The draft uses 5-minute bars, with 30-minute bars as the replication check only.
3. Is the grid above acceptable? Dimensions can be dropped, but nothing can be added after any number has been seen.
