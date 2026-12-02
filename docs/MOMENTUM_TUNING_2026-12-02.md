# Momentum: beat NIFTY 200 Momentum 30 (tuning round, grid committed 2026-12-02 before code)

## Why

The 17-year grid (`docs/CONDITIONS_GRID_LONG_2026-12-02.md`, cba22fc) found 12-1 momentum (top 20 of the top 500) is the one edge that held in every condition.

**Head to head with the NIFTY 200 Momentum 30 index (price index, TradingView), 2020-11 .. 2026-10:**

| | CAGR | Vol | Max DD |
|---|---|---|---|
| Ours, net of 0.45% round trip | +34.7% | 30.1% | -36.4% |
| Momentum 30 index | +15.5% | 18.6% | -29.0% |
| NIFTY | +12.1% | 14.2% | -14.8% |

- Ours beats the index by +1.5% a month (t 2.1), in 57% of months.
- The goal now is the version that beats it **best per unit of risk**, and to find out where our extra return comes from (smaller stocks or method).

## Grid (144 configurations, all counted as trials in the deflated Sharpe)

| Knob | Values |
|---|---|
| Universe | top 200, top 500 by 60-session median traded value (point-in-time) |
| Score | 12-1 return; 6-1 return; blend = mean of the cross-sectional z-scores of 12-1 and 6-1 |
| Volatility adjustment | none; score / 252-day realised volatility (the index's method) |
| Holdings | 10, 20, 30, equal weight |
| Buffer | none; keep a holding while its rank <= 2N |
| Rebalance | monthly; quarterly (Jan, Apr, Jul, Oct) |

## Engine

- Month-end close to month-end close on split- and bonus-adjusted prices.
- Ranks use data to the previous month-end.
- A stock that stops trading earns 0 after its last close.
- **Costs:** 0.225% for each name entering and each name leaving (0.45% round trip).

## Selection and check

- **Tune on 2011-02 .. 2018-12 only.** Pick the configuration with the best in-sample net Sharpe (monthly, annualised).
- **Report for the pick:**
  - deflated Sharpe with N = 144;
  - one run on 2019-01 .. 2026-10 (CAGR, vol, max drawdown, Sharpe);
  - the head-to-head against the Momentum 30 index on 2020-11 .. 2026-10.
- **Also reported:** the best top-200 configuration (the like-for-like comparison with the index), and the whole grid's in-sample ranks.

**Label:** 2019-2026 has been read for the baseline configuration, so the pick's results are **tuned**. The true holdout is forward paper from the day the rule is frozen. Candidate 11's paper run on the VM (since 2026-07-27) is the natural home for it.
