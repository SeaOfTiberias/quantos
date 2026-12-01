# Intraday level plan, with-trend only, NIFTY and BANKNIFTY: pre-registration (signed off 2026-12-01)

**Asked by the user 2026-12-01:** a plan for NIFTY and BANKNIFTY every day, deployed after the first 30 minutes. The user's choices:
- daily plans go out on paper from now, alongside this test;
- **with-trend setups only**;
- the instrument is the ATM monthly option (Claude's recommendation, on 2026 costs).

**Status:** SIGNED OFF by the user 2026-12-01 ("go"). Data counts and worked days next, then one run.

**On record:** intraday direction rules are 4-for-4 dead in this repo (ORB candidates 18 / 18b-entry, the trend-day filter (21), the 10:10 breakout (15)). Pivot-based lanes failed in E4, and the CCI + monthly CPR rule failed. This rule must beat those odds and a level placebo.

## Data

- 5-minute NIFTY 50 and NIFTY BANK **index** bars from Fyers, 2019-01-01 .. 2026-11-30 (`scripts/fetch_index_5m.py`, `data_cache/index_5m/`).
- Daily OHLC are aggregated from the 5-minute bars. Sessions with fewer than 60 bars (Muhurat, half days) are dropped.
- Index bars stand in for the future and the option: see Costs.

## Each session D, at 09:45 IST

1. **Levels**, all from data before D:
   - prior day high and low (PDH, PDL);
   - prior day floor pivots P, BC, TC, R1, S1, R2, S2;
   - prior week's P, BC, TC;
   - prior month's P, BC, TC.
2. **Clusters:** levels are merged single-linkage when within 0.15% of each other. A cluster's band is [lowest, highest] of its members, and it counts only with ≥ 2 members.
3. **Trend:** the L1 map's daily structure for the index as of D−1 (`map_read(sym, as_of=D−1)`, the live map).
   - up: longs only; down: shorts only; anything else: no trade that day.
4. **ATR:** ATR(14) of the daily bars to D−1.
5. **Opening range (OR):** the high and low of 09:15–09:45. If OR high − OR low > 1.0 × ATR, no trade that day.

## The setup (long shown; the short mirrors it)

- **Candidates:** support clusters whose band top is below the 09:45 close.
- **Trigger:** from the 09:45 bar on, a 5-minute low trades into a candidate band (low ≤ band top), and then a **15-minute candle** (09:15-aligned) closes above that band's top.
- **Entry:** the open of the next 5-minute bar. No entry after 14:00.
- **Stop:** band bottom − 0.1 × ATR.
- **Target:** the bottom of the nearest resistance cluster above the entry.
- **Skip if:**
  - there's no such cluster within 3 ATR;
  - target − entry < 1.5 × (entry − stop);
  - in either case, the next trigger that day may still qualify.
- **Exit:** at the stop or target on a 5-minute bar's low or high (both inside one bar: the stop), else at the 15:15 bar's close.
- **Limit:** one trade per index per day.

R per trade = (exit − entry) / (entry − stop) for longs, mirrored for shorts.

## Costs (the ATM monthly option, in index points)

The P&L is scored on the index, then charged an option-equivalent cost per trade of **0.06% of the index level**:
- 0.04% for the option's two half-spreads at h = 0.744% of premium, STT 0.15% of premium on the sale, and charges, on an ATM premium of about 1% of the index, divided by delta 0.5;
- 0.02% for about 3 hours of time decay on that premium.

This is an approximation, stated because expired-option intraday prices aren't available. Reported at 2× costs too.

## Pass criteria (all must hold)

1. Mean net R > 0 with t ≥ 2.5 over all trades, both indices pooled. The t is on monthly means, months with ≥ 3 trades.
2. Mean net R > 0 for NIFTY and for BANKNIFTY separately.
3. Mean net R > 0 in both halves (split 2023-01-01).
4. Mean net R > 0 at 2× costs.
5. **Level placebo:**
   - every level shifted by the same random offset U(−0.5%, +0.5%) per index-day;
   - everything else identical;
   - 200 seeds (seed 20261201).

   The real mean net R must exceed the placebo's 95th percentile. If it doesn't, the levels carry nothing.

## Reported, not scored

- By year, by index, trades per month, win rate, mean win and loss R.
- Exits by reason; mean time in trade.
- Days skipped by reason: OR > ATR, neutral trend, no qualifying trigger.

## Before the run

Data counts (days, trend split, triggers per day), and 5 worked days shown to the user, with levels, clusters, trend, trigger bar, entry, stop, target and exit. Then one run, results committed before reporting.

## Daily paper plans (start now, independent of the result)

A 09:46 IST job computes the same levels, clusters, trend and setup from live data and sends each index's plan to Telegram and the dashboard:
- the trend;
- the candidate band(s) with entry trigger, stop, target and R:R;
- or "no trade today" and why.

A 5-minute paper monitor marks triggers and exits until 15:15 and logs each trade to the ledger (who=system, paper). Labelled **UNTESTED** until this test reports. No orders.

## What a pass means

A falsification round (criteria fixed before it runs), then the user decides on any real size. A fail is reported as failed and not re-tuned: no other cluster width, buffer, R:R, cutoff or confirmation timeframe.

## Amendment 1 (2026-12-01, after the data check and worked days, before any P&L; user: "adopt both and run")

Both come from the mechanics in `research/intraday/intraday_check_2026-12-01.txt` and `intraday_worked_2026-12-01.txt`; no profit or loss was computed before them.

1. **References, not levels.** A timeframe's P, BC and TC are one reference ("D CPR", "W CPR", "M CPR"); every other level (PDH, PDL, R1, S1, R2, S2) is its own reference.
   - A cluster counts only with **≥ 2 different references**.
   - Before this, a narrow pivot range made a "cluster" by itself (76 of 314 trades).
2. **Minimum stop distance.** Stop = the further of (band edge ∓ 0.1 ATR) and (entry ∓ 0.25 ATR).
   - Before this, a half-point band gave a 13-point NIFTY stop against about 6.5 points of option cost.
   - The R:R ≥ 1.5 check uses this stop.

Everything else is unchanged. Then one run.
