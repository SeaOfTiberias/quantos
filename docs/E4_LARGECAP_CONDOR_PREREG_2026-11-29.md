# Desk edge E4, phase 1: are far out-of-the-money options on India's largest stocks overpriced? (pre-registration, 2026-11-29)

**Status: SIGNED OFF by the user 2026-11-30 (~09:00 IST), with amendment 1 and the double-floor rule below.** No P&L has been computed. The full run waits only for h_otm (calibration 2026-11-30, committed first). Research only: trading is paused (2026-11-02), and nothing live changes. Plan: `docs/QUANT_DESK_PLAN_2026-11-27.md` §4 E4.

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

### Calibration result (2026-11-30, committed before any P&L)

| Sample (IST) | Legs | Quoted | Excluded (no bid or ask) | h mean | h median | h p75 |
|---|---|---|---|---|---|---|
| 10:49 (planned 10:35; the timer fired late) | 50 | 47 | 3 | 0.0407 | 0.0098 | 0.0208 |
| 12:35 | 50 | 48 | 2 | 0.0377 | 0.0103 | 0.0189 |
| 14:35 | 50 | 47 | 3 | 0.0333 | 0.0108 | 0.0175 |
| **All** | **150** | **142** | **8** | **0.0373** | 0.0104 | 0.0196 |

**h_otm = 0.0373** (the pre-registered mean), set as `H_OTM` in `scripts/measure_largecap_condor.py`. The mean is about 3.6 × the median: a few far strikes with wide quotes carry it, so the mean is the conservative choice. 2 × h_otm = 0.0746, with the haircut floor at ₹0.05.

## Verdict

Phase 1 is **ALIVE** only if all four hold:

1. **Net mean cycle P&L > 0** over all cycles, with a t-statistic ≥ **2.0** on cycle means (one value per cycle, ~90 cycles).
2. **Net mean > 0 in both halves:** cycles expiring before 2023-01-01, and from 2023-01-01.
3. **Survives wider spreads:** the net mean cycle P&L is still > 0 at **2 × h_otm**. At sign-off (2026-11-30) the ₹0.025 haircut floor is doubled to ₹0.05 in this check too, so buy-backs priced at ₹0 are also stressed.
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

## Amendment 1 (2026-11-30, before any P&L): the club's support/resistance strike rule

The user corrected the strike rule on 2026-11-30: the club sells **just outside a support/resistance lane**, and the spec's 0.07-0.15 delta band also applies ("both must hold"). The club material doesn't fix how the lane is drawn, so the user asked for **every variant to be tested**. The delta arm above stays as the baseline: it says whether far out-of-the-money premium pays at all. The four lane arms below say whether placing the strike by the lane adds anything to that.

### The four lanes (all as of E's close, from data before E's close only)

Daily bars come from the L1 store (`data_cache/l1_store`, adjusted for corporate actions), scaled back to E's actual price units by the ratio raw close / adjusted close at E. Support is S and resistance is R.

| Arm | S (support) | R (resistance) |
|---|---|---|
| **L-swing** (recent swing range) | lowest low of the last 20 sessions, E included | highest high of the same 20 sessions |
| **L-pivot** (monthly pivots) | classic S2 from the previous calendar month's high H, low L and close C: P = (H+L+C)/3, S2 = P − (H − L) | R2 = P + (H − L) |
| **L-map** (chart-drawn zones) | the low of the L1 map's support zone below price (`map_read(as_of = the day after E)`, the `below` zone; definitions v3, UNTESTED) | the high of the map's `above` zone |
| **L-atr** (volatility band) | F − ATR(14) × √n | F + ATR(14) × √n |

ATR(14) is the 14-session average true range on the daily bars. n is the number of sessions from E to expiry, counting expiry and not E.

### Strike rule for each lane arm

