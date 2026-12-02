# Market conditions model: plan (2026-12-02)

**Asked by the user 2026-12-02:**
- Stop testing strategies as if markets were all the same.
- Learn from history how conditions lead to what the market does next: FII flows returning, rates going up or down, valuations, the previous year's returns, geopolitics.
- Then run a **portfolio of strategies**, each one switched on in the conditions that suit it.

## The idea

We have 41+ strategies that failed when run in every market. Each one may still work in a particular condition: Darvas longs after a reset, short failed breakouts in a downtrend. To use that, three things are needed:
1. **Read the conditions with data known at the time.** Hindsight labels don't count.
2. **Forecast the next few months** from those conditions, with a model trained on the past and tested only on years it hasn't seen.
3. **Map the forecast to the strategies** whose results held up in that condition.

## Data (monthly, as far back as each series goes)

| Feature | Source | From |
|---|---|---|
| NIFTY level; returns over 1/3/6/12 months; drawdown from high; distance from the 10-month average | TradingView NSE:NIFTY | 1990 |
| NIFTY PE, PB, dividend yield | NSE (niftyindices.com) | 1999 |
| Earnings yield minus India 10Y yield | derived | 1999 |
| India 10Y and 2Y yields; slope | TradingView TVC:IN10Y / IN02Y | to check |
| Policy rate; direction of the last change; months since it | TradingView ECONOMICS:ININTR (2008 on), RBI before that | 2000 |
| FII and DII net equity flows: 1, 3 and 12 months, and sign changes ("FII returning") | NSDL (FPI), NSE (DII) | ~2000 / ~2007 |
| India VIX; realised NIFTY volatility before VIX existed | TradingView NSE:INDIAVIX | 2010 / 1990 |
| USDINR, Brent, US 10Y, DXY, S&P 500 trend | TradingView | to check |
| Breadth proxy: NIFTY 500 against NIFTY 50; our own top-500 breadth | TradingView NSE:CNX500; L1 store (2018 on) | ~2005 / 2018 |
| Events: elections, budgets, dated geopolitical shocks (war start, sanctions, oil spikes) | a dated list; each entry carries the date it was known | 2000 |

**Rule:** every feature is lagged to the date it was actually public. For example, FII monthly totals count only after month end, and PE only after the close.

## What the model predicts (each month-end, for the next 3 months)

1. NIFTY up or down.
2. A drawdown deeper than 8% inside the window (the risk-off flag).
3. Broad or narrow: NIFTY 500 against NIFTY 50. Breakouts need broad markets.
4. A regime label for the strategy book, chosen by the model's probabilities: reset/recovery, broad uptrend, stretched, downtrend.

## How it is trained and judged

- **Models:**
  - regularised logistic regression (readable: which conditions matter, and in which direction);
  - shallow gradient-boosted trees (catch interactions, such as high PE plus FIIs selling).
- **Walk-forward:** train on everything before year Y, predict year Y, then step forward, starting from 2008. Every year from 2008 to 2026 is predicted by a model that never saw it.
- **The bar is the base rate.** NIFTY rises in roughly 60-65% of 3-month windows. The model counts only if it beats "always up" on:
  - Brier score and AUC;
  - in money: a NIFTY switch (in when the model is positive, out or hedged when not) must beat buy-and-hold on return per unit of drawdown.
- **Episode check:** the results must hold when each crisis is left out in turn (2008, 2011, 2015-16, 2020, 2022).
- **Overlapping 3-month windows:** t-statistics use non-overlapping or Newey-West errors.
- **Expectation, stated now:** valuation and flows are known to predict multi-year returns well and 3-month returns weakly. Trend, flows and volatility help more with drawdown risk than with direction. A model that mainly avoids the big drawdowns would already be worth having.

## Geopolitics block (added 2026-12-02, from the user's research deck "War & global oil prices", project 4.1)

The deck traces one shock through three layers: energy, then the economy, then markets. That is the same chain the conditions model needs for India. India imports about 88% of its crude (PPAC, FY25, per the deck). So oil feeds the rupee and CPI with a 1-3 month lag, then RBI rates, then NIFTY's valuation and FII flows.

**Shared data (one events table and one cache serve both projects):**

