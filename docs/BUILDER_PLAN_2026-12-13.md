# Strategy Builder (a Quantman-like interface for our own backtests): plan, 2026-12-13

**Asked by the user 2026-12-13:** "can we build a quantman like interface for our own backtests - looks like we have all the data".

**Decisions (user, 2026-12-13):**
- It runs in the **cockpit on the VM**.
- **v1 covers NIFTY/BANKNIFTY with option or futures legs.** Stocks come later.
- **Every run is a logged trial.** Each run is counted in N, the number of trials the deflated Sharpe adjusts for, and saved to the Lab. 2024–26 is shown as "seen". Nothing reaches paper without a pre-registration.

## What it is
- **The rule:** a form laid out like Quantman's:
  - indicators;
  - Entry When and Exit When, as conditions joined with AND/OR;
  - legs;
  - SL/TP;
  - re-entry.
- **The run:** real Breeze 1-minute option prices (or futures bars) at 2026 costs.
- **The result:**
  - an equity curve, a trade list and a by-year table;
  - a breakdown of costs and spread;
  - a Quantman-style column with no costs;
  - our five gates and the placebo.

## Phases

| # | Phase | Done when |
|---|---|---|
| 1 | **Engine** (`core/builder/`): rule format (JSON), indicators, conditions, entries/exits, option + futures legs, costs, gates | It reproduces rounds C and F exactly: the same trades and the same net per cell. Unit tests. |
| 2 | **Data on the VM + price layer:** sync index/futures bars and the option cache to the VM; a fetch queue for missing contracts with progress | A new rule's missing contracts fetch on the VM and a re-run is cached |
| 3 | **API:** `/api/builder/run` (queued, async), `/api/builder/runs/<id>`; trial registry `research/lab/builder_trials.jsonl` | A run from curl returns a result; N increments |
| 4 | **Cockpit Builder page:** form, run button with fetch progress, results page; past runs listed | A run made from the phone shows the same numbers as phase 1 |

## Rule format (v1)

**Underlying and timing:**
- underlying NIFTY / BANKNIFTY;
- timeframe 3m or 5m. Futures legs are 5m only, because the futures bars are 5m.

**Indicators,** each on the continuous series:
- Supertrend(period, mult): line and direction;
- RSI(n);
- Bollinger(n, k): upper / mid / lower;
- EMA(n) and SMA(n) of the close;
- ATR(n) on the bars;
- daily, from the previous session: Traditional pivots P/R1–R3/S1–S3, CPR (TC/BC), the previous day's high/low/close, and daily ATR(14).

**Conditions:**
- operands: open/high/low/close, an indicator field, or a number;
- operators: `>`, `<`, `>=`, `<=`, `crosses above`, `crosses below`;
- groups joined with `all` (AND) or `any` (OR).

**Entry and exit:**
- entry window (signal bar closes), square-off time;
- days: all / expiry only / skip expiry;
- trades per day 1–5; a re-entry needs a new signal after the last exit.

**Exits:**
- the Exit When conditions;
- an index stop (× daily ATR or points);
- premium SL/TP %, checked on the option's 1-minute path;
- square-off.

**Legs:**
- buy or sell;
- CE or PE, at ATM ± n strikes;
- expiry: current (nearest listed) / next / monthly;
- or a futures leg (front month);
- lots.

## Costs and fills (as rounds C/F and diagnostic 8)
- **Options:** fill at the open of the 1-minute bar starting at the signal or exit close. Costs are the 2026 charges (the sale pays STT) plus the p75 recorded half-spread.
- **Futures:** fill at the next 5-minute bar open. Costs are the 2026 futures charges plus 1 bp in, 1 bp out, and 2 bps on stops.

## Discipline built in
- Each run appends to the trial registry. The DSR uses N = 347 (to round F) + the number of builder runs.
- Results tables mark 2024–26 as **seen**.
- A run is research, not a pass. Going to paper needs a pre-registration document, as now.

## Known limits
- **The option cache holds only the contracts past rounds needed** (~8,300). A new rule's first run fetches the rest from Breeze at about 1 a second, which needs that day's ICICI login. Re-runs come from the cache.
- **Phase 2 has to copy the data to the VM:** index 3m/5m bars, futures 5m, and the option cache (~200 MB). That data currently lives on this PC.
