# Intraday funnel, step 1 data check (no P&L)

Window 2019-03-01 .. 2026-12-17: 1932 sessions. Rule: core/ops/intraday_watch.py as deployed. Run 2026-12-18 13:48, 1417s.

- Vectorised pool vs the live `pool_row`: **0 mismatches in 400 random samples**.
- Pool stock-days replayed: 23915; skipped for no 5-minute bars on D: 2469; no volume baseline: 0.

## F&O members with 5-minute bars (sampled every 20th session)

| Year | Members sampled | With bars | % |
|---|---|---|---|
| 2019 | 1875 | 1413 | 75.4 |
| 2020 | 1683 | 1352 | 80.3 |
| 2021 | 2142 | 1745 | 81.5 |
| 2022 | 2355 | 1894 | 80.4 |
| 2023 | 2243 | 1867 | 83.2 |
| 2024 | 2398 | 2039 | 85.0 |
| 2025 | 2594 | 2419 | 93.3 |
| 2026 | 2531 | 2508 | 99.1 |

## Pool size per session

mean 12.4, median 15, sessions with 0: 1, at the cap of 15: 1036

## Armed stock-days and triggers by year and side

| Year | Long armed | Long triggers | Short armed | Short triggers |
|---|---|---|---|---|
| 2019 | 389 | 255 | 300 | 175 |
| 2020 | 717 | 427 | 256 | 163 |
| 2021 | 828 | 513 | 180 | 101 |
| 2022 | 706 | 411 | 384 | 292 |
| 2023 | 965 | 614 | 294 | 167 |
| 2024 | 775 | 515 | 312 | 159 |
| 2025 | 785 | 580 | 414 | 256 |
| 2026 | 759 | 549 | 516 | 346 |

Total triggers: 5523 (long 3864, short 1659); second triggers of a day: 1918; distinct stocks: 261.
Discovery (to 2024-12-31): 3792; holdout (2025-01-01 on): 1731 (counts only: no outcome looked at).

## Breeze requests for the real trades

- Unique (stock, day, expiry, strike, right) requests for the real trades: **13707**, mean 3.5 strikes a trade (long leg + short-leg candidates within 1.5 ATR).
- At ~25 requests a minute: **9.1 hours**; the timing placebo adds the same days' other strikes (estimated at most ~+50%: 13.7 hours in all).
- Triggers with no D-1 bhavcopy: 0; whose latest local bhavcopy is > 5 days before D (local archive ends 20261127; refresh before step 3): 39; with no monthly expiry >= D+3: 9.
- Lot size in the bhavcopy (new format, from 2024-07): 2394 triggers; not printed (old format): 3120. The old-format years need another lot-size source before step 3 (the R cap is in rupees).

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
