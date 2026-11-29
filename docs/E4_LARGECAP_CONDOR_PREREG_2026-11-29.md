# Desk edge E4, phase 1: are far out-of-the-money options on India's largest stocks overpriced? (pre-registration, 2026-11-29)

**Status: DRAFT, awaiting the user's sign-off.** No P&L has been computed. Research only: trading is paused (2026-11-02), and nothing live changes. Plan: `docs/QUANT_DESK_PLAN_2026-11-27.md` §4 E4.

## Where this comes from

The user brought the "Passive Income Club" approach (club.profitsfirst.in) on 2026-11-29: a screen-shared RELIANCE bull put spread (sell 1240 PE ₹4.30, buy 1160 PE ₹1.05, Dec 2026 expiry, spot ₹1,382.6, lot 500), and a written spec for "Strategy 2" (5-strike iron condor) and "Strategy 4" (8-strike iron condor) on Nifty 50 stocks. In both, the short legs sit at |delta| 0.07-0.15, entry is from week 2 of the monthly series, results and other events are excluded, a dual RSI(14) regime filter applies, and each leg has a stop at 3× its own credit.

The spec's returns (+17% / +22.6% a year, "0.0% loss-year probability") come from a Monte Carlo that **assumes** an 82% win rate and draws trades independently. Its call-leg numbers are "illustrative, 80% of put credit", and its example call strikes (1330/1380) were below spot. So none of those figures is evidence. The break-even win rate for a 3×-credit stop with 15% slippage is about 78%, or about 80% after costs. The whole claim rests on the gap between those numbers and 82%, which nobody has measured.

### Why this is not a dead family (desk plan §2 rule)

The nearest tests on record are the weekly NIFTY short strangle (PF 1.03, thin) and the surge bull put spread (77% won, PF 1.01, FAIL). Neither tested **monthly, single-stock, far out-of-the-money options with results cycles excluded**. The structural reason is a different seller and buyer mix: retail buying cheap lottery-ticket calls and puts on household-name stocks, in a monthly tenor where results are the main known jump, and results get removed. That is a new structure, not a re-tune.

## Question

On the ~50 largest F&O stocks, if you sell the ~10-delta put and the ~10-delta call about three weeks before the monthly expiry, buy them back the day before expiry, and skip every stock-month containing a results broadcast, **do you earn money on average after today's costs, consistently across years, and not only in calm years?**

Phase 1 measures the premium in the short legs themselves (naked, no wings, no stops, no filters). It says nothing yet about the condor's tails. That is phase 2's job, and phase 2 is written only if phase 1 is ALIVE.

## Data

- **Stock options and stock futures** from the cached NSE F&O bhavcopy, 2019-02-11 to the last expiry fully before 2026-11-27 (`core/fno/bhavcopy_options.py`, `core/fno/bhavcopy_futures.py`; both file generations).
- **Results events** from `core/fno/results_events.py` (the same source and first-broadcast definition as E1).
- **Universe lists:** AMFI's half-yearly market-cap classifications, `data_cache/amfi_mcap/` (public data, gitignored), **2017H2 to 2026H1, no gaps**. The user supplied 2024H1, 2024H2, 2025H1, 2025H2 and 2026H1 on 2026-11-29; they were parsed with `scripts/parse_amfi_mcap.py` (5,049 / 5,097 / 5,158 / 5,372 / 5,427 rows; the only missing ranks are 4 rows near rank 5,040-5,135 in 2025H1). Every top-50 row in all five has an NSE symbol.
- **Session calendar:** the bhavcopy dates, weekends and the Muhurat sessions excluded (E1 amendment 1).

## Definitions

- **Universe at a cycle:** the 50 highest-ranked stocks on the AMFI list in force on the entry date (lists apply from the start of the following February / August), counting only stocks with a stock future of that expiry. Symbol renames go through `core/statarb/data.py::SYMBOL_RENAMES`.
- **Cycle:** one monthly stock-option expiry (the last expiry of each calendar month, as printed in the bhavcopy, including the Thursday-to-Tuesday move in 2025).
- **Entry (E):** the first session whose calendar days to expiry is **≤ 21**.
- **Exit (X):** the last session **before** the expiry day. Closing at X means no physical settlement and no exercise STT.
- **F:** that expiry's stock-future close at E. **T** = calendar days from E to expiry ÷ 365. **r = 0.**
- **Strike choice at E, per side:** among strikes on the out-of-the-money side of F that **traded at E** (volume > 0), compute each strike's Black-76 IV from its own close, then its delta. Take the strike with |delta| nearest **0.10**, provided 0.07 ≤ |delta| ≤ 0.15. Ties go to the strike further from F. If no strike qualifies, that side is skipped, and the skip is counted.
- **Exit price at X:** the close if the contract traded at X; else NSE's settlement price; else intrinsic value against the future's close. Each fallback is counted.
- **Event exclusion:** a stock-cycle is excluded if a results event (first broadcast) falls **after E's close and at or before X's close**. Excluded stock-cycles are counted, and their P&L is reported separately (not scored).
- **Leg P&L (short)** = premium at E − price at X, in bps of F, and in units of the leg's credit.
- **Costs at 2026 rates on every leg** (`core/options/vrp/costs.py`): STT 0.15% on the sold premium; exchange, SEBI and brokerage plus GST on both sides; stamp duty 0.003% on the buy-back. **Plus the spread haircut** per leg per side: max(h × premium, ₹0.025), where ₹0.025 is half the ₹0.05 tick. h is calibrated as below.
- **Cycle P&L:** the equal-weighted mean, over every non-excluded stock in that cycle's universe, of the strangle's net P&L in bps of F. A stock with one side skipped contributes its other side only. The verdict uses cycles, not legs, because legs in one month share the same market move.

