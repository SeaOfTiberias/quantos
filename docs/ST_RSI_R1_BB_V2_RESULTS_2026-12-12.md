# ST-RSI-R1-BB-v2, NIFTY and BANKNIFTY monthly calls: results (2026-12-12)

Pre-registered in `docs/ST_RSI_R1_BB_V2_PREREG_2026-12-12.md` (09c6c3a), committed before this run. Window 2019-02-12 .. 2026-11-30; discovery to 2023-12-31, seen period from 2024-01-01. N = 269. Graded pricing (user): entry at the strike's D-1 settlement IV - 1.5 vol points, exit at that IV, which is favourable to the trade. Produced by `python -m research.st_rsi.run full`; the verdict section at the end is hand-written after reading the tables.

## Gate per cell (graded pricing)

| Index | Trial | G1 PF > 1.15 | G2 Sharpe > 0.60 | G3 net vs placebo 95th | G4 2024-26 net > 0 | G5 DSR > 0.50 | Cell |
|---|---|---|---|---|---|---|---|
| NIFTY | itm | 7.07 PASS | +4.12 PASS | +29.47 vs +25.86 PASS | +24.81 (n 185, PF 14.29) PASS | 1.000 PASS | **PASS** |
| NIFTY | pct1 | 11.90 PASS | +4.79 PASS | +36.05 vs +32.56 PASS | +27.14 (n 185, PF 15.68) PASS | 1.000 PASS | **PASS** |
| BANKNIFTY | itm | 4.01 PASS | +2.89 PASS | +35.04 vs +30.81 PASS | +31.08 (n 209, PF 9.68) PASS | 1.000 PASS | **PASS** |
| BANKNIFTY | pct1 | 6.33 PASS | +3.51 PASS | +45.50 vs +40.99 PASS | +35.38 (n 209, PF 13.17) PASS | 1.000 PASS | **PASS** |

Discovery n and net per cell: NIFTY itm n 336 net +29.47 bps (t +9.11); NIFTY pct1 n 336 net +36.05 bps (t +10.58); BANKNIFTY itm n 306 net +35.04 bps (t +6.39); BANKNIFTY pct1 n 306 net +45.50 bps (t +7.75).
Same-session random-time placebo, 95th pct of discovery mean (reported, not graded): NIFTY itm +35.63; NIFTY pct1 +42.02; BANKNIFTY itm +47.20; BANKNIFTY pct1 +58.01.
Trades without a price: {'no ITM strike': 391, 'no 1% strike': 40}; IV from the D-1 ATM strike (fallback): {}.

**Advancing to forward paper: NIFTY pct1, BANKNIFTY pct1.**

## Every gate line under each pricing (only the first row of each cell is graded)

