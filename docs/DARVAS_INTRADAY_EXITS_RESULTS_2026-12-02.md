# Darvas entries, intraday exits, with and without pyramiding: results (2026-12-02)

Prereg: `docs/DARVAS_INTRADAY_EXITS_PREREG_2026-12-01.md` (3985b00). Code eae7d1c. Data check and worked trades 9db047e. One run on 2026-12-02 after the user's "run"; full output in `research/darvas_intraday/results_2026-12-02.txt`.

## Verdict: both arms FAIL. Not re-tuned.

| | Arm A (exits only) | Arm B (exits + pyramiding) |
|---|---|---|
| Trades (Bucket B) | 843 | 843 |
| Mean net R | +0.216 | +0.267 |
| t on monthly means (80 months) | 0.96 (needs 2.5): **FAIL** | 1.06: **FAIL** |
| Halves (to / from 2022) | +0.335 / +0.115: holds | +0.413 / +0.145: holds |
| At 2x costs | +0.186: holds | +0.236: holds |
| Random-entry placebo, same exits: median / 95th pct | +0.736 / +0.912: **FAIL** | +0.840 / +1.104: **FAIL** |
| Deflated Sharpe (N = 43) | 0.053: **FAIL** | 0.058: **FAIL** |

## Reported, not scored

- Mean net per trade on the starting notional: A +1.96% (+1.36% after 20% STCG on yearly gains); B +2.47% (+1.75%).
- Win rate A 57%, B 55%. Mean win / loss: A +1.16R / -1.02R; B +1.30R / -1.00R. Median 14 sessions held.
- Exits: lock 425, initial stop 337, box trail 73, data end 8.
- By entry year (A): 2018 -0.43R, 2019 -0.36, 2020 +0.92, 2021 +0.25, 2022 -0.10, 2023 +0.68, 2024 -0.07, 2025 -0.00, 2026 -0.04. The positive mean comes from 2020-21 and 2023; five of nine years are negative.
- Pyramiding adds +0.052R (+0.51%) per trade on the same trades, too little to change anything.
- The old daily ATR trail on the same trades with gap fills: -0.01% per trade. The 15-minute lock/box exits are better than that (+1.96%), but not significantly positive.
- All box widths (6,232 trades): A +0.354R, B +0.441R (not scored; no t or placebo computed).

## Reading

1. **The exits are better than the old trail, but the result is not distinguishable from noise** (t about 1 on 80 months), and it rests on three good years.
2. **Random entries on the same stocks in the same month, with the same exits, did better than the Darvas entries** (placebo median +0.74R against +0.22R). So the breakout day carries nothing extra. One likely reason the placebo is so high: the random session can fall before the breakout in the same month, so it rides the breakout move itself. That makes the placebo hard to beat, but criteria 1 and 5 fail without it.
3. Survivorship still flatters the absolute numbers: 20 delisted stocks could not be fetched.

## What does not happen

No other lock level, add size, trail or timeframe in this round. Darvas live paper executor and its frozen go/no-go are untouched. Trading stays paused.
