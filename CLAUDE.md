# QuantOS: standing rules

A household trading and portfolio terminal. Architecture: `docs/TERMINAL_ARCHITECTURE.md` (approved 2026-10-23). These rules hold in every session.

## Current work
- **Pause LIFTED (user, 2026-12-16): QuantOS is an active trading advisory.** Claude may propose real trades; the user releases every order. **Terms (user agreed 2026-12-16):** the wife's ICICI account (`icici-spouse`, the gateway's only login), shared with momentum v1 (user, 2026-12-18; the user has no ICICI account of their own; Fyers is also in the wife's name; never the son's account); max loss Rs 5,000 per trade; Rs 20,000 total monthly loss, then stop and review; defined-risk option spreads or stock futures with a stop, no naked short options. Changing these terms needs the user's explicit OK. **Three separate books (user, 2026-12-16):** momentum v1 (live 1 Jan, spouse acct, own plan), the ST-RSI round F paper (go-live decided at its 40-trade review), and this discretionary advisory where Claude acts as a trader: finds setups daily, proposes, manages, cuts. Budgets never mix, even in the shared account (momentum's own book never sells a holding it did not buy; advisory positions are F&O only); discretionary calls never override a strategy's rules; flag any overlap with a strategy position. Every call: map read, salvage plan, ledger entry before the outcome; review advisory value at 20 calls. (History: paused 2026-11-02 after the HDFCBANK loss.)
  - **Paper exception (user, 2026-11-30):** Claude makes 1-3 directional calls a week plus a daily F&O read from the evening brief (`scripts/evening_brief.py`, 20:15 IST). Every call goes in the ledger (`scripts/ledger.py` on the VM, who=claude, paper) **before** the next open, with entry, stop, target, size in R, salvage plan and the frozen v3 map read, following `docs/TRADE_REASONING.md`. Review at 20 Claude calls against the user's calls and the mechanical baselines. No real orders from these.
  - **Momentum v1 goes live (user, 2026-12-03): the pause is lifted for momentum_v1 only**, real money from Fri 1 Jan 2027, Rs 10 lakh, the wife's ICICI account (`icici-spouse`), monthly basket released by the user (`scripts/momentum_basket.py`). Plan and tracker: `docs/MOMENTUM_GOLIVE_PLAN_2027-01.md`; paper with a daily review until then. On the morning of the first live order: run the go/no-go and ask the user "go?" once before drafting. Every other strategy stays paused; trend half stays paper.
- **Any trade discussion starts from `map_read`** (`core/market_map/read.py`; the `levels` MCP tool leads with it). Each line carries its test status. There is **one map**: the L1 higher-timeframe map, definitions v3 (`docs/MARKET_MAP_DEFINITIONS_V3.md`), UNTESTED, for every stock in the L1 store and for NIFTY/BANKNIFTY (index bars). The old 100-day map (FAILED 2026-11-04) is retired: no fallback, no files, no timer (user, 2026-11-18). Markers, never signals. **Turning reads into positions follows `docs/TRADE_REASONING.md`** (index first, scan, triage, book with hedge and caps, salvage plan per position, record before the outcome).
- **Active plan: `docs/EXECUTION_PLAN_2026-11-19.md`** (use what is built: job watchdog, Darvas go/no-go, one call ledger, evening routine; no new signal pre-registrations until E1-E3 are done). Read its tracker at the start of any session about trading, maps or strategy. The map sprint is parked behind it:
- **Desk plan: `docs/QUANT_DESK_PLAN_2026-11-27.md`** (risk premia and flow edges in index/stock derivatives, not direction forecasting; slate E3 overnight, E1 results-day vol, E2 dispersion; measure before trading). Read it with the execution plan at the start of any strategy or research session.
- Active sprint: `docs/MARKET_MAP_SPRINT_PLAN.md` (design: `docs/MARKET_MAP_ENGINE_DESIGN.md`). Read its tracker at the start of any session about trading, maps or strategy.

## Money and orders
- **No change to capital, position size or `dry_run` without the user's explicit go-ahead in that session.**
- **Stage 2 is approved** (user, 2026-10-22 for API orders; 2026-10-24 for automated exits): orders go to ICICI Direct from the VM's static IP. The order rule is **a model drafts, code checks, the user releases; rule-driven exits are placed by code, never by a model.**
  - Every order goes through `core/orders/gateway.py`, which runs the deterministic checks in `core/orders/checks.py` and journals the attempt. Nothing else calls Breeze's place/modify/cancel/GTT methods.
  - A model may turn the user's words into an order ticket. Only the user's confirmation sends it (`scripts/qorder.py --yes` on the VM).
  - The position manager places and manages exits (resting GTT OCO target + emergency stop, the 15:20 daily-close exit) by itself, only when `position_manager.orders: auto` in the VM config. A model never decides an exit.
  - Switch with `scripts/enable-orders.ps1 -Mode live|paper|off` from this PC. Kill switch: `-Kill on` (the file `~/.quantos/ORDERS_OFF` on the VM) stops every new order.
- The trade watcher (Fyers) and the spread watcher stay alerts only until their own exit code is written and switched on.

- No algo may ever trade the son's account. He is not a dependent (SEBI family rule).
- Anything that computes money (P&L, max loss, levels, net worth) is deterministic code with unit tests, never model output.

## Research discipline
- **Two kinds of research round** (user, 2026-12-02):
  - **Tuning round:** a failed strategy may be tuned (parameters, rules, regime filters).
    - Commit the grid first: every parameter and value to try. Each configuration counts as a trial in the deflated Sharpe.
    - Tune on the in-sample years only. The best configuration gets **one** run on a locked holdout that tuning never touched. If the holdout years have already been read, the holdout is forward paper from the day the rule is frozen.
    - Results are labelled "tuned" until the holdout passes.
  - **Confirmation round:** pre-register the hypothesis and pass criteria before running it. A fail is reported as failed and not re-tuned in that round.
  - Nothing reaches real capital without a passed holdout or forward paper, and the user's go-ahead.
- **Surge 23b:** no P&L before 60 closed trades.
- Log every trade idea, including "avoid", with `scripts/trade_ideas.py` on the VM. Pick the structure with `scripts/pick_structure.py`, never by habit.
- The Obsidian vault (`obsidian_vault/QuantOS`) is the strategy record. Agents never write to `brain/` or `raw/`.

## Data
- Household data (P2: holdings, positions, PAN, account IDs, names with amounts) and secrets (P3: tokens, API keys, TOTP) **never go into git, logs, test fixtures or prompts**. Use synthetic fixtures. The pre-commit hook (`.githooks/pre-commit`) blocks the obvious patterns.
- Credentials live in `~/.quantos/` on the machine that uses them. Don't print them.

## Claude calls
- Get a model with `core.llm.model_for("<feature>")` (`config/models.yaml`); never hard-code a model ID. Log every call with `core.llm.log_call(...)` in a `finally`.
- A model change is a migration (thinking, `tool_choice`, prefill rules differ by generation). Run the feature's tests and the evals first.

## Operations
- **VM:** `ssh -i ~/.ssh/oracle.key ubuntu@161.118.189.29`. Deploy only with `scripts/deploy-vm.ps1` from PowerShell (tests, pull, unit sync, verify).
- Don't restart or edit live VM jobs during market hours (09:15–15:30 IST) unless fixing a live fault.
- The VM's `agent/config.yaml` is edited by hand: back it up first (`config.yaml.bak-YYYYMMDD`).
- The VM clock is UTC. Timers are written in UTC with the IST time in a comment.