| Index | Trial | Pricing | G1 disc. PF | G2 disc. Sharpe | G3 disc. net vs placebo 95th | G4 2024-26 net | G5 DSR | All five |
|---|---|---|---|---|---|---|---|---|
| NIFTY | itm | graded: entry -1.5, exit flat | 7.07 PASS | +4.12 PASS | +29.47 vs +25.86 PASS | +24.81 (PF 14.29) PASS | 1.000 PASS | PASS |
| NIFTY | itm | flat IV both sides | 1.35 PASS | +0.77 PASS | +5.50 vs +2.38 PASS | +0.43 (PF 1.03) PASS | 0.133 fail | fail |
| NIFTY | itm | both sides -1.5 | 1.38 PASS | +0.83 PASS | +5.93 vs +2.70 PASS | +0.85 (PF 1.07) PASS | 0.170 fail | fail |
| NIFTY | itm | B2: exit -0.5 | 0.88 fail | -0.34 fail | -2.41 vs -5.31 PASS | -7.62 (PF 0.58) fail | 0.000 fail | fail |
| NIFTY | itm | B2: exit -1.5 | 0.43 fail | -2.54 fail | -18.21 vs -20.87 PASS | -23.70 (PF 0.21) fail | 0.000 fail | fail |
| NIFTY | pct1 | graded: entry -1.5, exit flat | 11.90 PASS | +4.79 PASS | +36.05 vs +32.56 PASS | +27.14 (PF 15.68) PASS | 1.000 PASS | PASS |
| NIFTY | pct1 | flat IV both sides | 1.39 PASS | +0.84 PASS | +6.07 vs +2.88 PASS | +0.58 (PF 1.05) PASS | 0.169 fail | fail |
| NIFTY | pct1 | both sides -1.5 | 1.43 PASS | +0.90 PASS | +6.58 vs +3.25 PASS | +1.01 (PF 1.08) PASS | 0.220 fail | fail |
| NIFTY | pct1 | B2: exit -0.5 | 0.83 fail | -0.50 fail | -3.60 vs -6.51 PASS | -8.08 (PF 0.56) fail | 0.000 fail | fail |
| NIFTY | pct1 | B2: exit -1.5 | 0.36 fail | -3.13 fail | -22.85 vs -25.61 PASS | -25.30 (PF 0.20) fail | 0.000 fail | fail |
| BANKNIFTY | itm | graded: entry -1.5, exit flat | 4.01 PASS | +2.89 PASS | +35.04 vs +30.81 PASS | +31.08 (PF 9.68) PASS | 1.000 PASS | PASS |
| BANKNIFTY | itm | flat IV both sides | 1.43 PASS | +0.87 PASS | +10.47 vs +6.89 PASS | +6.66 (PF 1.44) PASS | 0.365 fail | fail |
| BANKNIFTY | itm | both sides -1.5 | 1.45 PASS | +0.91 PASS | +10.99 vs +7.26 PASS | +7.19 (PF 1.48) PASS | 0.404 fail | fail |
| BANKNIFTY | itm | B2: exit -0.5 | 1.08 fail | +0.20 fail | +2.42 vs -1.12 PASS | -1.35 (PF 0.93) fail | 0.012 fail | fail |
| BANKNIFTY | itm | B2: exit -1.5 | 0.66 fail | -1.13 fail | -13.65 vs -17.05 PASS | -17.34 (PF 0.46) fail | 0.000 fail | fail |
| BANKNIFTY | pct1 | graded: entry -1.5, exit flat | 6.33 PASS | +3.51 PASS | +45.50 vs +40.99 PASS | +35.38 (PF 13.17) PASS | 1.000 PASS | PASS |
| BANKNIFTY | pct1 | flat IV both sides | 1.50 PASS | +0.95 PASS | +11.99 vs +7.55 PASS | +6.74 (PF 1.45) PASS | 0.446 fail | fail |
| BANKNIFTY | pct1 | both sides -1.5 | 1.53 PASS | +1.00 PASS | +12.70 vs +8.02 PASS | +7.28 (PF 1.49) PASS | 0.495 fail | fail |
| BANKNIFTY | pct1 | B2: exit -0.5 | 1.04 fail | +0.10 fail | +1.31 vs -3.26 PASS | -2.48 (PF 0.88) fail | 0.006 fail | fail |
| BANKNIFTY | pct1 | B2: exit -1.5 | 0.56 fail | -1.60 fail | -19.93 vs -24.18 PASS | -20.82 (PF 0.40) fail | 0.000 fail | fail |

## Spot reference (index points, frozen exits)

| Index | Period | n | Gross bps | PF | t | Net at 3.5 bps | Net at 8.39 bps |
|---|---|---|---|---|---|---|---|
| NIFTY | discovery | 336 | +6.22 | 1.42 | +2.06 | +2.72 | -2.17 |
| NIFTY | seen 2024-26 | 185 | +1.21 | 1.10 | +0.50 | -2.29 | -7.18 |
| BANKNIFTY | discovery | 306 | +10.32 | 1.44 | +2.05 | +6.82 | +1.93 |
| BANKNIFTY | seen 2024-26 | 209 | +6.39 | 1.44 | +1.93 | +2.89 | -2.00 |

## Replication of the user's v1 audit (reported, not graded)

v1 per the user (2026-12-12): entry at the signal close, exit on a Supertrend flip (at that close) or 15:15, expiry days kept, signal closes 09:20-14:45. Audit: NIFTY +7.10 bps (448 trades), BANKNIFTY +10.32 (512).

| Index | n | Gross bps | PF | t | Flip exits | 2024-26 gross |
|---|---|---|---|---|---|---|
| NIFTY | 740 | +5.17 | 1.36 | +2.78 | 520 | +4.07 |
| BANKNIFTY | 709 | +8.61 | 1.41 | +3.00 | 465 | +2.98 |

