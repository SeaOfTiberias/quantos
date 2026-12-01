#!/usr/bin/env python3
"""
E4 naked L-swing book, forward PAPER tracking (user, 2026-12-01; docs/E4_PHASE2B_NAKED_RESULTS_2026-12-01.md).

The corrected phase 2b book, run forward on NSE's daily F&O bhavcopy. Records only: no order, no
broker call, no model. One run per weekday evening (quantos-e4-paper.timer, 20:30 IST):

  1. fetch today's F&O bhavcopy (a holiday/404 ends the run quietly);
  2. ENTRY on the first session with (expiry - today) <= 21 days and no entry yet for that expiry:
     AMFI top 50 with stock futures, in rank order; skips: ex-ante results rule (prior-year broadcast
     + 364 days, SEBI window fallback) or an NSE-announced board meeting in (E - 10, X + 10]; a split/
     bonus with ex-date in (E, X]; then the L-swing leg (first traded strike outside the 20-session
     low/high, |delta| 0.07-0.15), <= 10 stocks, <= 3 per sector, margin rule on B;
  3. MARK every open leg at today's close (bhavcopy close, else settle, else intrinsic); a leg whose
     strike vanished on a > 20% futures jump is VOIDED (re-struck after a demerger; a live book would
     have skipped it) and kept out of P&L;
  4. EXIT every leg at the close of X (the session before expiry).

    python scripts/e4_paper.py run [--date YYYY-MM-DD]     # the evening job
    python scripts/e4_paper.py status                       # open legs, cycle and running P&L

State: ~/.quantos/e4_paper/state.json (rewritten each run), marks.jsonl (append-only).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.fno import bhavcopy_futures as bf      # noqa: E402
from core.fno import bhavcopy_options as bo      # noqa: E402
from scripts import measure_e4_book as eb       # noqa: E402
from scripts import measure_e4_naked as mn      # noqa: E402
from scripts import measure_largecap_condor as p1  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
B = 1_000_000.0                                   # paper book, as scored (the run also reports return on Rs 20L)
REF = Path("research/e4/paper_reference.json")    # sectors + results broadcasts (public NSE data)


def home() -> Path:
    return Path(os.getenv("QUANTOS_HOME_DIR") or Path.home() / ".quantos") / "e4_paper"


# ---------------------------------------------------------------- pure pieces (unit-tested)

def cycle_dates(today: date, expiry: date, sessions: list) -> tuple[Optional[date], Optional[date]]:
    """(E, X) of the cycle ending at `expiry`: E = first session with (expiry - s).days <= 21, X = last
    session before expiry. `sessions` must cover today .. expiry."""
    before = [s for s in sessions if s < expiry]
    if not before:
        return None, None
    e = next((s for s in before if (expiry - s).days <= p1.ENTRY_DTE), None)
    return e, before[-1]


def announced_skip(meetings: list, e: date, x: date) -> bool:
    lo, hi = e - timedelta(days=eb.SKIP_PAD), x + timedelta(days=eb.SKIP_PAD)
    return any(lo < m <= hi for m in meetings)


def action_skip(actions: list, e: date, x: date) -> str:
    for a in actions:
        if e < date.fromisoformat(a["ex"]) <= x:
            return a.get("purpose", "corporate action")[:40]
    return ""


def voided(prev_f: Optional[float], f: float, row_found: bool) -> bool:
    """The sold strike left the bhavcopy on a > 20% futures move: contracts were re-struck."""
    if row_found or not prev_f:
        return False
    r = f / prev_f
    return not ((1 - mn.CA_JUMP) <= r <= 1 / (1 - mn.CA_JUMP))


def leg_net(credit: float, bb: float, lot: int) -> float:
    return ((credit - bb) - p1.leg_cost(credit, bb, p1.H_OTM, p1.MIN_HAIRCUT)) * lot


# ---------------------------------------------------------------- data

def read_bhav(d: date) -> Optional[str]:
    from core.options.vrp import bhavcopy as vb
    try:
        raw = vb.fetch_raw(d, raw_cache_dir=p1.RAW)
    except vb.BhavcopyNotAvailable:
        return None
    return bo.read_zip_text(raw)


def store_bars(store, sym: str, e: date):
    """(date, high, low, close) adjusted bars up to e, and the raw/adjusted scale at e."""
    df, _ = store.adjusted(sym)
    if df is None or df.empty:
        return None, None
    rows, scale = [], None
    for r in df.itertuples():
        d = date.fromisoformat(str(r.date)[:10])
        if d > e:
            break
        rows.append((d, float(r.h), float(r.l), float(r.c)))
        if d == e:
            scale = float(r.raw_c) / float(r.c)
    return rows, scale


def store_fresh(today: date) -> bool:
    """The evening L1 refresh has today's bar (checked on RELIANCE)."""
    from core.market_map.l1_store import Store
    p = Store(os.getenv("QUANTOS_L1_STORE") or None).bars / "RELIANCE.csv"
    if not p.exists():
        return False
    last = p.read_text(encoding="utf-8").rstrip().rsplit("\n", 1)[-1].split(",", 1)[0]
    return last >= today.isoformat()


