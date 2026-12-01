# E2 phase 1: the implied-correlation premium on NIFTY: pre-registration (signed off 2026-12-01)

**Desk plan:** `docs/QUANT_DESK_PLAN_2026-11-27.md`, E2.

**Status:** SIGNED OFF by the user 2026-12-01 ("go on to e2"). Worked cases next, then the single full run. Research only; trading is paused.

## The idea

Index options are where hedgers and retail crowd, so NIFTY's implied volatility should be rich compared with what its constituents' implied vols and their realised co-movement justify. The gap is the **implied-correlation premium**. Dispersion trading sells index vol and buys constituent vol to collect it.

Phase 1 only asks whether the premium exists in NIFTY monthly options over 2019–2026, and how large it is against the cost of the legs that would collect it. Phase 2 (a traded structure) gets its own pre-registration, and only if phase 1 is alive.

## Cycles and data

- **Cycles:** the same monthly cycles as E4.
  - E = the first session ≤ 21 days before the monthly expiry; X = the session before expiry.
  - From 2019-02 to the last cycle in the local bhavcopy store.
  - Stock and NIFTY monthly options share the expiry date.
- **Index:** NIFTY monthly options and the NIFTY near-month future (bhavcopy; the index-option parser is extended from `core/options/vrp/bhavcopy.py`).
- **Constituents:** the **20 largest stocks by AMFI rank** in force at E that have stock options. NIFTY's own membership history isn't on file. The top 20 by market cap are NIFTY members in almost every month, and the approximation is stated.
- **Weights:** w_i = the AMFI average market cap, normalised over the 20. This is full market cap, not NIFTY's free-float. The same weights are used for implied and realised, so the error largely cancels in the premium.

## Measures, per cycle (all from closes at E; nothing after E is used for the implied side)

- **Implied vol (ATM):** the mean of the Black-76 IVs of the traded call and put at the strike nearest F, at E's close.
  - Index: σ_I. Each stock: σ_i.
  - A stock with no traded ATM pair is dropped from that cycle, and the weights are renormalised. A cycle needs ≥ 15 stocks.
- **Implied correlation:** ρ_imp = (σ_I² − Σ w_i² σ_i²) / (Σ_{i≠j} w_i w_j σ_i σ_j).
- **Realised correlation:** the same formula with realised vols from daily log returns of the futures' closes, E → X (s_I, s_i): ρ_real = (s_I² − Σ w_i² s_i²) / (Σ_{i≠j} w_i w_j s_i s_j).
  - The plain average pairwise correlation is reported alongside.
- **Premium:** P = ρ_imp − ρ_real.

## Kill line (from the desk plan, with a t added for consistency with E1 and E4)

Phase 1 is **ALIVE** only if all three hold:
1. mean P > 0 with t ≥ 2.0 over cycles;
2. mean P > 0 in both halves (split 2023-01-01);
3. mean P > 0 without its best year.

## Reported, not scored

- The index variance premium (σ_I² − s_I²) and the weighted stock variance premium, by year. These say which side carries the premium.
- **The cost screen:** a dispersion trade must pay for 2 index legs and about 40 stock legs.
  - Convert P into rupees for a ₹10L vega-neutral book (short NIFTY ATM straddle, long the 20 stock straddles, vega-matched, no delta hedge, held E → X).
  - Set that against the round-trip costs at 2026 rates and the calibrated half-spreads (index options h from the recorder; stock ATM options h from the 2026-11-30 calibration).
  - If gross exceeds costs by less than 2×, phase 2 is unlikely to survive. That gets stated before phase 2 is designed.
- **Crash months** (2020-03, 2022-06 and others) flagged in the cycle table: correlation spikes in crashes, which is when the short-index side loses.

## Multiple testing

About 60 trials are on record (E4 phase 2b counted N = 60). Phase 1 is a measurement, not a trading rule, so it uses the t-bar above. A phase 2 needs the deflated Sharpe with N counted again at that time.

## Worked cases before the run

Four cycles are shown before the full run: 2019-03, 2020-03 (a crash), 2023-06 (calm) and 2026-10. For each: σ_I, the 20 σ_i and weights, ρ_imp and ρ_real, with no averages across cycles.

## Expectation, stated before the run

The literature (US, Europe) finds a persistent positive implied-correlation premium. Phase 1 will probably be alive. The real test is the cost screen: 40-odd stock option legs at Indian retail costs (STT on sold premium, wide stock-option spreads) may eat it, as costs ate E1.

## Amendment 1 (2026-12-01, before any data is read)

**Corporate-action screen**, after E4's TATAMOTORS and POWERGRID artifacts. A stock is dropped from a cycle if either holds:
- `data_cache/l1_store/actions.json` has a split or bonus with its ex-date in (E, X];
- its near-month future moves more than ±20% between two consecutive closes in [E, X]. That catches demergers and other re-strikes not in actions.json. For a top-20 stock, a genuine one-day move that size is rare; every drop is listed by name in the output.

The weights are renormalised over the stocks that remain.

**Conventions:**
- Implied total variance = σ² × (days to expiry / 365).
- Realised total variance = the sum of squared daily log returns of the futures' closes over E → X (zero mean).
- The correlation formulas use the same total-variance scale on each side, so the day-count convention cancels in ρ. The variance premia are reported on the total-variance scale.

**Weights** use the AMFI `avg_mcap_cr` column of the list in force at E.