## Option leg decomposition, all years (graded pricing, means in bps of delta notional)

| Index | Trial | n | Delta | IV | Gamma+theta | Gross | Charges | Spread | Net | Mean delta | Mean DTE | Premium % index |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTY | itm | 521 | +4.44 | +23.78 | +1.28 | +29.51 | +0.87 | +0.83 | +27.81 | 0.55 | 19.0 | 1.43 |
| NIFTY | pct1 | 521 | +4.44 | +28.39 | +1.58 | +34.41 | +0.78 | +0.74 | +32.89 | 0.49 | 19.0 | 1.06 |
| BANKNIFTY | itm | 515 | +8.74 | +24.08 | +2.82 | +35.64 | +1.10 | +1.12 | +33.43 | 0.54 | 18.8 | 1.78 |
| BANKNIFTY | pct1 | 515 | +8.74 | +31.01 | +3.58 | +43.33 | +0.96 | +0.97 | +41.39 | 0.44 | 18.8 | 1.17 |

## Breakdowns (graded pricing, net bps of delta notional)

### By year

| Index | Trial | year | n | Net | PF |
|---|---|---|---|---|---|
| NIFTY | itm | 2019 | 44 | +32.82 | 13.32 |
| NIFTY | itm | 2020 | 86 | +27.17 | 3.60 |
| NIFTY | itm | 2021 | 75 | +23.16 | 6.93 |
| NIFTY | itm | 2022 | 67 | +33.97 | 8.65 |
| NIFTY | itm | 2023 | 64 | +32.93 | 83.96 |
| NIFTY | itm | 2024 | 59 | +30.37 | 20.66 |
| NIFTY | itm | 2025 | 69 | +23.63 | 17.04 |
| NIFTY | itm | 2026 | 57 | +20.49 | 8.65 |
| NIFTY | pct1 | 2019 | 44 | +36.80 | 17.82 |
| NIFTY | pct1 | 2020 | 86 | +37.79 | 6.18 |
| NIFTY | pct1 | 2021 | 75 | +30.07 | 13.75 |
| NIFTY | pct1 | 2022 | 67 | +42.63 | 18.32 |
| NIFTY | pct1 | 2023 | 64 | +33.30 | 47.26 |
| NIFTY | pct1 | 2024 | 59 | +33.81 | 25.00 |
| NIFTY | pct1 | 2025 | 69 | +24.99 | 14.62 |
| NIFTY | pct1 | 2026 | 57 | +22.85 | 10.83 |
| BANKNIFTY | itm | 2019 | 51 | +36.37 | 8.07 |
| BANKNIFTY | itm | 2020 | 65 | +35.89 | 2.32 |
| BANKNIFTY | itm | 2021 | 66 | +32.77 | 3.31 |
| BANKNIFTY | itm | 2022 | 69 | +33.96 | 5.60 |
| BANKNIFTY | itm | 2023 | 55 | +36.87 | 25.27 |
| BANKNIFTY | itm | 2024 | 59 | +30.79 | 9.47 |
| BANKNIFTY | itm | 2025 | 79 | +28.95 | 21.81 |
| BANKNIFTY | itm | 2026 | 71 | +33.70 | 6.65 |
| BANKNIFTY | pct1 | 2019 | 51 | +44.93 | 14.03 |
| BANKNIFTY | pct1 | 2020 | 65 | +48.53 | 3.18 |
| BANKNIFTY | pct1 | 2021 | 66 | +46.81 | 6.35 |
| BANKNIFTY | pct1 | 2022 | 69 | +44.84 | 10.13 |
| BANKNIFTY | pct1 | 2023 | 55 | +41.71 | 33.32 |
| BANKNIFTY | pct1 | 2024 | 59 | +39.53 | 16.28 |
| BANKNIFTY | pct1 | 2025 | 79 | +30.14 | 21.49 |
| BANKNIFTY | pct1 | 2026 | 71 | +37.75 | 8.92 |

### By exit reason