| Feature | Source | Use in QuantOS |
|---|---|---|
| Geopolitical Risk Index (GPR), global and India; monthly from 1985, daily recent | Caldara & Iacoviello | Continuous conflict intensity; level, 3-month change, spike flag |
| Events table: Gulf War 1990, Iraq 2003, Libya 2011, Crimea 2014, Abqaiq 2019, Russia-Ukraine 2022, Red Sea 2023-24, Hormuz 2026; type = supply cut or risk only | deck; dates checked against UCDP/ACLED | "Shock active", months since, type |
| Brent and WTI daily from 1987; Henry Hub, TTF gas | EIA / FRED | Oil 1/3-month change, 30-day volatility, distance from 12-month average |
| Chokepoint ship counts (Hormuz, Suez, Bab el-Mandeb) | IMF PortWatch | Physical supply signal; short history, so a live monitor, not a training feature |
| India CPI, WPI fuel, Indian crude basket, rupee | MOSPI, OEA, PPAC, RBI DBIE | Pass-through; feeds the rates forecast |
| Gold, silver, USDINR | TradingView / yfinance | Risk-off confirmation |

**Two additions to the model:**
1. **A rates-direction forecast.** It predicts the RBI's next move (hike, hold or cut over the next 3-6 months) from the oil-to-CPI pass-through (the deck's lagged regression, CPI ~ oil(t-k)), the rupee and growth. Its output becomes a feature for the NIFTY model. This is the user's "interest rates going up or down" question.
2. **Event studies inside India for the strategy book.** On days 0 to +20 and 0 to +60 after each event: upstream oil (ONGC, Oil India) against the oil marketing companies (IOC, BPCL, HPCL), IndiGo and paint makers; also NIFTY, BANKNIFTY and gold. If the split repeats in every supply-cut event, it becomes a condition-specific F&O pair candidate (long upstream, short marketers/airlines), switched on only while a supply-cut shock is active.

**Honest limit:** about 8 events in 36 years. One event study per event is fine. But a rule that trades only during shocks rests on a handful of episodes, so it needs the leave-one-event-out check and forward paper before anyone trusts it. The continuous GPR index and oil features carry most of the weight in the monthly model. The events table labels the episodes.

## Then the strategy book

- Re-score each strategy that has trade-level results inside each **predicted** condition, never inside hindsight labels.
- A strategy is switched on in a condition only where its results hold there with enough trades, and they hold when episodes are left out.
- Forward paper: each Sunday Claude records the model's reading, Claude's own read (news and geopolitics) and the book it implies, before the week plays out. Over time, that record shows whether Claude's judgment adds anything beyond the model.

## Order of work

1. Data pull and the monthly feature table, with each feature's public date (`research/conditions/`).
2. Walk-forward models and the report against the base rate.
3. Strategy × predicted-condition grid.
4. The weekly reading goes into the evening brief and the ledger, as paper only.

No real orders, and nothing changes in the live jobs until the user decides.

## Step 1 done (2026-12-02): the monthly table

**Files:** `scripts/conditions_fetch.py` (raw data to `data_cache/conditions/raw`, not in git) and `scripts/conditions_build.py`, which writes `research/conditions/monthly_table.csv` and `coverage.md`.

**Coverage:** 336 month-ends, 1998-12 .. 2026-11.

| Data | From | Source / note |
|---|---|---|
| NIFTY | 2007-09 | Yahoo daily |
| NIFTY before 2007-09 | 1998-12 | Sensex returns spliced on |
| NIFTY monthly | 1990 | TradingView, used as a cross-check |
| India 10Y | 1998 | TradingView |
| Repo | 2008-07 | TradingView ECONOMICS:ININTR |
| FII equity flows, monthly | 2002 | NSDL |
| India VIX | 2008 | |
| NIFTY 500 | 2005 | |
| NIFTY PE/PB/DY | 2012-06 | NSE archive |
| Brent | 1987 | EIA monthly |
| GPR, global and India | 1985 | Caldara-Iacoviello; lagged one month |
| S&P 500, DXY, US 10Y, gold, USDINR | | Yahoo |
| Dated events | | Including India conflicts, and the 2026 shock dated by the GPR daily peak (2026-03-02) |
| Election months | | |

**Base rates, 3 months ahead:**
- NIFTY up: 61.9%.
- A drawdown of 8% or more inside the window: 30.6%.
- NIFTY 500 beats NIFTY: 52.0%.

**Gap:** PE before 2012 needs the niftyindices CSV. An automated session-cookie scrape was refused, so the user downloads it by hand. Until then PE and the earnings-yield gap are add-on features (2012 on), not in the main model.

## Step 2 rules (committed before any model code or result)

**Targets:**
- **dd8 (primary):** NIFTY falls 8% or more below the month-end close inside the next 3 months (daily closes).
- **up3:** NIFTY higher after 3 months.
- **broad3:** NIFTY 500 beats NIFTY over 3 months (2005-09 on).

