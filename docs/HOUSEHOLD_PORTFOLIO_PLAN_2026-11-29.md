# Household portfolio view and rebalance (plan, 2026-11-29)

Status: **parked at the user's request**, to resume later. No household amounts, quantities or account IDs are in this file (CLAUDE.md data rule); they are read live in-session.

## Goal

One view of the whole household's investments, not only the ICICI Direct equity account, and a rebalance across all of it toward the user's new direction: passive, risk-managed, large-cap (Nifty 50 core).

## Done on 2026-11-29

- ICICI Direct equity account (the user's own, via Breeze on the VM; corrected 2026-12-17) reviewed read-only: holdings, live quotes, map reads, trends, concentration.
- Rebalance drafted for that account: exit the broken small-cap downtrends and the speculative names, cut the Adani concentration, keep the large-cap core, put the proceeds into NIFTYBEES and keep a cash buffer. The user enters these orders in the ICICI app (the order gateway handles F&O only).
- FY 2026-27 realised gains estimated from the Breeze trade list (FIFO). The planned sells are mostly long-term losses, so they save little tax this year and carry forward. To be confirmed with ICICI's capital-gains report or a CA.
- Nifty 50 ETF as margin collateral: yes (haircut, and the 50% cash rule apply).

## Inputs still needed

| Source | Covers | How |
|---|---|---|
| CAMS / KFintech / MF Central CAS | every mutual fund scheme under a PAN | download per PAN (user and spouse) |
| NSDL / CDSL CAS | every demat account under a PAN: shares, ETFs, bonds, SGBs | monthly email, or on request |
| Breeze (live) | the ICICI Direct account | already wired on the VM, read-only |

The son's accounts are out of scope unless the user says otherwise; no algo may trade them (SEBI family rule).

## To build when resumed

1. A parser for CAS PDFs (synthetic fixtures only in tests).
2. A portfolio view: asset class, market-cap tier, sector, single-name and group concentration, cost vs value, holding period (short/long term) per lot.
3. A target allocation agreed with the user, then a rebalance list that minimises tax (short-term losses first, long-term gains under the yearly exemption) and states which account each trade belongs to.
4. All money numbers from deterministic code with unit tests, never model output.

## Breeze notes

- `get_trade_list`: `average_cost` is the trade's total value (divide by quantity); the `stock_code` filter is ignored; history goes back to 2021-04.
- `get_demat_holdings` lists SGBs and bonds held in demat, with allocated/blocked quantities.
- There is no mutual-fund endpoint.
