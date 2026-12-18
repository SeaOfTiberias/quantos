# Intraday funnel, step 1 data check (no P&L)

Window 2019-03-01 .. 2026-12-17: 1932 sessions. Rule: core/ops/intraday_watch.py as deployed. Run 2026-12-18 16:40, 1757s.

- Vectorised pool vs the live `pool_row`: **0 mismatches in 400 random samples**.
- Pool stock-days replayed: 24416; skipped for no 5-minute bars on D: 760; no volume baseline: 0.

## F&O members with 5-minute bars (sampled every 20th session)

| Year | Members sampled | With bars | % |
|---|---|---|---|
| 2019 | 1875 | 1732 | 92.4 |
| 2020 | 1683 | 1618 | 96.1 |
| 2021 | 2142 | 2076 | 96.9 |
| 2022 | 2355 | 2273 | 96.5 |
| 2023 | 2243 | 2188 | 97.5 |
| 2024 | 2398 | 2348 | 97.9 |
| 2025 | 2594 | 2573 | 99.2 |
| 2026 | 2531 | 2522 | 99.6 |

## Pool size per session

mean 12.6, median 15, sessions with 0: 1, at the cap of 15: 1099

## Armed stock-days and triggers by year and side

| Year | Long armed | Long triggers | Short armed | Short triggers |
|---|---|---|---|---|
| 2019 | 481 | 291 | 362 | 206 |
| 2020 | 828 | 478 | 289 | 181 |
| 2021 | 916 | 552 | 213 | 116 |
| 2022 | 833 | 483 | 486 | 362 |
| 2023 | 1087 | 686 | 328 | 180 |
| 2024 | 870 | 566 | 353 | 173 |
| 2025 | 813 | 592 | 448 | 277 |
| 2026 | 759 | 547 | 522 | 348 |

Total triggers: 6038 (long 4195, short 1843); second triggers of a day: 2080; distinct stocks: 296.
Discovery (to 2024-12-31): 4274; holdout (2025-01-01 on): 1764 (counts only: no outcome looked at).

## Breeze requests for the real trades

- Unique (stock, day, expiry, strike, right) requests for the real trades: **14927**, mean 3.5 strikes a trade (long leg + short-leg candidates within 1.5 ATR).
- At ~25 requests a minute: **10.0 hours**; the timing placebo adds the same days' other strikes (estimated at most ~+50%: 14.9 hours in all).
- Triggers with no D-1 bhavcopy: 0; whose latest local bhavcopy is > 5 days before D (local archive ends 20261127; refresh before step 3): 39; with no monthly expiry >= D+3: 16.
- Lot size in the bhavcopy (new format, from 2024-07): 2490 triggers; not printed (old format): 3532. The old-format years need another lot-size source before step 3 (the R cap is in rupees).

## Coverage gap (read after the run)

Of 350 F&O names since 2019-03, **74 have no 5-minute bars in the M5 store**.
- **Renames, about 20:** the store keeps the current symbol (CADILAHC is now ZYDUSLIFE, MOTHERSUMI MOTHERSON, TATAGLOBAL TATACONSUM, ZOMATO ETERNAL, SRTRANSFIN SHRIRAMFIN, L&TFH LTF, INFRATEL INDUSTOWER and so on). They can be joined through `data_cache/nse_symbolchange.csv`.
- **Still trading but outside the M5 universe: 36.** Examples: ABBOTINDIA, ACC, BERGEPAINT, IGL, MGL, JUSTDIAL, RAMCOCEM, SYNGENE. Their 5-minute history can be fetched from Fyers with `scripts/fetch_m5.py`.
- **Gone, about 18:** merged, delisted or suspended (HDFC, MINDTREE, ALBK, ORIENTBANK, SYNDIBANK, DHFL, HEXAWARE, BHARATFIN, IDFC, RELCAPITAL and others). Fyers does not serve expired symbols. This is the survivorship limit. Its likely effect is to flatter the longs and hurt the shorts, since stocks that later failed are missing.

Of the pool stock-days, **2,469 (9%) were skipped for missing 5-minute bars**, almost all in 2019–2024.

## Before step 3

1. Join the renames to their current M5 symbols.
2. Fetch 5-minute history for the 36 names that still trade.
3. Re-run this check. The aim is coverage above 90% in every year; what remains missing is reported as survivorship.
4. Refresh the local F&O bhavcopy archive past 2026-11-27 (39 triggers).
5. Old-format lot sizes come from the GCD of open interest (prereg, fixed before any run).
6. Breeze fetch: about 13,700 requests for the real trades, about 9 hours at 25 a minute, and up to about 14 hours with the timing placebo. Run it overnight on the VM, resumable.

## Re-run 2026-12-18 16:40 (the version above)

- Renames were joined through the symbol-change list.
- 37 of 38 still-trading names were backfilled from 2019-01. Fyers now refuses 5-minute ranges from 2017. RELINFRA is refused as an invalid symbol.
- **Coverage is now 92.4–99.6% in every year,** so the 90% aim is met.
- **Triggers rose to 6,038:** 4,195 long and 1,843 short; 4,274 in discovery and 1,764 in the holdout.
- **About 14,900 Breeze requests,** roughly 10 hours.