def load_ref() -> dict:
    return json.loads(REF.read_text(encoding="utf-8")) if REF.exists() else {"sectors": {}, "results": {}}


def board_meetings() -> dict:
    p = Path.home() / ".quantos" / "events.json"
    if not p.exists():
        return {}
    return {s: [date.fromisoformat(x) for x in v] for s, v in (json.loads(p.read_text()).get("results") or {}).items()}


# ---------------------------------------------------------------- the run

def enter(today: date, expiry: date, x: date, text: str, st: dict, log: list) -> dict:
    from core.market_map.l1_store import Store
    store = Store(os.getenv("QUANTOS_L1_STORE") or None)
    acts_all = store.actions()
    ref, meet = load_ref(), board_meetings()
    amfi = p1.load_amfi().get(p1.amfi_list_for(today)) or []
    futs = {r.symbol: r for r in bf.parse_csv(text, today, None, kind="stock") if p1.same_month(r.expiry, expiry)}
    uni = []
    for rank, sym in amfi:
        hit = next((n for n in p1.names(sym) if n in futs), None)
        if hit and hit not in {u[1] for u in uni}:
            uni.append((rank, hit))
        if len(uni) == p1.UNIVERSE_N:
            break
    opts = {}
    for r in bo.parse_csv(text, today, {u[1] for u in uni}):
        if p1.same_month(r.expiry, expiry):
            opts.setdefault(r.symbol, []).append(r)
    sig = {}
    bars = {}
    for _, sym in uni:
        ssym = next((n for n in sorted(p1.names(sym)) if (store.bars / f"{n}.csv").exists()), None)
        if ssym:
            bars[sym] = store_bars(store, ssym, today)
            if bars[sym][0]:
                sig[sym] = mn.sigma([r[3] for r in bars[sym][0]])
    smed = statistics.median([v for v in sig.values() if v]) if any(sig.values()) else None
    t = (expiry - today).days / 365
    nifty = eb.nifty_close(text, today)
    st.setdefault("nifty0", nifty)
    coll = B * eb.COLL_FRAC * (nifty or st["nifty0"]) / st["nifty0"]
    cash = B * (1 - eb.COLL_FRAC) + st.get("realized", 0.0)
    used, per_sector, counts, positions = 0.0, Counter(), Counter(), []
    for rank, sym in uni:
        evs = [(date.fromisoformat(pe), datetime.fromisoformat(b)) for n in p1.names(sym)
               for pe, b in ref["results"].get(n, [])]
        skip, why = eb.results_skip(evs, today, x)
        if skip or announced_skip([m for n in p1.names(sym) for m in meet.get(n, [])], today, x):
            counts[f"results skip ({why if skip else 'announced board meeting'})"] += 1
            continue
        ca = action_skip([a for n in p1.names(sym) for a in acts_all.get(n, [])], today, x)
        if ca:
            counts[f"corporate action ({ca})"] += 1
            continue
        rows, scale = bars.get(sym, (None, None))
        if not rows or not scale:
            counts["no L1 bar at E"] += 1
            continue
        lo, hi = p1.swing_lane(rows, today)
        f = futs[sym].close
        legs = []
        for right, level in (("PE", lo), ("CE", hi)):
            pk, reason = p1.pick_lane(opts.get(sym, []), f, t, right, None if level is None else level * scale)
            if pk is None:
                counts[f"side {right}: {reason}"] += 1
                continue
            row, iv, d = pk
            legs.append(dict(right=right, k=row.strike, credit=row.close, delta=round(d, 4), iv=round(iv, 4)))
        if not legs:
            continue
        if len(positions) >= eb.MAX_POS:
            counts["book full"] += 1
            continue
        sector = eb.SECTOR_FIX.get(sym) or ref["sectors"].get(sym) or f"own:{sym}"
        if per_sector[sector] >= eb.MAX_SECTOR:
            counts["sector cap"] += 1
            continue
        lot = futs[sym].lot_size or eb.lot_proxy(f)
        frac = mn.margin_frac(sig.get(sym), smed)
        m = sum(mn.leg_margin(frac, f, lot) for _ in legs)
        if not eb.margin_ok(used + m, coll, eb.HAIRCUT, cash):
            counts["margin at entry"] += 1
            continue
        used += m
        per_sector[sector] += 1
        for lg in legs:
            lg.update(symbol=sym, rank=rank, sector=sector, f=f, lot=lot, frac=round(frac, 4), open=True,
                      bb=lg["credit"], last_f=f, status="open")
        positions.append(legs)
        counts["positions"] += 1
    cyc = dict(expiry=expiry.isoformat(), e=today.isoformat(), x=x.isoformat(), entered_at=datetime.now(IST).isoformat(),
               margin=round(used), counts=dict(counts), legs=[lg for p in positions for lg in p])
    log.append(f"ENTRY {expiry} (E {today}, X {x}): {len(positions)} stocks, {len(cyc['legs'])} legs, margin Rs {used:,.0f}")
    for lg in cyc["legs"]:
        log.append(f"  sell {lg['symbol']} {lg['k']:g} {lg['right']} @ {lg['credit']:g} x {lg['lot']} "
                   f"(|delta| {lg['delta']:.2f}, F {lg['f']:g})")
    return cyc


