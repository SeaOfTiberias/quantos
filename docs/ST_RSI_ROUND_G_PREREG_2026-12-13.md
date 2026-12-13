# ST-RSI round G: trailing exits on the round F rule (tuning round). Pre-registration, 2026-12-13

**Kind:** a tuning round (CLAUDE.md, research discipline).
- The grid below is committed before any number is read. Every configuration counts as a trial in the deflated Sharpe.
- Results are labelled **"tuned"**.
- 2024–26 has been seen in round F, so there is no untouched holdout. The holdout is **forward paper from the day a pick is frozen**, and only with the user's go-ahead.

**Asked by the user (2026-12-13):** "did we try a trail exit?" → "yes".
- Round F (`docs/ST_RSI_ROUND_F_PREREG_2026-12-13.md`) has no stop, target or trail.
- The only trail tested so far was on v2, a different rule (5m, BB(20,1), modelled monthly options), so it does not carry over.

## The rule (round F, unchanged)

**Bars and entry:**
- NIFTY and BANKNIFTY, 3-minute index bars.
- Entry on a bar close when all four hold:
  - close > Supertrend(10,2) line;
  - RSI(14) > 70;
  - close > D−1 R1 pivot;
  - close > BB(20,2) upper.

**Exit and limits:**
- Exit: the first close < Supertrend, or 15:15.
- Entries 09:18–15:00, all days.
- Version A: 1 trade a day. Version B: up to 3, each after the previous index exit.

**Legs:** buy the current-week ATM CE, or sell the current-week ATM PE; 1 lot.

**Prices and costs:** real Breeze 1-minute option prices, 2026 charges, and the p75 half-spread, exactly as round F. The engine is the Strategy Builder (`core/builder/engine.py`), which reproduces all 8 round F cells exactly (`tests/acceptance/test_builder_parity.py`).

**Window:** 2019-04-01 .. 2026-11-27, as round F.
- 2019–23 is discovery.
- 2024–26 is seen.

**Cells:** the 8 round F cells: {NIFTY, BANKNIFTY} × {buy CE, sell PE} × {A, B}.
- BANKNIFTY buy CE A failed round F on G5 only. It stays in the grid; it is graded the same way.

## The grid: 12 configurations per cell, 96 trials

Every configuration keeps the Supertrend exit and the 15:15 square-off. The trail is an extra exit: whichever comes first.

### Index profit-lock trail (Builder `index_trail`): 6 configurations

**Defined on the 3-minute index bars after the entry bar:**
- **Peak** is the best move in the trade's favour: the bar high minus the entry close.
- Once peak ≥ **trigger** × D−1 daily ATR, the stop becomes entry close + **keep** × peak.
- The stop only tightens, and it is active from the next bar.

**Fill:**
- A bar whose low touches the stop exits at the stop, or at the bar's open if it opened through it. The option leg exits at the next 1-minute open, the Builder's stop convention.

**Grid:** trigger ∈ {0.3, 0.6, 1.0} × keep ∈ {0.5, 0.75}.

### Premium trail (Builder leg `sl_pct` + `trail_pct`, Quantman's "trail SL"): 6 configurations

**Starting stop-loss:** on the option premium, **sl** % of the entry premium:
- buy CE: entry × (1 − sl);
- sell PE: entry × (1 + sl).

**Trailing it:**
- After each 1-minute bar, every full **X** % the premium has moved in favour moves the stop-loss **Y** % of the entry premium in favour. In favour means the best high for a buy, the best low for a sell.
- It never loosens, and it can pass entry (a profit lock).

**Fill:**
- A minute that opens through the stop-loss fills at that open; otherwise it fills at the stop-loss.
- A premium exit closes the leg only. The index trade still runs to its own exit, so version B's next entry is unchanged.

**Grid:** sl ∈ {30, 50} × (X, Y) ∈ {(10, 10), (20, 10), (20, 20)}.

## Trial count

- Round F ended at N = 347.
- This round adds 96 (8 cells × 12), so every gate here uses **N = 443**.
- The no-trail baseline is round F itself, already counted.
- The Builder's base count moves to 443 when this round is run.
- The trial registry on the VM (two preset re-runs so far) holds only rules already counted in the 347.

## Gates and the pick

**The gates:** the five gates as round F.
- G1: 2019–23 PF > 1.15.
- G2: 2019–23 Sharpe > 0.60.
- G3: beats the placebo 95th percentile.
- G4: 2024–26 net > 0.
- G5: DSR > 0.50 at N = 443.

**The pick, per cell:**
1. It is the configuration with the highest **2019–23 Sharpe**. A tie goes to the earlier one in the grid order above.
2. It counts as **an improvement** only if:
   - its 2019–23 Sharpe beats the no-trail baseline's;
   - it passes G1, G2, G3 and G5.
3. G4 and the 2024–26 net per trade are reported next to the baseline's.
   - Those years have been read.
   - A pick whose 2024–26 net per trade is below the baseline's is reported as **"does not hold up in the seen years"** and is not proposed for paper.
4. A cell with no improvement keeps no trail. That is reported, not re-tuned in this round.

**Reported for every cell and configuration:**
- trades;
- net per trade, PF and Sharpe in each period;
- DSR;
- how often the trail fired;
- for trades the trail closed, the mean net versus what the baseline exit gave on the same signal.

## Before the full run

Five worked trades per style: the trail path, the stop moves, the fill and the leg net.
- They are drawn from 2019–23 only.
- They are printed and checked against the definitions above before any summary is read.

## What happens after

- An improving pick that holds up becomes a proposal for a **paper cell next to the current round F paper book**: same signals, trail exit. It is labelled tuned.
- It is not built without the user's go-ahead.
- No real orders from this round.
