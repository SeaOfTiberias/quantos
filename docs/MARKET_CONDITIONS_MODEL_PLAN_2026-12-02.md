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