**Features, main set (everything with history from 2004 or earlier):**
- NIFTY returns over 1/3/6/12 months, drawdown from the 12-month high, distance from the 10-month average, realised volatility over 1 and 3 months.
- India 10Y level and its 3- and 12-month changes.
- FII 1/3/12-month flows, scaled, and "FII returning".
- S&P 500 over 3 and 12 months, DXY over 3 months, USDINR over 3 months, gold over 3 months, US 10Y 3-month change.
- Brent: 1-, 3- and 12-month change, and its distance from the 12-month average.
- GPR global and India: z-score and 3-month change.
- Event flags (supply, risk, India), election within 3 months.

**Extended set (reported, not primary):** + VIX, VIX change, repo last direction, months since the repo change (2008 on).

**Models:**
- **Logistic:** standardised, L2, C = 0.1. Missing values take the train median plus a missing flag.
- **Gradient-boosted trees:** HistGradientBoosting, max_depth 2, learning_rate 0.05, 150 iterations, min_samples_leaf 20.
- **Their average:** the scored model.

**Walk-forward:**
- Test years 2008 .. 2026 (2026 up to the last month with a target).
- The model for year Y trains on months from 1999-12 whose 3-month target ends before Y starts (purged).
- Retrained every year.

**Baseline:** the training set's base rate.

**A target counts as "has skill" only if all of these hold:**
1. Pooled out-of-sample Brier skill score (1 − Brier/Brier_base) > 0, with the 95% block-bootstrap lower bound (12-month blocks, 2,000 draws) > 0.
2. The Brier skill score stays > 0 with each crisis window left out: 2008-01..2009-06, 2011, 2015-08..2016-02, 2020, 2022, 2026-02..2026-08.
3. AUC is reported alongside.

**Economic test (dd8):**
- At each month-end, hold NIFTY for the next month if P(dd8) < 0.35; otherwise hold cash at IN10Y/12.
- 0.1% per switch.
- Run 2008-01 .. 2026-11, against buy-and-hold.
- **Pass:** CAGR / |max drawdown| above buy-and-hold.

**Also reported:** logistic coefficients, permutation importance of the final model, and the current reading (2026-11).

A target that fails is reported as failed. Its use in the strategy book waits for forward data.

## Step 2 result (2026-12-02): NO SKILL on all three targets

Full output: `research/conditions/model_results_2026-12-02.md`. Walk-forward 2008-01 .. 2026-08, 224 test months.

| Target | Brier skill vs base rate | AUC | Verdict |
|---|---|---|---|
| dd8 (fall of 8% or more within 3 months) | -0.162 (CI -0.31 .. +0.07) | 0.42 | no skill |
| up3 (NIFTY higher in 3 months) | -0.345 (CI -0.51 .. -0.13) | 0.28 | worse than the base rate |
| broad3 (NIFTY 500 beats NIFTY) | -0.056 (CI -0.19 .. +0.08) | 0.54 | no skill |

- The extended features (VIX, repo) don't help.
- The dd8 switch made 4.0% CAGR with a -44.8% drawdown, against buy-and-hold's 8.3% and -47.3%: FAIL.

**Reading:**
- The models learned relationships from 1999-2007 that turned around later. The India 10Y level was their top input, and its link to forward returns weakened from -0.30 (1999-2007) to -0.04 (2017-26).
- The market itself changed. Drops of 8% or more within 3 months happened in 40% of months in 1999-2007 and 17% in 2017-26.
- Two design mistakes, owned: **level features that drift** (yield level, Brent level), and **too many features (33) for about 100-220 training months**. An AUC well below 0.5 is the signature of that: the models were confidently wrong, not just noisy.
- Not re-tuned in this round. Any next round is committed first.

## Round 2 rules (committed 2026-12-02, before any round-2 code or result)

**Kind of round: tuning.** Round 2 changes a failed model after its result was seen, and 2008-2026 have been read. So round-2 numbers are labelled **"tuned"**. The only real holdout is forward paper: the weekly recorded reading from the day the rules are frozen (step 4). Trials so far: round 1 = 2 feature sets x 3 targets = 6; round 2 = 1 feature set x 3 targets = 3; total 9.

### 2a. Small model (one fixed configuration, no grid)

Seven inputs, each a change, a ratio or a score against its own history, so none can drift the way the yield level did:

