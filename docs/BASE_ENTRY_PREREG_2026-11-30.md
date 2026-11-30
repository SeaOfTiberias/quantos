# Base entry and turnaround: pre-registration (DRAFT, 2026-11-30)

**Status: SIGNED OFF by the user 2026-11-30 (evening, "go ahead"), with every [closed] item as written.** No code, no data check, no P&L yet. Research only: trading is paused (2026-11-02); Claude's paper calls (2026-11-30) are separate and unaffected. Rules from the user (2026-11-30), with the gaps closed below and every closure marked **[closed]** so it can be checked against the user's wording.

## Question

The user's observation: entries at a high or a 52-week-high crossing get sold into. LAURUSLABS in April 2026 suggests a better place: **inside a base, in an uptrend, before the breakout**, when momentum and volume start turning (pivots tightening, RSI and CCI turning up, OBV rising).

Three claims, tested once:

- **H1 (Arm 1, base):** buying a Stage-2 base on a volume trigger, inside the base, earns money after costs and beats buying the same stocks on ordinary uptrend days.
- **H2 (confluence):** within Arm 1, entries with the RSI/CCI/OBV confluence beat entries without it. This is the ablation: it shows whether the indicators add anything or the base does all the work.
- **H3 (Arm 2, turnaround):** after a 40% fall, buying the first confirmed higher low earns money after costs and beats buying the same fallen stocks on other days.

**Prior evidence, stated up front:**
- The breakout family failed its cost bar here: S7-3 Darvas, and the ATR-stop and trailing variants once fills were realistic.
- Fable's 2026-07-21 review: VCP and Stage strategies inherit Darvas's weakness.
- RSI/CCI as stand-alone filters went 0 for 8 (2026-11-07).

This test differs in where it enters (inside the base, not at the high) and in using the indicators only as confirmation, measured by H2.

## Data and universe

- **Bars:** the L1 store on the VM (3,839 symbols, daily OHLCV, adjusted, including stocks no longer listed).
- **Universe at each bar:** the AMFI top 500 by market cap in force on that date (list H1 from August, H2 from the following February, as in E4). The AMFI lists start at 2017H2, so **entries run 2018-02-01 to 2026-10-31**.
- **Survivorship:** residual only, for stocks whose bars are missing from the store. Both controls share the same universe, so the comparisons (H1 excess, H2, H3 excess) are less exposed than the raw means.
- **Halves:** entries before 2022-07-01, and from 2022-07-01.
- **Costs:** the stressed delivery cost model already used by the playbook S8 test (`STRESSED_COST_MODEL`, `scripts/backtest_darvas_box_width.py`), applied to every trade.
- **Unit:** net R per trade, where R = entry − initial stop.