- **Put:** the highest strike **below S** that traded at E (volume > 0).
- **Call:** the lowest strike **above R** that traded at E.
- **The delta band still applies.** The strike is sold only if its Black-76 |delta| (as defined above) is between 0.07 and 0.15. Otherwise that side is **skipped**, and the skip is counted. The arm never walks to another strike.
- A side is also skipped if its lane level doesn't exist (no map zone on that side), or if S ≥ F or R ≤ F.
- Everything else is as in the delta arm: entry, exit, exit-price fallbacks, the results exclusion, costs and the haircut.

### Does the lane carry information? (the lane test)

A lane strike can win just because it is far away. To separate the lane from the distance, each lane leg is compared with **strikes at the same delta, in the same cycle, on other stocks**:

- **Control panel:** in every stock-cycle and side, every traded out-of-the-money strike with |delta| in [0.07, 0.15], with its net P&L by the same rules.
- **Excess** of a lane leg = its net P&L (bps of F) minus the mean net P&L of the control-panel strikes in the **same cycle, same side, same |delta| bucket** (0.01 wide: 0.07-0.08, …, 0.14-0.15), on stocks other than the leg's own. A leg with no such control is dropped from the excess, and counted.
- **Cycle excess** = the mean excess over that cycle's legs in the arm.

A lane arm **carries information** only if both hold:

1. Mean cycle excess > 0, with t ≥ **2.5** on cycle means. Four lanes are tested, so the bar is raised from 2.0 (Bonferroni, one-sided 2.5% / 4).
2. Mean cycle excess > 0 in both halves (split 2023-01-01).

Each lane arm is **also** scored on the same four ALIVE checks as the delta arm (net cycle P&L t ≥ 2.0, both halves, 2 × h_otm, without the best year), and reported. A lane arm worth carrying into phase 2 must both carry information and be ALIVE. A lane arm that is ALIVE but carries no information means the premium pays and the lane is decoration. Phase 2 would then use the delta rule.

As with the delta arm, nothing is re-tuned afterwards: no other look-back, pivot level, map zone, ATR multiple, delta band or strike walk.

### Reported, not scored (each lane arm)

- Legs sold and sides skipped, split by reason: outside the band, no level, level on the wrong side of F.
- The mean |delta| sold.
- The share of legs finishing in the money vs that of their delta-matched controls.
- Net P&L by year.

## Data check (2026-11-30, counts only, no P&L)

`python scripts/measure_largecap_condor.py --check`; unit tests `tests/unit/test_measure_largecap_condor.py` (13).

- **Cycles:** 94 monthly expiries, 2019-02-28 to 2026-11-23. Entry was 21 calendar days before expiry in every cycle, and every cycle had 50 universe stocks.
- **Stock-cycles:** 4,700, of which 907 are excluded for results (reported separately).
- **Legs scored:** 7,391 (3,702 puts, 3,689 calls). Sides skipped because no traded strike was in the 0.07-0.15 band: 117 puts, 117 calls. Legs per cycle: 38 at the least, 78 typically, 100 at most.
- **|delta| sold (quartiles):** 0.093 / 0.099 / 0.106. **Strike distance from F (quartiles):** puts 7.2% / 8.6% / 10.6%, calls 7.9% / 9.7% / 12.4%.
- **Exit prices at X** (scored and excluded legs together): close 8,556, settlement 194, intrinsic 412. Most of the intrinsic fallbacks are contracts that didn't trade at X and show a settlement price of 0, and nearly all of them come out at ₹0. The haircut floor (₹0.025, half a tick) is the only cost charged on those buy-backs. That is slightly kinder than paying the ₹0.05 tick, and the 2 × h check does not cover it, because the floor is not multiplied.
- **Dropped legs (no future at X):** 4. HDFC, 2023-07, merged into HDFC Bank before X. TATAMOTORS, 2025-10, demerged, so its contracts were adjusted.

