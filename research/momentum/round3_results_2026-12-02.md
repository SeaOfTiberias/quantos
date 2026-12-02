# Momentum round 3: results (2026-12-02) - TUNED

Grid 9c2e5e7, committed before this code. Fixed: top 500, 30 names, monthly, next open + circuit skip.
2019-26 was read in rounds 1-2: it can veto a pick, not choose one. Forward paper is the real test.

| Configuration | In-sample 2011-18 | 2019-26 (read before) | Months with < 30 names |
|---|---|---|---|
| v1 / none | CAGR +31.6%, vol 23.1%, Sharpe 1.32, max DD -25.9% | CAGR +33.1%, vol 24.0%, Sharpe 1.33, max DD -29.9% | 0 |
| v1 / trend half | CAGR +28.4%, vol 19.7%, Sharpe 1.38, max DD -23.0% | CAGR +31.5%, vol 19.2%, Sharpe 1.54, max DD -18.2% | 0 |
| residual / none | CAGR +12.3%, vol 22.0%, Sharpe 0.64, max DD -33.6% | CAGR +26.7%, vol 22.9%, Sharpe 1.16, max DD -28.6% | 23 |
| residual / trend half | CAGR +10.9%, vol 19.6%, Sharpe 0.63, max DD -32.2% | CAGR +26.0%, vol 18.2%, Sharpe 1.37, max DD -17.4% | 23 |
| 52w high / none | CAGR +16.0%, vol 17.9%, Sharpe 0.92, max DD -17.7% | CAGR +15.5%, vol 19.9%, Sharpe 0.83, max DD -27.4% | 0 |
| 52w high / trend half | CAGR +14.4%, vol 15.3%, Sharpe 0.96, max DD -20.4% | CAGR +15.6%, vol 15.5%, Sharpe 1.02, max DD -17.4% | 0 |
| v1 + 52w / none | CAGR +26.4%, vol 20.9%, Sharpe 1.24, max DD -26.2% | CAGR +28.0%, vol 22.9%, Sharpe 1.21, max DD -30.6% | 0 |
| v1 + 52w / trend half | CAGR +24.9%, vol 18.0%, Sharpe 1.33, max DD -24.3% | CAGR +27.5%, vol 17.9%, Sharpe 1.46, max DD -18.1% | 0 |
| residual + 52w / none | CAGR +17.0%, vol 20.2%, Sharpe 0.88, max DD -25.8% | CAGR +26.6%, vol 22.8%, Sharpe 1.16, max DD -29.6% | 23 |
| residual + 52w / trend half | CAGR +15.6%, vol 18.1%, Sharpe 0.90, max DD -21.0% | CAGR +25.5%, vol 17.9%, Sharpe 1.37, max DD -17.9% | 23 |

## Pick: v1 / trend half (baseline: v1 / trend half)

- In-sample: CAGR +28.4%, vol 19.7%, Sharpe 1.38, max DD -23.0%; DSR (N = 162) 0.853
- v1 same overlay, in-sample: CAGR +28.4%, vol 19.7%, Sharpe 1.38, max DD -23.0%
- 2019-26: pick CAGR +31.5%, vol 19.2%, Sharpe 1.54, max DD -18.2%; v1 CAGR +31.5%, vol 19.2%, Sharpe 1.54, max DD -18.2%
- (a) in-sample Sharpe >= v1 + 0.05: **NO**
- (b) in-sample worst fall no deeper than v1: **yes**
- (c) 2019-26 Sharpe >= v1 - 0.10 (veto): **yes**

**Verdict: FAIL -> v1 and trend half stay**

| Year | Pick | v1 (same overlay) |
|---|---|---|
| 2011 | +4.9% | +4.9% |
| 2012 | +45.1% | +45.1% |
| 2013 | +18.6% | +18.6% |
| 2014 | +106.5% | +106.5% |
| 2015 | +24.1% | +24.1% |
| 2016 | -10.1% | -10.1% |
| 2017 | +98.0% | +98.0% |
| 2018 | -12.0% | -12.0% |
| 2019 | -1.1% | -1.1% |
| 2020 | +62.0% | +62.0% |
| 2021 | +81.2% | +81.2% |
| 2022 | +6.5% | +6.5% |
| 2023 | +64.0% | +64.0% |
| 2024 | +30.6% | +30.6% |
| 2025 | +14.0% | +14.0% |
| 2026 | +13.3% | +13.3% |