| Index | Trial | exit reason | n | Net | PF |
|---|---|---|---|---|---|
| NIFTY | itm | eod | 132 | +81.23 | inf |
| NIFTY | itm | flip | 222 | +21.99 | 20.18 |
| NIFTY | itm | stop | 162 | -8.84 | 0.17 |
| NIFTY | itm | trail | 5 | +63.89 | inf |
| NIFTY | pct1 | eod | 132 | +87.52 | inf |
| NIFTY | pct1 | flip | 222 | +26.32 | 35.69 |
| NIFTY | pct1 | stop | 162 | -3.67 | 0.54 |
| NIFTY | pct1 | trail | 5 | +66.27 | inf |
| BANKNIFTY | itm | eod | 132 | +114.22 | 4189.26 |
| BANKNIFTY | itm | flip | 194 | +21.97 | 5.55 |
| BANKNIFTY | itm | stop | 173 | -18.49 | 0.05 |
| BANKNIFTY | itm | trail | 16 | +67.44 | inf |
| BANKNIFTY | pct1 | eod | 132 | +124.81 | 19108.29 |
| BANKNIFTY | pct1 | flip | 194 | +29.53 | 9.78 |
| BANKNIFTY | pct1 | stop | 173 | -11.86 | 0.20 |
| BANKNIFTY | pct1 | trail | 16 | +72.79 | inf |

### By entry time

| Index | Trial | entry time | n | Net | PF |
|---|---|---|---|---|---|
| NIFTY | itm | 09:30-10:00 | 360 | +25.85 | 6.65 |
| NIFTY | itm | 10:05-11:30 | 78 | +27.73 | 14.73 |
| NIFTY | itm | 11:35-13:35 | 83 | +36.40 | 18.41 |
| NIFTY | pct1 | 09:30-10:00 | 360 | +31.04 | 10.20 |
| NIFTY | pct1 | 10:05-11:30 | 78 | +32.86 | 26.79 |
| NIFTY | pct1 | 11:35-13:35 | 83 | +40.92 | 25.35 |
| BANKNIFTY | itm | 09:30-10:00 | 332 | +31.56 | 4.29 |
| BANKNIFTY | itm | 10:05-11:30 | 101 | +34.52 | 6.01 |
| BANKNIFTY | itm | 11:35-13:35 | 82 | +39.67 | 8.49 |
| BANKNIFTY | pct1 | 09:30-10:00 | 332 | +39.83 | 6.51 |
| BANKNIFTY | pct1 | 10:05-11:30 | 101 | +42.17 | 9.15 |
| BANKNIFTY | pct1 | 11:35-13:35 | 82 | +46.76 | 14.09 |

### By DTE bucket

| Index | Trial | DTE bucket | n | Net | PF |
|---|---|---|---|---|---|
| NIFTY | itm | DTE 11-20 | 168 | +18.98 | 5.48 |
| NIFTY | itm | DTE 21+ | 229 | +39.02 | 18.58 |
| NIFTY | itm | DTE 3-10 | 124 | +19.09 | 4.13 |
| NIFTY | pct1 | DTE 11-20 | 168 | +21.61 | 8.57 |
| NIFTY | pct1 | DTE 21+ | 229 | +49.13 | 67.20 |
| NIFTY | pct1 | DTE 3-10 | 124 | +18.17 | 3.80 |
| BANKNIFTY | itm | DTE 11-20 | 155 | +15.54 | 2.43 |
| BANKNIFTY | itm | DTE 21+ | 224 | +48.27 | 8.56 |
| BANKNIFTY | itm | DTE 3-10 | 136 | +29.40 | 4.34 |
| BANKNIFTY | pct1 | DTE 11-20 | 155 | +21.41 | 3.70 |
| BANKNIFTY | pct1 | DTE 21+ | 224 | +62.32 | 17.68 |
| BANKNIFTY | pct1 | DTE 3-10 | 136 | +29.69 | 4.50 |

### By entry delta

| Index | Trial | entry delta | n | Net | PF |
|---|---|---|---|---|---|
| NIFTY | itm | 0.45-0.60 | 503 | +28.63 | 8.73 |
| NIFTY | itm | delta >= 0.60 | 18 | +5.08 | 1.80 |
| NIFTY | pct1 | 0.45-0.60 | 195 | +27.65 | 9.95 |
| NIFTY | pct1 | delta < 0.45 | 220 | +45.49 | 24.45 |
| NIFTY | pct1 | delta >= 0.60 | 106 | +16.36 | 5.09 |
| BANKNIFTY | itm | 0.45-0.60 | 509 | +33.80 | 5.04 |
| BANKNIFTY | itm | delta >= 0.60 | 6 | +2.43 | 1.29 |
| BANKNIFTY | pct1 | 0.45-0.60 | 151 | +32.21 | 5.22 |
| BANKNIFTY | pct1 | delta < 0.45 | 298 | +50.71 | 10.00 |
| BANKNIFTY | pct1 | delta >= 0.60 | 66 | +20.31 | 4.48 |