**Clarifications made while coding, before any P&L:**
1. A stock contract is identified by its expiry **month**. NSE moved the June 2023 expiry from the 29th to the 28th (a holiday shift) after the month's first files were printed. The cycle's expiry date is the one printed in the last file before it.
2. "The 50 highest-ranked stocks … counting only stocks with a stock future" means walking down the AMFI ranks until 50 stocks with a future of that expiry at E are found, the same as the calibration sample. AMFI symbols are matched to bhavcopy symbols through an alias list (ZOMATO/ETERNAL, MCDOWELL-N/UNITDSPR, LTI/LTIM, and others in the script).
3. Pure renames are priced under the new symbol at X (ZOMATO → ETERNAL, 2025-04). Demergers and mergers are not; their legs drop and are counted.
4. Strike ties are compared on |delta| rounded to 1e-9, so floating-point noise doesn't decide a tie.

### Lane arms (amendment 1), counts only, 2026-11-30

Each lane gives 4,700 put sides and 4,700 call sides. The table shows what happened to them; "scored" is legs sold after the results exclusion.

| Arm | Put: sold | Put: outside the band | Put: no strike beyond the level | Put: no level / wrong side | Call: sold | Call: outside the band | Call: no strike beyond | Call: no level / wrong side | Scored |
|---|---|---|---|---|---|---|---|---|---|
| L-swing | 1,269 | 3,208 | 98 | 104 / 21 | 795 | 3,653 | 38 | 104 / 110 | 1,680 |
| L-pivot | 819 | 3,041 | 705 | 104 / 31 | 1,286 | 2,889 | 341 | 104 / 80 | 1,636 |
| L-map | 167 | 1,555 | 2,536 | 442 / 0 | 215 | 857 | 971 | 2,657 / 0 | **281** |
| L-atr | 2,731 | 1,616 | 249 | 104 / 0 | 2,920 | 1,512 | 164 | 104 / 0 | 4,475 |

- "No level" includes 104 stock-cycles where the lane could not be computed: 54 where the stock is not in the L1 store, and 50 with no L1 bar at E.
- The map read failed for 171 of its 4,596 stock-dates ("no higher-timeframe zones", too little history).
- **Control panel:** 23,588 strikes.

**What this means before any P&L:**
- **L-swing and L-pivot** lanes are usually too close to the price. Their first strike outside the lane is more than 0.15 delta about two times in three, so the "both must hold" rule skips it.
- **L-map** is the opposite. The map's support zone is usually far below any traded strike, and above the price there is usually no zone at all (the stock is near its highs). So L-map sells only **281 legs, about 3 per cycle**. Its excess test has little power, and a "no information" result for L-map will be weak evidence either way. That is stated here, before the run, so the run can't be blamed for it afterwards.
- **L-atr** sells the most (4,475 legs).

## Worked cases (2026-11-30, gross before costs)

`--worked`: 5 stock-cycles taken at even steps through all scored stock-cycles. They show the mechanics; being evenly spaced picks, they are typical small wins, not the tail that decides the verdict.

