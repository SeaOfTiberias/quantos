# Momentum tuning round: results (2026-12-02) - TUNED

Grid committed 3040637 before this code. 144 configurations; picked on 2011-02..2018-12 net Sharpe; net of 0.225% per name entering and leaving; month-end close to close.

## Pick (best in-sample Sharpe): top500 / 12-1 vol-adj / N30 / no buffer / monthly

- In-sample 2011-02..2018-12: CAGR +32.5%, vol 22.8%, Sharpe 1.36, max DD -26.0%; avg names changed per month 19.2
- Deflated Sharpe (N = 144): 0.852
- Check 2019-01..2026-10: CAGR +33.6%, vol 24.4%, Sharpe 1.32, max DD -29.0%
- Head to head 2020-11..2026-10: ours CAGR +37.7%, vol 23.3%, Sharpe 1.50, max DD -29.0%
  - Momentum 30 index: CAGR +15.5%, vol 18.6%, Sharpe 0.87, max DD -29.0%
  - NIFTY: CAGR +12.1%, vol 14.2%, Sharpe 0.87, max DD -14.8%
  - ours minus index: +1.57% a month (t +3.35), ahead in 64% of months

| Year | Ours | Momentum 30 | NIFTY |
|---|---|---|---|
| 2019 | +5.1% | - | +12.0% |
| 2020 | +61.5% | - | +14.9% |
| 2021 | +84.8% | +52.1% | +24.1% |
| 2022 | +7.8% | -6.4% | +4.3% |
| 2023 | +71.8% | +40.7% | +20.0% |
| 2024 | +34.5% | +20.0% | +8.8% |
| 2025 | +1.1% | -5.1% | +10.5% |
| 2026 | +22.2% | -8.3% | -11.8% |

## Best top-200 (like-for-like with the index): top200 / 12-1 vol-adj / N10 / no buffer / monthly

- In-sample 2011-02..2018-12: CAGR +27.0%, vol 22.1%, Sharpe 1.20, max DD -22.6%; avg names changed per month 7.5
- Deflated Sharpe (N = 144): 0.756
- Check 2019-01..2026-10: CAGR +32.3%, vol 26.6%, Sharpe 1.20, max DD -37.5%
- Head to head 2020-11..2026-10: ours CAGR +34.1%, vol 27.2%, Sharpe 1.22, max DD -37.5%
  - Momentum 30 index: CAGR +15.5%, vol 18.6%, Sharpe 0.87, max DD -29.0%
  - NIFTY: CAGR +12.1%, vol 14.2%, Sharpe 0.87, max DD -14.8%
  - ours minus index: +1.42% a month (t +2.54), ahead in 61% of months

| Year | Ours | Momentum 30 | NIFTY |
|---|---|---|---|
| 2019 | +17.8% | - | +12.0% |
| 2020 | +43.4% | - | +14.9% |
| 2021 | +109.0% | +52.1% | +24.1% |
| 2022 | +17.0% | -6.4% | +4.3% |
| 2023 | +55.5% | +40.7% | +20.0% |
| 2024 | +10.2% | +20.0% | +8.8% |
| 2025 | -4.5% | -5.1% | +10.5% |
| 2026 | +32.6% | -8.3% | -11.8% |

## Baseline (top500 / 12-1 / N20 / monthly): top500 / 12-1 / N20 / no buffer / monthly

- In-sample 2011-02..2018-12: CAGR +27.2%, vol 30.5%, Sharpe 0.95, max DD -31.6%; avg names changed per month 12.3
- Deflated Sharpe (N = 144): 0.512
- Check 2019-01..2026-10: CAGR +36.9%, vol 31.1%, Sharpe 1.18, max DD -32.3%
- Head to head 2020-11..2026-10: ours CAGR +42.1%, vol 29.9%, Sharpe 1.34, max DD -32.3%
  - Momentum 30 index: CAGR +15.5%, vol 18.6%, Sharpe 0.87, max DD -29.0%
  - NIFTY: CAGR +12.1%, vol 14.2%, Sharpe 0.87, max DD -14.8%
  - ours minus index: +1.98% a month (t +2.78), ahead in 62% of months

| Year | Ours | Momentum 30 | NIFTY |
|---|---|---|---|
| 2019 | -7.5% | - | +12.0% |
| 2020 | +97.3% | - | +14.9% |
| 2021 | +66.1% | +52.1% | +24.1% |
| 2022 | +3.5% | -6.4% | +4.3% |
| 2023 | +86.7% | +40.7% | +20.0% |
| 2024 | +41.6% | +20.0% | +8.8% |
| 2025 | -1.6% | -5.1% | +10.5% |
| 2026 | +43.8% | -8.3% | -11.8% |