Realised intraday IV change on signal days from the recorded chains (prereg diagnostic 6): not in this run. The chain archive is on the VM, not in this repo's data cache; it is a separate read.

---

*Hand-written after reading the tables above (2026-12-12).*

## Verdict

### Graded result: PASS on all four cells. NIFTY pct1 and BANKNIFTY pct1 advance to forward paper

That is the pre-registered verdict, and it stands. Both indices passed on both trials, so the rule picks the trial with the higher discovery Sharpe; on each index that is the ~1%-premium strike.

### The pass comes from the pricing assumption, not the signal

- **The IV assumption carries most of the gross.** The graded pricing buys at the D−1 settlement IV − 1.5 vol points and sells at that IV, so it models IV rising 1.5 points in every trade. In the decomposition, that term is worth **+24 to +31 bps per trade**, against **+4 to +9 bps** from the index move itself. A stopped trade loses about 25 bps on the index and still shows only −4 to −18 bps net.
- **The breakdowns point the same way.** The biggest "profits" are where vega per unit of delta is largest: DTE 21+ (+39 to +62 bps) and delta < 0.45 (+45 to +51). Graded PFs of 4–16 and t of 6–11 are the assumption, not the rule.
- **Under neutral pricing (flat IV, or −1.5 on both sides), every cell passes G1–G4 and fails only G5:**

| Cell | Disc. PF | Disc. Sharpe | Beats placebo by | 2024–26 net | DSR |
|---|---|---|---|---|---|
| NIFTY itm | 1.35–1.38 | 0.77–0.83 | ~3.2 bps | **+0.4 to +0.9** | 0.13–0.17 |
| NIFTY pct1 | 1.39–1.43 | 0.84–0.90 | ~3.3 bps | **+0.6 to +1.0** | 0.17–0.22 |
| BANKNIFTY itm | 1.43–1.45 | 0.87–0.91 | ~3.6 bps | **+6.7 to +7.2** | 0.37–0.40 |
| BANKNIFTY pct1 | 1.50–1.53 | 0.95–1.00 | ~4.5 bps | **+6.7 to +7.3** | 0.45–0.50 |

  - **NIFTY: 2024–26 is about zero.** The index move alone is +1.21 bps gross (t 0.50).
  - **BANKNIFTY is the one result worth watching.** On the index alone it made +10.32 bps in discovery (t 2.05) and +6.39 bps in 2024–26 (t 1.93).
- **Under B2's exit-side penalty, everything fails.** At −0.5 vol points, 2024–26 is negative on all four cells; at −1.5 it is −17 to −25 bps.

**The real result therefore turns on one number: how IV moves from entry to exit on signal days.** A modelled 1.5 vol points swings each trade by about 25 bps per unit of delta, more than the index edge. Forward paper on live quotes measures it directly.

### What the signal does and does not do
- **The trade times beat the time-matched placebo** (random sessions, same year, same clock time) by about 3–4.5 bps under every pricing. So it does pick better days than random.
- **It does not beat random times on its own days.** The same-session placebo's 95th percentile (+35.6 to +58.0 bps graded) is above the real mean in every cell. Whatever edge exists comes from **which days** the rule picks (65–70% of signals close by 10:00, on strong opens), not from when in the day it enters.
- **Most of the profit is in trades held to 15:15**, while stop exits lose. This is the same selection effect seen in ATR-VWAP: a trade reaches 15:15 only if nothing closed it earlier.

### The audit gap is closed
With the user's v1 definition (entry at the signal close, exit on a Supertrend flip or at 15:15, expiry days kept, signal closes 09:20–14:45), our engine gives:
- NIFTY: +5.17 bps (t 2.78) against the audit's +7.10.
- BANKNIFTY: +8.61 bps (t 3.00) against the audit's +10.32.