## Spread calibration (before the run, no P&L)

On **2026-11-30** (Monday), at **10:35, 12:35 and 14:35 IST**, five minutes after each of E1's calibration runs and through the same script in its `--otm` mode (`scripts/calibrate_option_spreads.py`, read-only Fyers quotes, no orders, its own CSV `~/.quantos/e4_otm_spreads_20261130.csv`; E1's sample is unchanged), take this sample:

- **Stocks:** every 2nd stock, alphabetical, of the 50 largest on the AMFI list in force (2026H1) that have stock options: 25 stocks, ADANIENT to ULTRACEMCO (checked against the Fyers symbol list 2026-11-29; VAML, TMCV and ICICIAMC have no stock options and are skipped).
- **Strike ties:** puts go to the lower strike, calls to the higher.
- **Expiry:** the Dec 2026 monthly.
- **Strikes:** the listed put strike nearest 0.91 × spot, and the listed call strike nearest 1.09 × spot. That is about 10-delta for a 25% IV stock at ~30 days. The exact delta doesn't matter here; the spread on far out-of-the-money strikes does.
- **h_otm** = the mean over quoted legs of (ask − bid) / 2 / mid. Legs with no bid or no ask are excluded and counted.

h_otm is committed with the sample table **before** any P&L is computed, and is not changed afterwards. As with E1, a single Monday is a floor for spreads, so the verdict also checks **2 × h_otm**.

## Verdict

Phase 1 is **ALIVE** only if all four hold:

1. **Net mean cycle P&L > 0** over all cycles, with a t-statistic ≥ **2.0** on cycle means (one value per cycle, ~90 cycles).
2. **Net mean > 0 in both halves:** cycles expiring before 2023-01-01, and from 2023-01-01.
3. **Survives wider spreads:** the net mean cycle P&L is still > 0 at **2 × h_otm**.
4. **Not carried by calm years:** the net mean over all cycles stays > 0 **after removing the single best calendar year** of cycles.

Otherwise it is **DEAD**. It is reported as failed and not re-tuned: no other delta, entry day, exit day, universe size, event rule, cost, haircut or window is tried afterwards. If dead, E4 closes, and the spec's condors are not built or paper-traded on this evidence.

## Reported, not scored

- Gross and net by year; put side and call side separately.
- The realized share of legs finishing in the money at expiry vs the mean |delta| sold (the market's priced probability).
- The share of legs whose buy-back cost at **any close** between E and X reached 4 × the credit, i.e. a loss of 3 × credit at an EOD check (the spec's stop). Reported, not traded.
- The 10 worst cycles with dates, and the cycle P&L in 2020-03, 2022 and 2024-06.
- Net P&L of the excluded (results) stock-cycles.
- Results by AMFI rank (1-20 vs 21-50).
- Skip and fallback counts.

## Before the run

1. ~~AMFI lists 2024H1 onward downloaded and parsed.~~ Done 2026-11-29.
2. Spread calibration (above), committed.
3. **Data check (counts only, no P&L):** cycles, stock-cycles, legs chosen, sides skipped, results exclusions, exit-price fallbacks. Appended here.
4. **Worked cases:** 5 stock-cycles (dates, F, strikes, IVs, deltas, entry and exit prices, gross), shown to the user.
5. The user signs off. Then the full measurement runs once (`scripts/measure_largecap_condor.py`), and the results go to `docs/E4_LARGECAP_CONDOR_RESULTS_2026-11-29.md`, committed before they are reported.

## If alive: phase 2 (outline only; its own pre-registration)

The spec's structure with its call leg corrected, judged as a **portfolio**, not trade by trade:

- Short legs by phase 1's rule. Long wings 5 strikes out (Strategy 2) as the primary, 8 strikes out (Strategy 4) as one stated variant.
- Leg-level stop at a loss of 3 × that spread's credit, checked at the close (we have no intraday option history). A gap fills at the next close.
- Dual RSI(14) regime filter (weekly 3y / daily 2y; 40-60 band) tested **against the same structure without it**. It is a price-direction filter, a family that went 0 for 8 here, so it must earn its place.
- ₹5L, 1 lot per stock at the historical lot size, ≤ 10 concurrent, ≤ 3 per sector, margin from a stated SPAN proxy, costs and the 2 × h check as above.
- Pass needs the desk's deflated Sharpe > 0 at 95%, counting every trial on record (the Strategy Lab registry holds **41 entries** today), plus a maximum portfolio drawdown bound frozen in that pre-registration.

Trading stays paused until the user lifts it, whatever the result.