def mark(today: date, text: str, cyc: dict, st: dict, log: list) -> None:
    exp = date.fromisoformat(cyc["expiry"])
    syms = {lg["symbol"] for lg in cyc["legs"] if lg["open"]}
    if not syms:
        return
    futs = {r.symbol: r.close for r in bf.parse_csv(text, today, None, kind="stock") if p1.same_month(r.expiry, exp)}
    rows = {(r.symbol, r.opt, r.strike): r for r in bo.parse_csv(text, today, {n for s in syms for n in p1.exit_names(s)})
            if p1.same_month(r.expiry, exp)}
    is_x = today.isoformat() == cyc["x"]
    mtm = 0.0
    for lg in cyc["legs"]:
        if not lg["open"]:
            continue
        n = next((nn for nn in p1.exit_names(lg["symbol"]) if nn in futs), None)
        if n is None:
            continue
        f = futs[n]
        row = rows.get((n, lg["right"], lg["k"]))
        if voided(lg.get("last_f"), f, row is not None):
            lg.update(open=False, status="voided (re-struck contract)", exit_day=today.isoformat())
            log.append(f"  VOID {lg['symbol']} {lg['k']:g} {lg['right']}: strike gone on a {f / lg['last_f'] - 1:+.0%} futures move")
            continue
        lg["bb"], lg["last_f"] = p1.exit_price(row, f, lg["k"], lg["right"])[0], f
        if is_x:
            lg.update(open=False, status="closed at X", exit_day=today.isoformat(), net=round(leg_net(lg["credit"], lg["bb"], lg["lot"])))
            st["realized"] = st.get("realized", 0.0) + lg["net"]
        else:
            mtm += (lg["credit"] - lg["bb"]) * lg["lot"]
    cyc["mtm"] = round(mtm)
    if is_x:
        cyc["pnl"] = sum(lg.get("net", 0) for lg in cyc["legs"])
        log.append(f"EXIT {cyc['expiry']}: cycle P&L Rs {cyc['pnl']:,.0f}; book realized Rs {st['realized']:,.0f}")