## Whole grid, in-sample net Sharpe (top 25)

| # | Configuration | Sharpe | CAGR | Max DD | Names changed/mo |
|---|---|---|---|---|---|
| 1 | top500 / 12-1 vol-adj / N30 / no buffer / monthly | 1.36 | +32.5% | -26.0% | 19.2 |
| 2 | top500 / 12-1 vol-adj / N20 / buffer / monthly | 1.31 | +31.4% | -24.1% | 7.8 |
| 3 | top500 / 12-1 vol-adj / N20 / no buffer / monthly | 1.31 | +31.8% | -27.6% | 14.4 |
| 4 | top500 / 6-1 vol-adj / N10 / no buffer / monthly | 1.27 | +38.2% | -30.0% | 11.4 |
| 5 | top200 / 12-1 vol-adj / N10 / no buffer / monthly | 1.20 | +27.0% | -22.6% | 7.5 |
| 6 | top500 / 12-1 vol-adj / N30 / buffer / monthly | 1.20 | +27.3% | -22.8% | 10.6 |
| 7 | top500 / 12-1 vol-adj / N30 / no buffer / quarterly | 1.18 | +26.1% | -27.0% | 10.9 |
| 8 | top500 / 12-1 vol-adj / N10 / no buffer / monthly | 1.15 | +29.5% | -36.3% | 8.3 |
| 9 | top200 / 12-1 vol-adj / N20 / buffer / monthly | 1.15 | +22.7% | -20.8% | 6.6 |
| 10 | top500 / 12-1 vol-adj / N20 / no buffer / quarterly | 1.14 | +25.2% | -27.5% | 7.9 |
| 11 | top500 / 6-1 vol-adj / N20 / no buffer / monthly | 1.13 | +29.1% | -25.2% | 20.3 |
| 12 | top500 / 6-1 vol-adj / N10 / buffer / monthly | 1.12 | +31.9% | -22.5% | 8.8 |
| 13 | top500 / 12-1 vol-adj / N20 / buffer / quarterly | 1.11 | +24.5% | -24.9% | 6.1 |
| 14 | top500 / blend vol-adj / N30 / no buffer / monthly | 1.09 | +26.3% | -28.4% | 23.2 |
| 15 | top500 / 6-1 vol-adj / N20 / buffer / monthly | 1.09 | +27.6% | -23.3% | 14.4 |
| 16 | top500 / 6-1 vol-adj / N30 / no buffer / monthly | 1.08 | +25.6% | -24.7% | 28.5 |
| 17 | top500 / 12-1 / N10 / buffer / monthly | 1.07 | +32.1% | -35.9% | 4.5 |
| 18 | top200 / 12-1 vol-adj / N10 / buffer / monthly | 1.05 | +22.0% | -24.1% | 4.2 |
| 19 | top500 / blend vol-adj / N20 / buffer / monthly | 1.04 | +26.1% | -26.4% | 10.7 |
| 20 | top500 / 12-1 / N10 / buffer / quarterly | 1.03 | +28.2% | -33.9% | 3.2 |
| 21 | top500 / 12-1 vol-adj / N30 / buffer / quarterly | 1.03 | +21.5% | -24.7% | 8.4 |
| 22 | top500 / 12-1 / N20 / buffer / monthly | 1.02 | +27.2% | -29.1% | 7.3 |
| 23 | top500 / 6-1 vol-adj / N30 / buffer / quarterly | 1.02 | +23.7% | -23.5% | 13.1 |
| 24 | top500 / 12-1 vol-adj / N10 / buffer / monthly | 1.02 | +25.2% | -37.1% | 5.3 |
| 25 | top500 / blend vol-adj / N30 / buffer / monthly | 1.01 | +24.2% | -26.8% | 14.0 |

## What each knob does (mean in-sample Sharpe across the rest of the grid)

- universe: 200 0.63, 500 0.88
- score: 12-1 0.88, 6-1 0.68, blend 0.71
- vol-adjusted: False 0.61, True 0.90
- holdings: 10 0.76, 20 0.76, 30 0.75
- buffer: False 0.75, True 0.76
- rebalance: monthly 0.83, quarterly 0.69