| Input | Why |
|---|---|
| `fii3`: 3-month FII equity flow / its trailing 36-month std | foreign money arriving or leaving |
| `in10y_chg3`: 3-month change in the India 10Y yield | rates rising or falling |
| `brent_r12`: 12-month log change in Brent | oil shock (India imports ~85% of its crude) |
| `nifty_vs_sma10`: NIFTY / its 10-month average - 1 | trend |
| `nifty_r12`: 12-month NIFTY log return | momentum, and the user's "after strong runs" idea |
| `rv3_z`: 63-day realised vol, z-score vs its trailing 60 months | calm or stressed, relative to recent normal |
| `gpr_ind_chg3`: 3-month log change in the India geopolitical risk index (lagged 1 month) | geopolitics rising or easing |

- **Model:** logistic regression only (C = 0.1, median impute + missing flags, standardised on the training set). No trees: 7 inputs on 100-220 months is a job for a linear model.
- **Targets, walk-forward, baseline, bootstrap, crisis leave-outs, skill bar and the dd8 switch test:** exactly as in the step 2 rules above.
- Also reported: the 7 coefficients (sign and size), and whether each sign matches the "why" column. A model with skill but backwards signs is reported as suspect.

### 2b. Strategy x conditions grid (no forecast needed)

Labels known at the month-end before each trade's entry month, from the monthly table:

| Label | "On" when |
|---|---|
| trend | `nifty_vs_sma10` > 0 |
| high vol | `rv3_z` > 0 |
| FII buying | `fii3` > 0 |
| rates rising | `in10y_chg3` > 0 |
| geopolitics rising | `gpr_ind_chg3` > 0 |

5 labels x on/off = **10 cells per strategy**.

**Strategies:** every Lab strategy with a saved trade file (`research/lab/trades/`): e3_overnight, orb_18, breakout_1010, darvas_box_width, darvas_trailing, s7_3_darvas, ml_factor. A file with fewer than 24 trade months is reported but not judged.

**Method:**
- Each trade's net result is scaled to its strategy: % of notional where price x qty is known; bps for e3; the file's own % for s7_3.
- Trades are averaged per calendar month (trades in one month are not independent).
- For each cell, compare the cell's months with the other months: difference in mean, Welch t on months.

**A cell is a "condition edge" only if all of these hold:**
1. The cell's mean monthly net is > 0.
2. Cell minus the rest has Welch t >= 2.0.
3. Splitting the strategy's months at its median date, the cell's mean is > 0 in both halves.

**Multiple testing:** with K judged strategies there are 10K cells. The report states how many cells would pass condition 2 by chance (about 2.5% of them) next to the number that passed. Any edge found is "tuned". It goes to the strategy book only as forward paper, never to capital without the user's go-ahead.

## Round 2 result (2026-12-02, TUNED): FAIL

Full output: `research/conditions/round2_results_2026-12-02.md` (`scripts/conditions_round2.py`).

**2a. Small model: no skill on any target.**

| Target | Brier skill (CI) | AUC | Round 1 |
|---|---|---|---|
| dd8 | -0.070 (-0.16 .. +0.10) | 0.42 | -0.162, 0.42 |
| up3 | -0.132 (-0.26 .. +0.05) | 0.41 | -0.345, 0.28 |
| broad3 | +0.037 (-0.07 .. +0.16) | 0.60 | -0.056, 0.54 |

- Less wrong than round 1, still worse than the base rate for dd8 and up3. broad3 is positive in every crisis leave-out but its CI spans 0: fails the bar.
- dd8 switch: 5.3% CAGR, -47.3% max drawdown, against buy-and-hold 8.3% and -47.3%: FAIL. It missed 2008: mean P 10% in a year with an 83% event rate.
- **Signs:** FII flow and rate change come out backwards for both dd8 and up3. More FII buying went with *more* later drops. That is consistent with FIIs buying late into rallies, but it is not the lever the "why" column assumed.

**2b. Strategy x conditions grid: chance-level.**
- 60 judged cells over 6 strategies (ml_factor has 13 months, so it isn't judged). 3 cells reached t >= 2; about 1.5 would by chance.
- Only one cell passes all three rules: **darvas_trailing in high vol**. It shows +0.73% a trade against -0.99% in the other months, but on just 10 months in 2023-12..2026-09.
- The intraday Darvas (s7_3) shows the opposite: high vol is its worst state (t -3.5).
- ORB 18 is also worst in high vol (t -2.6, still negative in calm months).
- **Verdict:** no condition edge worth paper. The trade histories are 3-7 years, far too short to split by condition.

**What this round says:**
- Neither forecasting the index from macro conditions nor picking strategies by condition works on what we have.
- A conditions-based book needs strategies with long trade histories (15+ years of daily data) before the grid can say anything. The saved Lab trades are too short.