def run(today: date) -> list:
    h = home()
    h.mkdir(parents=True, exist_ok=True)
    sp = h / "state.json"
    st = json.loads(sp.read_text()) if sp.exists() else {"B": B, "started": today.isoformat(), "realized": 0.0, "cycles": {}}
    log = []
    text = read_bhav(today)
    if text is None:
        return [f"{today}: no F&O bhavcopy (holiday or not yet published)"]
    for cyc in st["cycles"].values():
        if any(lg["open"] for lg in cyc["legs"]):
            mark(today, text, cyc, st, log)
    exps = sorted({r.expiry for r in bo.parse_csv(text, today, ["RELIANCE"]) if r.expiry > today})
    if exps:
        expiry = exps[0]
        if expiry.isoformat() not in st["cycles"]:
            from core.reference.calendar import trading_days
            e, x = cycle_dates(today, expiry, trading_days(today - timedelta(days=40), expiry))
            if e is not None and e <= today < x and not store_fresh(today):
                log.append(f"  entry for {expiry} deferred: the L1 store has no bar for {today} yet (retry next run)")
            elif e is not None and e <= today < x:
                cyc = enter(today, expiry, x, text, st, log)
                if today > e:
                    cyc["late_entry"] = f"due {e}, entered {today}"
                    log.append(f"  late entry: due {e}")
                st["cycles"][expiry.isoformat()] = cyc
    open_mtm = sum(c.get("mtm", 0) for c in st["cycles"].values() if any(lg["open"] for lg in c["legs"]))
    st.update(as_of=today.isoformat(), open_mtm=open_mtm, equity=round(st["realized"] + open_mtm))
    sp.write_text(json.dumps(st, indent=1, default=str))
    with (h / "marks.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(dict(day=today.isoformat(), realized=round(st["realized"]), open_mtm=open_mtm)) + "\n")
    log.append(f"{today}: realized Rs {st['realized']:,.0f}, open MTM Rs {open_mtm:,.0f}, "
               f"equity {st['equity'] / B:+.2%} of Rs {B / 1e5:.0f}L ({st['equity'] / (2 * B):+.2%} of Rs 20L)")
    return log


def build_ref() -> list:
    """Local only (needs data_cache): sectors and results broadcasts since 2024 for every stock ranked
    <= 150 in the latest AMFI list. Public NSE data; re-run each half-year when AMFI publishes."""
    from core.fno import results_events as rev
    amfi = p1.load_amfi()
    latest = amfi[sorted(amfi)[-1]]
    syms = {n for r, s in latest if r <= 150 for n in p1.names(s)}
    sectors = eb.load_sectors()
    res = {}
    for ev in rev.load_events():
        if ev.symbol in syms and ev.broadcast >= datetime(2024, 1, 1):
            res.setdefault(ev.symbol, []).append([ev.period_end.isoformat(), ev.broadcast.isoformat()])
    ref = {"built": date.today().isoformat(), "amfi": sorted(amfi)[-1],
           "sectors": {s: sectors[s] for s in sorted(syms) if s in sectors}, "results": {k: sorted(v) for k, v in sorted(res.items())}}
    REF.write_text(json.dumps(ref, indent=0), encoding="utf-8")
    return [f"wrote {REF}: {len(ref['sectors'])} sectors, {len(res)} stocks with results"]


def status() -> list:
    sp = home() / "state.json"
    if not sp.exists():
        return ["no paper book yet"]
    st = json.loads(sp.read_text())
    out = [f"as of {st.get('as_of')}: realized Rs {st['realized']:,.0f}, open MTM Rs {st.get('open_mtm', 0):,.0f}"]
    for k, c in sorted(st["cycles"].items()):
        out.append(f"cycle {k}: E {c['e']} X {c['x']}, {len(c['legs'])} legs, P&L {c.get('pnl', 'open')}")
        for lg in c["legs"]:
            out.append(f"  {lg['symbol']} {lg['k']:g} {lg['right']} sold {lg['credit']:g} now {lg['bb']:g} [{lg['status']}]")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "status", "build-ref"])
    ap.add_argument("--date", type=date.fromisoformat)
    a = ap.parse_args(argv)
    out = run(a.date or datetime.now(IST).date()) if a.cmd == "run" else (build_ref() if a.cmd == "build-ref" else status())
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
