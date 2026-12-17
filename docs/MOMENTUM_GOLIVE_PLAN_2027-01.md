# Momentum go-live plan: real money from January 2027

**Set by the user on 2026-12-03:** go live with real money at the start of January 2027. Until then, paper with a daily review.

**Rule:** momentum_v1 or momentum_v1 + trend half, frozen in `core/momentum/vol_momentum.py` (docs/MOMENTUM_TUNING_2026-12-02.md). v1 is tuned on 2011-18 and passed its one check on 2019-26. Trend half was picked after the check, so forward paper is its only test.

## Date

- 1 Jan 2027 is a Friday and NSE normally trades on New Year's Day, so that is the first session of the year and the paper books' January rebalance.
- **Decided: Fri 1 Jan 2027** (U4, user 2026-12-03). The live book buys the January list (signal: 31 Dec close) on the same session as the paper books, so live and paper line up exactly.

## Decisions only the user makes (CLAUDE.md: capital, account, pause)

| # | Decision | Status |
|---|---|---|
| U1 | Capital for the live book. Worst fall in the backtest: -30% (v1), -18 to -23% (trend half). With 30 names at equal weight, below ~Rs 3 lakh whole-share rounding leaves high-priced names badly under- or over-weight. | **Rs 10,00,000** (user, 2026-12-03): Rs 33,333 per name. Cash caps for the VM config: `max_cash_order: 42000` (1.25 x per name), `max_cash_day: 1000000`. |
| U2 | Which ICICI account. Never the son's account (SEBI family rule). | **The user's wife's ICICI Direct account** (user, 2026-12-03). **OPEN (2026-12-17):** the gateway's ICICI login is the user's **own** account (user, 2026-12-17; label renamed `icici-spouse` -> `icici-own`), so the basket as built would trade the user's account, not the wife's. Before 1 Jan the user decides: connect the wife's account, or run v1 in the user's own. |
| U3 | Which book goes live: v1, or v1 + trend half. | **v1** (user, 2026-12-03). Numbers 2011-01..2026-10, next-open fills, costs, cash at 0%: v1 +32.4%/yr, Sharpe 1.33, worst fall -30%; trend half +28.5%/yr, Sharpe 1.40, worst fall -24%; worst 12 months -25% vs -24%, longest under water 23 vs 24 months; trend half went half 18 times, v1 rose in 14 of them. Trend half stays a paper book (forward test only). Draft with `--variant v1`. |
| U4 | Live on 1 Jan or 4 Jan. | **Fri 1 Jan 2027** (user, 2026-12-03), with the paper books' January rebalance. If NSE's 2027 holiday list (due mid-December) closes 1 Jan, the first session of January. |
| U5 | Go-ahead in the session before the first live order. The trading pause is lifted for this rule only. | **Pause lifted for momentum v1** (user, 2026-12-03), subject to the go/no-go. On the morning of 1 Jan Claude runs the go/no-go and asks "go?" once before drafting the live basket. |

## Build and checks (Claude), with tracker