**Indicator definitions** (as on the user's charts):
- SMA = simple moving average. RSI(14) = Wilder's.
- CCI(34) on typical price (H+L+C)/3.
- OBV is cumulative from the first bar.
- MA(21) of RSI and MA(52) of CCI are SMAs.
- ATR(14) = Wilder's.

Everything is computed from bars up to and including the signal bar t; nothing uses t+1 or later.

## Arm 1: Stage-2 base (the user's rules)

On signal bar t, all of:

1. **Trend:** C(t) > SMA200(t) **and** SMA200(t) > SMA200(t−20).
2. **Base:**
   - **[closed]** The base high H is the most recent confirmed swing high: a high with 5 lower highs on each side, so it is confirmed 5 bars after it prints.
   - No close above H since that bar.
   - t is at least **20 sessions** after the swing-high bar.
   - Base low L = the lowest low from the swing-high bar to t−1.
   - **Depth (H − L) / H ≤ 22%.**
3. **Tightening (VCP):** the high-low range of the 10 bars t−10 … t−1 is **< 50% of (H − L)**. **[closed]** The window excludes the trigger bar, so the trigger can't widen its own range.
4. **Volume dry-up:** mean volume over t−10 … t−1 **< 0.85 × SMA50(volume) at t−1**.
5. **Trigger bar t:**
   - volume(t) **> 1.25 × SMA50(volume) at t−1**;
   - the close in the **top 35%** of the bar's range, i.e. (C − L)/(H − L) ≥ 0.65 on bar t, with H > L;
   - **[closed]** "inside or at the upper edge of the base" = C(t) ≤ H. A close above H is a breakout and is not this setup.

**Trade [closed: the user's rules give no stop or exit]:**
- **Entry:** the open of t+1.
- **Initial stop:** the lowest low of t−10 … t (the contraction low) minus 0.1 × ATR(14). If the t+1 open is at or below the stop, there is no trade (counted).
- **Exit:** see "Exits (all arms)".
- **One position per stock at a time.** A trigger while that stock is already held is ignored. A new trade is allowed after an exit.

### Confluence layer (the user's rules; H2 splits Arm 1 trades on it)

A base trade is "with confluence" if, at t:

- RSI(14) > MA21(RSI) **and** 45 ≤ RSI(14) ≤ 62;
- CCI(34) > MA52(CCI) **and** −20 ≤ CCI(34) ≤ +100;
- **[closed]** "within 3 bars of each other": the most recent upward cross of RSI over its MA and the most recent upward cross of CCI over its MA are both at or before t, and at most **3 bars apart**;
- OBV(t) > EMA20(OBV)(t).

Every other Arm 1 trade is "without confluence".

## Arm 2: deep-drawdown turnaround (the user's rules)

On signal bar t, all of:

1. **Drawdown:**
   - **[closed]** Some bar d in t−60 … t has a low ≤ 0.60 × the highest high of the 252 sessions before d (a 40% fall from the 52-week high).
   - The user's 52-week window replaces the 3-year one I first suggested.
2. **Bullish CHoCH:**
   - The daily structure from the map's own code (`core/market_map/structure.run` on bars up to t, the same k as the map's daily layer) records a change of character upward **confirmed at t**, after a higher low.
   - The structure is recomputed on bars up to t, so a later bar cannot move the swing points.
3. **C(t) > SMA50(t).**

**Trade:**
- **Entry:** the open of t+1.
- **Stop:** the higher-low pivot's low minus 0.1 × ATR(14).
- **No trade** if the open is at or below the stop. One position per stock.

## Exits (all arms) [closed: not in the user's rules]

This is the trailing exit discussed on 2026-11-30, fixed before any result:

1. **Stop:** if a bar opens beyond the stop, the exit is at the open; if it trades through the stop, the exit is at the stop.
2. **Break-even:** at a close ≥ entry + 1R, the stop moves to entry.
3. **Trail:**
   - After break-even, the stop rises to the most recent confirmed daily swing low (3 higher lows on each side) minus 0.1 × ATR(14).
   - It only ever rises.
4. **No profit target:** winners run until the trail hits.
5. **Time exit:** at the close of the 120th session after entry.
6. A trade still open when data ends is closed at the last close and flagged.

## Controls

- **C1 for H1 (ordinary uptrend days):**
  - For each Arm 1 trade, one bar on the same stock within ±60 sessions of t (seeded random, seed 20261130).
  - The bar must pass the trend rule (1), have no Arm 1 trigger within 5 sessions, and fall outside any held Arm 1 trade.
  - The trade is the same: entry at the next open, the same % stop distance, the same exits.
- **H2:** Arm 1 with confluence against Arm 1 without confluence. No extra trades.
- **C3 for H3 (fallen stocks on other days):**
  - For each Arm 2 trade, one bar on the same stock in the same drawdown window (within 60 sessions of the drawdown bar d), seeded.
  - The bar must have C > SMA50 and no CHoCH up confirmed within 10 sessions.
  - Same % stop distance and exits.
- **Unmatched trades:** a trade with no valid control bar is kept in its arm's mean and dropped from the excess. Counted.

## Verdict

Three claims, so the bar is **t ≥ 2.4** (one-sided 2.5% / 3, Bonferroni); **2.5 after amendment 2** (four claims). t is computed on **calendar-month means of entry** (trades in the same month share the market). A month needs ≥ 3 trades.

**H1 holds** only if all hold:
1. Arm 1 mean net R > 0, with t ≥ 2.4.
2. Mean net R > 0 in both halves.
3. Excess over C1 (trade net R minus its control's net R) > 0, with t ≥ 2.4.

**H2 holds** only if all hold:
1. Mean net R with confluence − mean net R without > 0. The t comes from the month-level differences: months that have both kinds of trade, ≥ 2 of each.
2. t ≥ 2.4.
3. The difference is > 0 in both halves.
4. **At least 100 confluence trades**, or H2 is reported **untestable**, not failed.

**H3 holds** only if all hold:
1. Arm 2 mean net R > 0, with t ≥ 2.4.
2. Mean net R > 0 in both halves.
3. Excess over C3 > 0, with t ≥ 2.4.

A claim that fails is reported as failed and not re-tuned. No other window, band, depth, volume multiple, stop or exit is tried in this round.

## Amendment 1 (2026-11-30, while coding, before any data check or P&L)

Two definitions, found while coding, where the signed text would not do what it says:

1. **The base high.**
   - "The most recent confirmed swing high" resets the base on every lower high inside it. A tightening base (VCP) makes exactly those lower highs, so Arm 1 could almost never trigger.
   - **Fixed:** the base high is the **highest** confirmed 5/5 swing high in the last 252 sessions with no close above it since.
   - A base below an older, unbroken peak therefore measures its depth from that peak. It usually fails the 22% rule, so it is not a Stage-2 base at the highs.
2. **"After a higher low" (Arm 2).**
   - The map's CHoCH up reports the protected low but does not require it to be higher than the bottom.
   - **Fixed:** the protected low must be above the lowest low from t−60 up to that bar. A V-bottom, whose protected low is the bottom itself, does not qualify.

Neither changes a threshold. Both are in the code (`scripts/measure_base_entry.py`) and its tests.

## Amendment 2 (2026-11-30, the user's choice, before any data check or P&L): Arm 1b and H4

**Why.** The worked case showed that Arm 1, as signed, never triggers on LAURUSLABS from January to May 2026, the case that inspired it:
- The base had no quiet 10-day contraction.
- The price climbed from ₹945 to ₹1,135 in early April on rising volume, so the "tight" and "dry-up" rules both failed.
- RSI and CCI did turn up inside the base, as the user marked.

Arm 1 is kept exactly as signed. Asked how to handle this, the user chose to **add an arm** rather than loosen Arm 1.

**Arm 1b**, on signal bar t:
- Arm 1's trend rule (1), and its base rule (2) with amendment 1.
- C(t) ≤ H: the close is still inside the base.
- The confluence layer's four conditions hold at t **and did not all hold at t−1**, so the trigger is the bar the confluence turns on.
- No tightening, dry-up or trigger-volume rules.
- Stop, exits, one position per stock: as Arm 1.
- Control C1b: as C1, using Arm 1b's own triggers.

**H4 (Arm 1b) holds** only if all hold:
1. Mean net R > 0, with t ≥ 2.5.
2. Mean net R > 0 in both halves.
3. Excess over C1b > 0, with t ≥ 2.5.

**The bar for every claim rises from 2.4 to 2.5** (Bonferroni over four claims).

**Worked case, before the data check:** LAURUSLABS Arm 1b fires on 2026-03-25 (close ₹1,023.50; RSI 52.7 over its MA 50.0; CCI 9 over −25). Entry is the next open; the stop is ₹932.50. The next setup, on 2026-04-02, is ignored while the first trade is held.

## Reported, not scored

- Trades per year and per arm; win rate; mean win and loss in R; median holding.
- The share reaching +1R; MFE and MAE in R; the 10 worst trades.
- Net R by year; a C1/C3 table by year.
- Exits by reason (stop, break-even, trail, time, data end).
- How often each Arm 1 rule removes candidates (a funnel from trend-only bars to triggers), so we can see which rule does the filtering.

## Before the run

1. **Code** (`scripts/measure_base_entry.py`), with unit tests on synthetic bars for every rule above: swing-high confirmation, the tightening and dry-up windows, the trigger bar, the confluence cross spacing, the drawdown window, the stop and gap fills, break-even and trail, and the time exit.
2. **Data check**, counts only, no P&L: candidates at each funnel step, trades per arm and per year, confluence trades (is H2 testable?), controls matched.
3. **Worked cases**, shown to the user before the run, mechanics only:
   - **LAURUSLABS, January to May 2026:** does Arm 1 trigger, on which bar, at what stop, and does the confluence hold?
   - **DEEPAKNTR, AURIONPRO, TEJASNET, EPACK:** would Arm 2 ever have bought them, when, and at what stop? These are cases the user named, as illustrations, not the test.
4. **The user signs off**, then the full measurement runs once. Results go to `docs/BASE_ENTRY_RESULTS_2026-11-30.md`, committed before they are reported.

Order of work (2026-11-30): this runs after the E4 falsification checks.

## Data check (2026-11-30, counts only, no P&L)

848 store symbols were ever in an AMFI top 500. Entries run 2018-02-01 to the store's last bar (2026-10-23).

| Arm | Trades | Controls matched | Per year (2018 → 2026) |
|---|---|---|---|
| Arm 1 (VCP base) | 1,501 (1,969 setups; one position per stock) | C1 1,493 | 109, 116, 96, 286, 83, 284, 267, 150, 110 |
| Arm 1 with confluence (H2) | 207, testable (≥ 100) | — | — |
| Arm 1b (base + confluence turning on) | 2,430 (4,325 setups) | C1b 2,408 | 158, 181, 147, 469, 166, 412, 492, 190, 215 |
| Arm 2 (turnaround) | 1,565 (1,715 setups) | C3 1,543 | 145, 229, 429, 55, 228, 129, 34, 192, 124 |

**Arm 1 funnel** (universe bars, first rule that fails):

| Rule | Bars |
|---|---|
| 1 trend | 545,708 |
| 2a no base high | 72,560 |
| 2b base < 20 sessions | 112,458 |
| 2c depth > 22% | 135,188 |
| 3 not tight | 56,777 |
| 4 no dry-up | 26,956 |
| 5a trigger volume | 32,925 |
| 5b close not in the top 35% | 2,779 |
| setup | 1,969 |

**Arm 2:** the CHoCH-up rule is the main filter. 8,298 CHoCH-up bars had no 40% drawdown; 943 had no higher low; 499 closed at or below the SMA50.

Skipped because the next open was at or below the stop: Arm 1 7, Arm 1b 1.

Arm 2 is concentrated in 2020 (429), and only 34 trades fall in 2024: turnarounds come in waves after market-wide falls. The monthly clustering of t is meant for that.