The rest of the gap probably comes from trade counts (ours 740/709 against the audit's 448/512) and from data. The 2024–26 gross is +4.07 / +2.98 bps, in line with the audit's +3.6 to +4.0.

### Next steps (Claude's proposal; nothing is built yet)
1. **Measure the IV move before building the paper job.** Read the recorded option chains on the VM (2026-07 onward): on each signal day, the IV change of the chosen strike from entry to exit, against the D−1 settlement IV. This replaces the assumption with data and says which row of the sensitivity table to believe. It is a diagnostic, not a new trial.
2. **Forward paper, 1 lot, NIFTY pct1 and BANKNIFTY pct1** (as pre-registered), on live option quotes with real bid/ask fills, in the ledger (who=system, paper), with a 15:15 hard flat. Review after 40 closed trades per cell on G1, G2 and G4.
   - Expectation, set from the neutral rows: NIFTY about 0, BANKNIFTY about +7 bps per unit of delta, before the real IV path.
   - Real money needs that review and the user's go-ahead.
3. **No re-tune on 2019–26.** If paper fails, the next round is drawn from the diagnostics above (day selection, BANKNIFTY only), as a new pre-registration.

**Not done in this run:** prereg diagnostic 6 (realised IV change from the recorded chains), which is item 1 above. Trades without a price were placebo trades only (no ITM or 1% strike in the cached strike range); every real trade was priced.

---

## Diagnostic 6: the real IV path from the recorded chains (added 2026-12-12, after the verdict; reported, not graded)

**Source:** the VM's minute option chains, 17 usable sessions from 2026-10-01 to 2026-12-11. Script: `research/st_rsi/chain_iv.py`; output: `research/st_rsi/chain_iv_2026-12-12.txt`. IV is computed from bid/ask mids, with the forward from put-call parity.
- **BANKNIFTY** uses the rule's own monthly.
- **NIFTY** uses the farther recorded weekly (7–13 DTE) as a proxy, because the recorder keeps no NIFTY monthly.

### What the real IV did

| | Graded assumption | Measured |
|---|---|---|
| D−1 settlement → IV at 09:30 (BANKNIFTY, 5 sessions) | −1.5 | **+0.45** vol pts (open above settlement) |
| Entry → 15:15, entries every 5 min 09:30–13:30 (NIFTY, 797 entries) | +1.5 | **−0.34** (−0.47 when the index rose) |
| Entry → 15:15 (BANKNIFTY, 782 entries) | +1.5 | **−0.21** (−0.26 when the index rose) |
| The rule's own trades on recorded days (6 priced) | +1.5 | −0.36 to +0.51, typically −0.1 to −0.4 |

- **Fitted lines (IV change in vol points against the index move in %):**
  - NIFTY: −0.33 − 0.16 × move.
  - BANKNIFTY: −0.21 − 0.08 × move.
- **What it means:** IV drifts down during the session and falls more when the index rises. That is the usual spot–vol relationship, and it works against a long call on an up-move. The graded pricing assumed the opposite sign.

### The 2019–26 trades re-priced with the measured path
Entry is priced at the D−1 settlement IV, and the exit at that IV plus the fitted change. This is an estimate, not a gate.

| Cell | Discovery net | PF | Sharpe | 2024–26 net | PF |
|---|---|---|---|---|---|
| NIFTY itm | +0.06 | 1.00 | +0.01 | **−4.96** | 0.69 |
| NIFTY pct1 | −0.63 | 0.97 | −0.09 | **−5.23** | 0.68 |
| BANKNIFTY itm | +7.04 | 1.27 | +0.59 | **+3.31** | 1.19 |
| BANKNIFTY pct1 | +7.35 | 1.28 | +0.60 | **+2.87** | 1.17 |

### Limits
- The data covers 17 sessions in one regime (Oct–Dec 2026), and applying the fit back to 2019 is an extrapolation.
- NIFTY is a weekly proxy.
- The 09:30 gap read has 5 sessions.
- Even so, the sign is consistent on almost every day. Fourteen of 17 day-level means are negative for each index, and **none is close to +1.5**.

### Reading
- **The graded PASS is not supported by the measured IV path.**
- **NIFTY is expected to lose on options** (about −5 bps per unit of delta in 2024–26).
- **BANKNIFTY keeps a thin positive estimate** (about +3 bps in 2024–26, PF about 1.18). That is a marginal edge, below what real capital needs.

The pre-registered consequence stands: forward paper for NIFTY pct1 and BANKNIFTY pct1 on live quotes, which is where this gets decided. The expectation going in is NIFTY negative and BANKNIFTY marginal.

## Diagnostic 7: TradingView replication, BANKNIFTY (user's Pine script and trade list, 2026-12-13)

The user's TradingView strategy (same rules, traded on the spot index, 75 qty, commission 0.0175% per side, process_orders_on_close) ran 13 Nov 2025 to 11 Dec 2026: 86 trades, net Rs 1,18,524. Compared with this engine up to 30 Nov 2026, the end of our data:

- **Signals:** this engine fires on all 83 TradingView trade days in range, 79 of them at the same bar. It also fires on 2 days TradingView skips (2025-11-19, 2026-11-12). On both days the close was only a few points above R1, and TradingView takes R1 from official daily bars, not 5m bars.
- **Spot P&L on the 83 shared days:** TradingView gross +6.70 bps per trade; this engine's exit walk +7.98 bps.
- **The gap comes from:**
  - one stop missed by 0.7 points (2026-06-09: TradingView stopped at -223 pts, this engine held to +483);
  - TradingView's 15:15 exit filling at the 15:15 bar's close, 15:20, five minutes after ours.
- **Prereg rules that differ from the Pine script:**
  - the 09:25 bar (close 09:30) may signal;
  - expiry days are skipped (1 in range, 2026-10-27).
- The TradingView result matches the spot reference table above (BANKNIFTY 2024-26 gross +6.39 bps, net +2.89 at 3.5 bps). It is a spot/futures-like result. The options grading differs because premium decay, IV and spread cost more than the 3.5 bps the Pine commission charges.
- The TradingView equity was Rs -1.46 lakh on 21 Oct 2026. Seven November trades took it positive.

## Diagnostic 8: NIFTY TradingView replication, and v2 on real futures bars (2026-12-13)

**NIFTY, user's TradingView list (10 Nov 2025 - 30 Nov 2026):**
- TradingView has 76 trades; this engine signals on 74 of those days, 71 at the same bar.
- Days on one side only: TradingView 2026-01-28 and 2026-05-07; this engine 2026-07-30.
- Spot gross per trade on the shared days: TradingView +0.09 bps, this engine +0.71. TradingView net Rs -58,695.
- The NIFTY/BANKNIFTY split is real, not a replication error. v2 spot gross by year for NIFTY: 2024 +5.98, 2025 +0.22, 2026 -2.53.

**v2 on front-month futures** (`data_cache/futvol_5m`, Fyers continuous 5m):
- Signals come from the index, as frozen. Entry is the next futures bar open. Stop, trail, flip and 15:15 are walked on futures bars, with index-ATR distances.
- Costs are the futures charges from `core/pairs/costs.py`: STT on the sell leg 0.0125% -> 0.02% from 2024-10-01 -> 0.05% from 2026-04-01. Slippage is 1 bp in, 1 bp out, 2 bps on stops.
- The "then" column uses the charges in force on the trade date.

| Index | Period | n | Gross | Net, 2026 costs | PF, 2026 costs | Net, costs then |
|---|---|---|---|---|---|---|
| NIFTY | 2019-23 | 336 | +9.16 | +0.72 | 1.04 | +4.47 |
| NIFTY | 2024-26 | 185 | +1.14 | -7.15 | 0.59 | -4.75 |
| BANKNIFTY | 2019-23 | 306 | +11.50 | +3.00 | 1.10 | +6.75 |
| BANKNIFTY | 2024-26 | 209 | +5.17 | -3.10 | 0.84 | -0.79 |

- **Cost per round trip:** about 5.9 bps in charges since the April 2026 STT rise, plus 2-3 bps slippage.
- **The TradingView script's 0.0175% a side (3.5 bps)** is close to the pre-April 2026 charges, before slippage.
- **Conclusion:** at 2026 costs, v2 on futures fails G1 in discovery on both indices and is negative in 2024-26. This is a reported diagnostic on years already read, not a graded trial.
