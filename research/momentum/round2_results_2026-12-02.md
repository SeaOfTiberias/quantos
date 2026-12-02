# Momentum round 2: results (2026-12-02) - TUNED

Grid 9fd5d4b, committed before this code. Fixed: top 500, 12-1 / 252-day vol, 30 names, monthly.

## Realism cost on momentum_v1 (no crash protection, no buffer)

| Fill | In-sample | Check 2019-26 |
|---|---|---|
| Same month-end close (round 1) | CAGR +32.5%, vol 22.8%, Sharpe 1.36, max DD -26.0% | CAGR +33.6%, vol 24.4%, Sharpe 1.32, max DD -29.0% |
| Next session's open | CAGR +31.5%, vol 23.2%, Sharpe 1.31, max DD -25.9% | CAGR +33.2%, vol 24.1%, Sharpe 1.32, max DD -29.9% |
| Next open + upper-circuit skip | CAGR +31.6%, vol 23.1%, Sharpe 1.32, max DD -25.9% | CAGR +33.1%, vol 24.0%, Sharpe 1.33, max DD -29.9% |

## Grid (next open + circuit skip)

| Configuration | In-sample | Check 2019-26 | Avg exposure |
|---|---|---|---|
| none / no buffer | CAGR +31.6%, vol 23.1%, Sharpe 1.32, max DD -25.9% | CAGR +33.1%, vol 24.0%, Sharpe 1.33, max DD -29.9% | 100% |
| none / buffer 60 | CAGR +26.0%, vol 22.9%, Sharpe 1.13, max DD -23.5% | CAGR +26.3%, vol 23.7%, Sharpe 1.11, max DD -28.1% | 100% |
| trend half / no buffer | CAGR +28.4%, vol 19.7%, Sharpe 1.38, max DD -23.0% | CAGR +31.5%, vol 19.2%, Sharpe 1.54, max DD -18.2% | 85% |
| trend half / buffer 60 | CAGR +23.4%, vol 19.3%, Sharpe 1.20, max DD -23.5% | CAGR +25.3%, vol 18.6%, Sharpe 1.32, max DD -19.9% | 85% |
| vol target / no buffer | CAGR +29.9%, vol 20.1%, Sharpe 1.41, max DD -20.6% | CAGR +25.5%, vol 21.3%, Sharpe 1.19, max DD -28.0% | 88% |
| vol target / buffer 60 | CAGR +23.5%, vol 20.6%, Sharpe 1.14, max DD -22.7% | CAGR +19.7%, vol 21.1%, Sharpe 0.97, max DD -26.8% | 88% |
| bear half / no buffer | CAGR +30.7%, vol 20.4%, Sharpe 1.42, max DD -23.0% | CAGR +26.0%, vol 22.4%, Sharpe 1.16, max DD -29.9% | 89% |
| bear half / buffer 60 | CAGR +25.4%, vol 20.1%, Sharpe 1.24, max DD -23.5% | CAGR +20.2%, vol 22.1%, Sharpe 0.95, max DD -28.1% | 89% |

## Pick: bear half / no buffer

- In-sample: CAGR +30.7%, vol 20.4%, Sharpe 1.42, max DD -23.0%; DSR (N = 152) 0.880
- Check 2019-26: CAGR +26.0%, vol 22.4%, Sharpe 1.16, max DD -29.9%
- Head to head 2020-11..2026-10: ours CAGR +32.5%, vol 21.6%, Sharpe 1.42, max DD -29.9%; Momentum 30 index CAGR +15.5%, vol 18.6%, Sharpe 0.87, max DD -29.0%; difference +1.21%/month (t +2.49)
- Beats v1 (same realism) on Sharpe AND drawdown in both periods: **NO -> v1 stays**

| Year | Pick | v1 (next open) | Momentum 30 |
|---|---|---|---|
| 2019 | +0.4% | +2.0% | - |
| 2020 | +28.7% | +63.5% | - |
| 2021 | +81.2% | +81.2% | +52.1% |
| 2022 | +7.6% | +8.7% | -6.4% |
| 2023 | +66.5% | +72.3% | +40.7% |
| 2024 | +30.6% | +30.6% | +20.0% |
| 2025 | +1.7% | +2.6% | -5.1% |
| 2026 | +9.5% | +23.8% | -8.3% |
