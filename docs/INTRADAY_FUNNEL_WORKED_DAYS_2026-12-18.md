# Intraday funnel: worked days (step 2, discovery period only)

Five first-of-day triggers per side from 2019–2024, one per year, picked with seed 20261218 before any price was looked at. The rule: `core/ops/intraday_watch.py` (pool, arm, trigger), exits and fills from `research/intraday_funnel/engine.py`. Option prices are real ICICI Breeze 1-minute trades. **Bid-ask is provisional: 1.5% of premium on every fill** (the 5-session calibration replaces it). Charges at 2026 rates. R = net ÷ the debit paid (the spread's maximum loss). Check each day against the chart.

## 2019-03-18 HINDPETRO LONG

- **Pool:** a breakout 0 session(s) before D on 1.97x volume.
- **Trigger:** the 09:35 5-minute bar, close 189.13, VWAP 187.84, RVOL 1.85, RSI 73.6; ATR 6.26.
- **Entry:** 09:40 open 189.13 (unadjusted 283.69). Stop 187.56.
- **Exit:** stop on the 10:15 bar (close), stock 187.565.
- **Options:** 2019-03-28 CE, lot 2100 (bhavcopy 2019-03-15). Entry prices (first traded minute of the 09:40 bar): 290: 5.2.
- **No structure:** no strike pair fits the Rs 5,000 cap with a debit at most half the width (or no option prints at entry). No trade.

## 2020-12-03 ONGC LONG

- **Pool:** a breakout 0 session(s) before D on 2.06x volume.
- **Trigger:** the 10:15 5-minute bar, close 86.6, VWAP 86, RVOL 2.17, RSI 71.4; ATR 2.8.
- **Entry:** 10:20 open 86.55 (unadjusted 86.55). Stop 85.85.
- **Exit:** eod on the 15:10 bar (close), stock 88.75.
- **Options:** 2020-12-31 CE, lot 7700 (bhavcopy 2020-12-02). Entry prices (first traded minute of the 10:20 bar): 87: 4.35, 88: 3.85, 89: —, 90: 3.15.
- **No structure:** no strike pair fits the Rs 5,000 cap with a debit at most half the width (or no option prints at entry). No trade.

## 2021-02-24 TATACHEM LONG

- **Pool:** a breakout 0 session(s) before D on 1.86x volume.
- **Trigger:** the 11:05 5-minute bar, close 670.2, VWAP 659.12, RVOL 1.37, RSI 73.2; ATR 23.58.
- **Entry:** 11:10 open 670.6 (unadjusted 670.6). Stop 664.71.
- **Exit:** eod on the 11:40 bar (close), stock 666.85.
- **Options:** 2021-03-25 CE, lot 2000 (bhavcopy 2021-02-23). Entry prices (first traded minute of the 11:10 bar): 680: 38.05, 690: 32.6, 700: 30.5.
- **No structure:** no strike pair fits the Rs 5,000 cap with a debit at most half the width (or no option prints at entry). No trade.

## 2022-09-13 NAVINFLUOR LONG

- **Pool:** a breakout 0 session(s) before D on 4.16x volume.
- **Trigger:** the 11:25 5-minute bar, close 4768.45, VWAP 4718.44, RVOL 3.95, RSI 72.3; ATR 128.08.
- **Entry:** 11:30 open 4768.45 (unadjusted 4768.45). Stop 4736.43.
- **Exit:** stop on the 11:55 bar (close), stock 4736.43.
- **Options:** 2022-09-29 CE, lot 225 (bhavcopy 2022-09-12). Entry prices (first traded minute of the 11:30 bar): 4800: 159.95, 4850: 142.6, 4900: 121.5, 4950: 99.5.
- **Spread:** buy 4800 / sell 4850, debit 21.89 a share = Rs 4,925 at risk.
- **Exit prices:** long 136.0 (11:59), short 122.45 (11:58).
- **Result:** gross -12.21 a share, charges 0.851, net -13.07 = **Rs -2,940, -0.60 R**.

| Bar | O | H | L | C | ST |
|---|---|---|---|---|---|
| 11:25 | 4759 | 4771 | 4754.95 | 4768.45 | up |
| 11:30 | 4768.45 | 4789.9 | 4766 | 4786 | up |
| 11:35 | 4786 | 4790 | 4772.55 | 4779.3 | up |
| 11:40 | 4779.3 | 4779.6 | 4762.5 | 4766 | up |
| 11:45 | 4765.95 | 4776 | 4765.7 | 4773 | up |
| 11:50 | 4773 | 4773 | 4756 | 4756 | up |
| 11:55 | 4756 | 4760.35 | 4724.5 | 4728.05 | down |

## 2023-09-08 PETRONET LONG

- **Pool:** a breakout 0 session(s) before D on 2.76x volume.
- **Trigger:** the 09:35 5-minute bar, close 252.05, VWAP 251.1, RVOL 4.53, RSI 71.5; ATR 5.2.
- **Entry:** 09:40 open 252 (unadjusted 252). Stop 250.70.
- **Exit:** stop on the 09:40 bar (close), stock 250.7.
- **Options:** 2023-09-28 CE, lot 3000 (bhavcopy 2023-09-07). Entry prices (first traded minute of the 09:40 bar): 252.5: 6.6, 255: 5.5, 257.5: 4.65.
- **No structure:** no strike pair fits the Rs 5,000 cap with a debit at most half the width (or no option prints at entry). No trade.

## 2020-03-24 TITAN SHORT

- **Pool:** a breakdown 0 session(s) before D on 1.7x volume.
- **Trigger:** the 09:30 5-minute bar, close 745.5, VWAP 785.58, RVOL 2.4, RSI 28.8; ATR 68.89.
- **Entry:** 09:35 open 745.65 (unadjusted 745.65). Stop 762.87.
- **Exit:** stop on the 10:00 bar (close), stock 762.872.
- **Options:** 2020-04-30 PE, lot 750 (bhavcopy 2020-03-23). Entry prices (first traded minute of the 09:35 bar): 740: —, 720: —, 700: —.
- **No structure:** no strike pair fits the Rs 5,000 cap with a debit at most half the width (or no option prints at entry). No trade.

## 2021-05-10 DABUR SHORT

- **Pool:** a breakdown 0 session(s) before D on 3.55x volume.
- **Trigger:** the 09:30 5-minute bar, close 523.5, VWAP 526.7, RVOL 3.37, RSI 29.0; ATR 10.65.
- **Entry:** 09:35 open 523.5 (unadjusted 523.5). Stop 526.16.
- **Exit:** flip on the 12:30 bar (open), stock 523.9.
- **Options:** 2021-05-27 PE, lot 1250 (bhavcopy 2021-05-07). Entry prices (first traded minute of the 09:35 bar): 520: 8.95, 515: 7.2, 510: 5.7.
- **Spread:** buy 520 / sell 510, debit 3.47 a share = Rs 4,337 at risk.
- **Exit prices:** long 8.1 (12:30), short 4.85 (12:31).
- **Result:** gross -0.41 a share, charges 0.042, net -0.46 = **Rs -570, -0.13 R**.

| Bar | O | H | L | C | ST |
|---|---|---|---|---|---|
| 09:30 | 525.5 | 526.1 | 523.45 | 523.5 | down |
| 09:35 | 523.5 | 523.5 | 521 | 523 | down |
| 09:40 | 522.95 | 523.35 | 522.5 | 523 | down |
| 09:45 | 523 | 523 | 522.25 | 522.95 | down |
| 09:50 | 523 | 523 | 522.5 | 522.7 | down |
| 09:55 | 522.7 | 523 | 521.75 | 522.75 | down |
| 10:00 | 522.6 | 523 | 522 | 523 | down |
| 10:05 | 522.75 | 523 | 521.75 | 522.7 | down |
| 10:10 | 522.35 | 523 | 522.2 | 522.35 | down |
| 10:15 | 522.2 | 522.8 | 521.6 | 522.05 | down |
| 10:20 | 522.2 | 522.85 | 522.1 | 522.3 | down |
| 10:25 | 522.3 | 522.8 | 522.1 | 522.65 | down |
| 10:30 | 522.65 | 522.8 | 522.45 | 522.6 | down |
| 10:35 | 522.65 | 522.95 | 522.2 | 522.4 | down |
| 10:40 | 522.4 | 522.55 | 519.3 | 520.6 | down |
| 10:45 | 520.45 | 520.85 | 520.1 | 520.3 | down |
| 10:50 | 520.5 | 520.65 | 519.5 | 520.35 | down |
| 10:55 | 520.35 | 520.55 | 519.4 | 519.85 | down |
| 11:00 | 519.85 | 520.55 | 519.55 | 520.55 | down |
| 11:05 | 520.55 | 520.65 | 520.05 | 520.35 | down |
| 11:10 | 520.35 | 521 | 520.2 | 520.9 | down |
| 11:15 | 520.9 | 521 | 520.55 | 521 | down |
| 11:20 | 521 | 521.05 | 520.5 | 521 | down |
| 11:25 | 521 | 521.05 | 520.7 | 520.7 | down |
| 11:30 | 520.7 | 520.7 | 519.8 | 520.2 | down |
| 11:35 | 520.2 | 521 | 520 | 521 | down |
| 11:40 | 521 | 522.1 | 520.75 | 521.85 | down |
| 11:45 | 521.9 | 522.6 | 521.55 | 522.55 | down |
| 11:50 | 522.45 | 522.5 | 521.75 | 522 | down |
| 11:55 | 522.1 | 522.25 | 521.85 | 522 | down |
| 12:00 | 522 | 522.35 | 521.8 | 522.25 | down |
| 12:05 | 522.25 | 522.5 | 522 | 522.4 | down |
| 12:10 | 522.4 | 522.9 | 522.3 | 522.8 | down |
| 12:15 | 522.8 | 522.85 | 521.7 | 522 | down |
| 12:20 | 521.9 | 522.65 | 521.6 | 522.55 | down |
| 12:25 | 522.55 | 523.9 | 522.5 | 523.85 | up |
| 12:30 | 523.9 | 524 | 523.5 | 523.6 | up |

## 2022-12-19 TATACHEM SHORT

- **Pool:** a breakdown 0 session(s) before D on 2.11x volume.
- **Trigger:** the 09:25 5-minute bar, close 971.15, VWAP 978.23, RVOL 4.88, RSI 16.7; ATR 23.49.
- **Entry:** 09:30 open 970.6 (unadjusted 970.6). Stop 976.47.
- **Exit:** stop on the 09:30 bar (close), stock 976.472.
- **Options:** 2022-12-29 PE, lot 500 (bhavcopy 2022-12-16). Entry prices (first traded minute of the 09:30 bar): 960: 17.5, 940: 11.05.
- **Spread:** buy 960 / sell 940, debit 6.88 a share = Rs 3,439 at risk.
- **Exit prices:** long 13.4 (09:34), short 8.05 (09:34).
- **Result:** gross -1.85 a share, charges 0.075, net -1.93 = **Rs -963, -0.28 R**.

| Bar | O | H | L | C | ST |
|---|---|---|---|---|---|
| 09:25 | 976.75 | 976.75 | 968.8 | 971.15 | down |
| 09:30 | 970.6 | 980.1 | 970.15 | 980.05 | down |

## 2023-01-25 JKCEMENT SHORT

- **Pool:** a breakdown 0 session(s) before D on 2.13x volume.
- **Trigger:** the 10:00 5-minute bar, close 2646, VWAP 2657.23, RVOL 1.34, RSI 28.7; ATR 79.07.
- **Entry:** 10:05 open 2648.95 (unadjusted 2648.95). Stop 2668.72.
- **Exit:** stop on the 11:45 bar (close), stock 2668.72.
- **Options:** 2023-02-23 PE, lot 250 (bhavcopy 2023-01-24). Entry prices (first traded minute of the 10:05 bar): 2600: —, 2550: —.
- **No structure:** no strike pair fits the Rs 5,000 cap with a debit at most half the width (or no option prints at entry). No trade.

## 2024-08-05 ACC SHORT

- **Pool:** a breakdown 1 session(s) before D on 2.54x volume.
- **Trigger:** the 11:15 5-minute bar, close 2359.1, VWAP 2402.49, RVOL 1.41, RSI 20.0; ATR 72.59.
- **Entry:** 11:20 open 2359.1 (unadjusted 2359.1). Stop 2377.25.
- **Exit:** stop on the 11:45 bar (close), stock 2377.25.
- **Options:** 2024-08-29 PE, lot 300 (bhavcopy 2024-08-02). Entry prices (first traded minute of the 11:20 bar): 2340: 67.0, 2320: 59.85, 2300: 43.2, 2280: 45.0, 2260: 39.55.
- **Spread:** buy 2340 / sell 2320, debit 9.05 a share = Rs 2,716 at risk.
- **Exit prices:** long 56.65 (11:49), short 49.05 (11:49).
- **Result:** gross -3.04 a share, charges 0.354, net -3.39 = **Rs -1,018, -0.38 R**.

| Bar | O | H | L | C | ST |
|---|---|---|---|---|---|
| 11:15 | 2378.3 | 2379.9 | 2355.55 | 2359.1 | down |
| 11:20 | 2359.1 | 2360.75 | 2352 | 2356.4 | down |
| 11:25 | 2356.3 | 2373.05 | 2355.25 | 2368.05 | down |
| 11:30 | 2367.2 | 2370.8 | 2361 | 2361.45 | down |
| 11:35 | 2364 | 2365.5 | 2358.55 | 2364.6 | down |
| 11:40 | 2364.6 | 2376.95 | 2364.3 | 2372.15 | down |
| 11:45 | 2373.1 | 2379.65 | 2370.3 | 2378.15 | down |

## Summary

| Day | Stock | Side | Exit | R | Rs |
|---|---|---|---|---|---|
| 2019-03-18 | HINDPETRO | long | stop | — | no trade |
| 2020-12-03 | ONGC | long | eod | — | no trade |
| 2021-02-24 | TATACHEM | long | eod | — | no trade |
| 2022-09-13 | NAVINFLUOR | long | stop | -0.60 | -2,940 |
| 2023-09-08 | PETRONET | long | stop | — | no trade |
| 2020-03-24 | TITAN | short | stop | — | no trade |
| 2021-05-10 | DABUR | short | flip | -0.13 | -570 |
| 2022-12-19 | TATACHEM | short | stop | -0.28 | -963 |
| 2023-01-25 | JKCEMENT | short | stop | — | no trade |
| 2024-08-05 | ACC | short | stop | -0.38 | -1,018 |

Ten days are a check of the machinery, not a result: nothing is graded from them.

## What the ten days show (read before the full run)

1. **Six of ten had no trade, and none of the six was a bug.**
   - **The Rs 5,000 cap against big lots (3 days):**
     - ONGC, lot 7,700: the 87/90 spread costs 1.31 a share, Rs 10,100.
     - TATACHEM 2021, lot 2,000: the 680/700 spread costs about 8.6 a share, Rs 17,200.
     - PETRONET, lot 3,000: the 252.5/257.5 spread costs Rs 6,400.

     In each case the narrower pairs cost more than half their width. The rule works as written. Its consequence is that low-priced, large-lot stocks are mostly untradeable at one lot inside Rs 5,000. The live watcher behaves the same way: it reports "no structure, skip".
   - **Only one strike within 1.5 ATR (HINDPETRO 2019):** no pair is possible.
   - **No option traded all day (2):**
     - TITAN 2020-03-24: an April put. The March expiry was under 3 days away, and the bhavcopy shows 0 contracts traded.
     - JKCEMENT 2023-01-25: 0 contracts at both strikes in the bhavcopy.

     Breeze is right; these trades could not have been done.
2. **The full run will report the no-structure share by year, lot value and price bucket.** It is likely to be large (here 4 of 10) and is part of the result: it sets how many alerts are tradeable at all.
3. **2021-02-24 TATACHEM:** NSE halted trading from 11:40 that day (the outage), so the day's last bar is 11:40. The engine exits on the last bar. This is noted, not fixed.
4. **All four trades lost between 0.13 R and 0.60 R.** Three were stopped within 30 to 90 minutes. This is a check of the machinery and is not graded.