| # | Item | Done when | Status |
|---|---|---|---|
| G1 | Daily review: `core/momentum/review.py`, `scripts/momentum_daily_review.py`, timer 20:45 IST, Telegram plus `~/.quantos/momentum_review/` | It runs every session from 3 Dec. It reports a book that did not step (exit 1 for the watchdog). | built 2026-12-03 |
| G2 | Equity delivery orders through `core/orders/gateway.py`. Today it handles futures and options only. Add product `cash` (delivery) to `core/orders/checks.py`: limit orders only, price band, per-name cap (capital / 30 x 1.25), basket total within U1, kill switch, journal. | Unit tests for every check; nothing else calls Breeze. | built 2026-12-03 (`tests/unit/test_order_cash.py`, fake broker). Cash is OFF until `orders.max_cash_order` / `max_cash_day` are set in the VM config from U1. Breeze field names for holdings and cash orders are checked against the live account in G5. |
| G3 | Basket drafter: target list + capital -> one ticket per name (whole shares, limit price). Sells before buys on rebalance days. Released by the user. | Draft of the January basket matches the paper list; the user sees every line before release. | built 2026-12-03: `core/momentum/basket.py`, `scripts/momentum_basket.py` (draft / show / release --yes / sync), 15 tests. Trades only its own book (`~/.quantos/live_momentum/book.json`), never the account's other holdings. Shares = floor(per-name amount / price). Staying names resized only when off by >10% of the per-name amount. A close-priced draft is a preview; only a live-quote draft can be released, for 30 min, each line within 1.5% of its draft price. One day limit per line at the touch +/-0.25% (never re-sent, so no over-buy); `sync` books fills. Paper mode keeps its own book for G6. |
| G4 | Reconciliation: live holdings (Breeze portfolio) against the target, in the daily review. | Any gap is reported each evening. | built 2026-12-03: `core/momentum/recon.py` + a LIVE BOOK CHECK section in the 20:45 IST review, 6 tests. Names every gap between this month's basket (list and target shares), the live book and the demat (book names only; other holdings are never read out). Unreleased, refused or unsynced lines, names that left the list, demat short of the book, no basket for the month, demat not read. The paper rehearsal book is checked too. Reports only, never fixes. |
| G5 | Order path check on the VM: ICICI static-IP registration (refused at 09:22 on 2026-10-27, fixed by 09:40 the same day), Breeze session, cash-segment order in paper mode. | One paper-mode equity order journalled end to end. | **done 2026-12-07**. 2026-12-03: holdings read checked on the live account (`get_portfolio_holdings` NSE: Status 200, every row has `stock_code` and `quantity`, as `Gateway.cash_holdings` assumes). Static IP: done since 2026-10-27 (VM IP is the key's secondary IP; ICICI has accepted live orders from the VM since 27 Oct 09:40 IST). Order fields checked 2026-12-03 on the live account, read-only (NFO and NSE cash orders; list and detail have the same fields): `status` Executed/Cancelled, `pending_quantity` 0 and `average_price` set when executed; a cancelled unfilled order has `pending_quantity` = `cancelled_quantity` = `quantity`. `basket.filled_qty` books quantity - max(pending, cancelled). Breeze's order list allows 10 days per call (5 in market hours). Cash caps set in the VM config 2026-12-04 00:3x IST (`max_cash_order: 42000`, `max_cash_day: 1000000`; backup `config.yaml.bak-20261204`; `limits_from` reads them), VM deployed to 8fc4fb7 (includes 516961a). **Done 2026-12-07** in G6: 30 paper cash orders through the gateway, each journalled (`orders.jsonl`: live false, sent false, ok, order_id paper, no refusal reasons). |
| G6 | Rehearsal: a full basket drafted from live quotes and released through the gateway in paper mode (`--paper`), then synced. Moved to December because 1 Jan is now the live day. | 0 unexplained check failures. | **Mon 7 Dec 2026** (user, 2026-12-03), from ~09:30 IST after the user's ICICI login: `momentum_basket.py draft --variant v1 --prices live --paper --capital 1000000 --month 2026-12` (December's list, signal 30 Nov, must match the paper book), `release --paper --yes`, `sync --paper`, then the 20:45 review shows the rehearsal book. Afterwards the rehearsal book is archived so it doesn't carry into January. **Done 2026-12-07, 0 check failures.** Go/no-go before the run: G1-G5/G7 built, both paper books stepped every December session (3, 4 Dec), U1-U5 answered, ICICI session OK, no kill switch. Close-priced preview 09:08 IST matched the paper list. Live draft 09:30-09:35 IST (drafting takes ~5 min of the 30-min window): 30 buys, Rs 9,66,073, cash Rs 33,927, `paper_match` true, no flags. Release 09:35 IST: 30 placed, 0 refused or moved >1.5%; sent Rs 9,70,044 (limit = ask +0.25%) under the Rs 10L day cap, largest line Rs 33,626 under Rs 42k. Sync: 30/30 filled, book cash Rs 30,022; a second sync books nothing. 20:45 review: "rehearsal book (paper): 30 names, book vs target: all agree". Rehearsal files moved to `~/.quantos/live_momentum/archive/g6-rehearsal-20261207/`; the review is back to "live book: not started". Note: the day cap leaves ~3% headroom over a full basket (worst case 1.5% drift + 0.25% limit = ~Rs 9.83L), enough as built. |
| G7 | Corporate actions on the live book (found 2026-12-04 in the backtest's missing splits): the book counts the shares its fills bought, so a split held name would read as 1/5 or 1/10 of target and the next draft would buy 4-9x too much. | A split, bonus or unexplained drop on a held name can't produce a wrong draft. | built 2026-12-04 (user asked): `basket.corp_check` / `apply_corp`, 12 tests (`tests/unit/test_momentum_corp.py`). Known splits/bonuses (store `actions.json`, fed daily from NSE's corporate-action file, usually before the ex-date) are applied by `draft` and `sync` to the shares held before the ex-date (fills before ex; top-ups after ex are not multiplied; bonus fractions rounded down). An unexplained drop of 35% or more on a held name since its entry (a demerger: NSE's file doesn't carry them) **blocks drafting** until the user records it: `momentum_basket.py corp --sym S --ex D --factor F` (F = 1 for a demerger: shares unchanged; the new company's shares stay in the demat outside the book). The 20:45 review reports pending, upcoming and blocking actions (never applies). Fills are booked on the order's date, not the sync date. Close-priced previews put the close on today's share basis. Smaller demergers (drop under 35%) are not detected: the book keeps its shares, so the next draft just tops the name back up to weight. |

## Go / no-go on the target date

These are operational checks. One month of paper P&L says nothing about the edge, so returns are not a gate.
- G1-G7 done.
- Both books stepped on every December session, or caught up and the miss was explained.
- U1-U5 answered.

If any item is open, the live start moves to February's first session. The paper books carry on.

## Daily review: what it reports (paper, December)

For each book:
- equity, day and since-start change, share in stocks;
- the three holdings that moved the book most today.

Benchmarks:
- NIFTY and the Nifty200 Momentum 30 index, both from the 3 Dec open.

Trend signal:
- the trend-half reading if the month ended today (NIFTY against its 10-month average), so a January cut to 50% is visible in advance.

Warnings:
- whether the two books hold the same names;
- a warning when a book did not step.