| Stock | Expiry | E | X | F at E | Side | Strike | Premium E | IV | \|delta\| | Price X (how) | F at X | Gross ₹/share | Gross bps of F |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ASIANPAINT | 2019-02-28 | 2019-02-11 | 2019-02-27 | 1445.05 | PE | 1360 | 4.80 | 24.8% | 0.123 | 1.05 (close) | 1404.95 | +3.75 | +26.0 |
| ASIANPAINT | 2019-02-28 | 2019-02-11 | 2019-02-27 | 1445.05 | CE | 1540 | 3.25 | 22.5% | 0.100 | 0.10 (close) | 1404.95 | +3.15 | +21.8 |
| HINDUNILVR | 2020-09-24 | 2020-09-03 | 2020-09-23 | 2151.60 | PE | 1960 | 6.00 | 29.1% | 0.085 | 0.45 (close) | 2054.45 | +5.55 | +25.8 |
| HINDUNILVR | 2020-09-24 | 2020-09-03 | 2020-09-23 | 2151.60 | CE | 2360 | 6.70 | 29.0% | 0.098 | 0.15 (close) | 2054.45 | +6.55 | +30.4 |
| DABUR | 2022-04-28 | 2022-04-07 | 2022-04-27 | 551.95 | PE | 500 | 1.95 | 32.3% | 0.094 | 0.20 (close) | 559.75 | +1.75 | +31.7 |
| DABUR | 2022-04-28 | 2022-04-07 | 2022-04-27 | 551.95 | CE | 600 | 1.95 | 27.9% | 0.112 | 0.10 (close) | 559.75 | +1.85 | +33.5 |
| SBILIFE | 2023-10-26 | 2023-10-05 | 2023-10-25 | 1278.00 | PE | 1200 | 3.95 | 22.4% | 0.115 | 0.10 (close) | 1314.80 | +3.85 | +30.1 |
| SBILIFE | 2023-10-26 | 2023-10-05 | 2023-10-25 | 1278.00 | CE | 1380 | 3.05 | 23.6% | 0.092 | 0.15 (close) | 1314.80 | +2.90 | +22.7 |
| ULTRACEMCO | 2025-04-24 | 2025-04-03 | 2025-04-23 | 11627.55 | PE | 10800 | 36.15 | 25.2% | 0.105 | 1.20 (close) | 11922.00 | +34.95 | +30.1 |
| ULTRACEMCO | 2025-04-24 | 2025-04-03 | 2025-04-23 | 11627.55 | CE | 12500 | 33.15 | 23.7% | 0.107 | 3.85 (close) | 11922.00 | +29.30 | +25.2 |

Hand check (ASIANPAINT put): T = 17/365, Black-76 at 24.8% IV gives |delta| 0.123 for 1360 against F 1445.05, which is inside the band (reproduced by hand; the code picked it as the traded strike nearest 0.10). A typical win is ~25-35 bps of F per side, so costs and the occasional ~5-10% move against a leg decide the result.

## If alive: phase 2 (outline only; its own pre-registration)

The spec's structure with its call leg corrected, judged as a **portfolio**, not trade by trade:

- Short legs by phase 1's rule. Long wings 5 strikes out (Strategy 2) as the primary, 8 strikes out (Strategy 4) as one stated variant.
- Leg-level stop at a loss of 3 × that spread's credit, checked at the close (we have no intraday option history). A gap fills at the next close.
- Dual RSI(14) regime filter (weekly 3y / daily 2y; 40-60 band) tested **against the same structure without it**. It is a price-direction filter, a family that went 0 for 8 here, so it must earn its place.
- ₹5L, 1 lot per stock at the historical lot size, ≤ 10 concurrent, ≤ 3 per sector, margin from a stated SPAN proxy, costs and the 2 × h check as above.
- **Margin from pledged NIFTYBEES (user, 2026-11-30).** The account's NIFTYBEES holding is pledged as collateral and the book runs on that margin. Phase 2 models the account as one thing: NIFTYBEES marked to market at the pledge haircut, plus cash, plus the option book. Non-cash collateral counts for at most 50% of the margin (the rest must be cash or cash equivalents); the haircut and the margin both rise in a fall. The rule must hold the **wrong-way case**: a market fall cuts the collateral, raises the margin and hurts the short puts on the same day. Scored on the worst historical windows (2020-02/03, 2022-06, 2024-06-04): a margin shortfall in any of them, at the frozen size, fails the sizing. The shortfall is closed with the bank balance named in the pre-registration, never by selling options at a model's discretion.
- Pass needs the desk's deflated Sharpe > 0 at 95%, counting every trial on record (the Strategy Lab registry holds **41 entries** today), plus a maximum portfolio drawdown bound frozen in that pre-registration.

Trading stays paused until the user lifts it, whatever the result.
