# Intraday level plan, with-trend, NIFTY and BANKNIFTY: results (2026-12-01)

**Run:** 2026-12-01 ~13:10 IST, once, as signed off with amendment 1 (6ccc7b0). Script `scripts/measure_intraday_level_plan.py`; output `research/intraday/intraday_full_run_2026-12-01.txt`. 5-minute index bars 2019-01 .. 2026-11; option-equivalent cost 0.06% of the index per trade. Research only; trading is paused.

## Verdict: FAIL (all five checks)

| Check | Result | Holds |
|---|---|---|
| 1. Mean net R > 0, t ≥ 2.5 | **−0.179 R** per trade (t −1.29, 47 months), 249 trades | no |
| 2. Each index > 0 | NIFTY −0.258 (124 trades), BANKNIFTY −0.100 (125) | no |
| 3. Both halves > 0 | −0.052 / −0.274 | no |
| 4. > 0 at 2× costs | −0.374 | no |
| 5. Beats the level placebo | real −0.179 vs placebo median −0.168, 95th percentile −0.059 | no |

**The levels carry nothing.**
- The same rule on levels shifted at random by up to ±0.5% does as well as the real levels (−0.168 against −0.179).
- Before costs the trades average about zero (gross R by year swings between −0.36 and +0.73).
- Costs and stops make it a loser. Exits: 108 stops, 105 at 15:15, 36 targets. Win rate is about 35%, and the mean win of about 1.1R is too small for that win rate.
- It is selective, about 1.3 trades per index per month, and still loses: 2024–25 are the worst years.

## Outcome

- The rule is reported as failed and **not re-tuned**: no other cluster width, stop, R:R, cutoff or confirmation.
- This is the fifth intraday direction rule to fail in this repo (after ORB 18 / 18b-entry, the trend-day filter, the 10:10 breakout), and the third pivot/CPR-based rule (after E4's pivot lane and the CCI + monthly CPR rule).
- The daily paper job (`scripts/intraday_plan.py`) is built and tested but **not switched on**. Sending a plan every morning from a rule that just failed would put an untradable signal in front of the user daily. Whether to run it as a labelled record anyway is the user's call.
