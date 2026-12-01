#!/usr/bin/env python3
"""
E2 phase 1: the implied-correlation premium on NIFTY (pre-registration
docs/E2_DISPERSION_PREREG_2026-12-01.md, signed off 2026-12-01, amendment 1 af2967d).

Per monthly cycle (E = first session <= 21 days before expiry, X = the session before expiry):
NIFTY ATM IV and the ATM IVs of the 20 largest AMFI stocks with options at E; implied correlation
from them; realised correlation from the futures' daily closes E -> X; premium P = rho_imp - rho_real.

    python scripts/measure_e2_dispersion.py --worked   # 4 cycles, no averages
    python scripts/measure_e2_dispersion.py            # the single full run
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import pickle
import statistics
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.fno import bhavcopy_futures as bf      # noqa: E402
from core.fno import bhavcopy_options as bo      # noqa: E402
from scripts import measure_largecap_condor as p1  # noqa: E402

N_STOCKS, MIN_STOCKS = 20, 15
CA_JUMP = 0.20
T_PASS = 2.0
HALF_SPLIT = date(2023, 1, 1)
H_ATM = 0.00744                    # E1's ATM stock-option half-spread (2026-11-30 calibration); also used for NIFTY (conservative)
BOOK = 1_000_000.0
CACHE = Path("data_cache/e2_cycles.pkl")
ACTIONS = Path("data_cache/l1_store/actions.json")
WORKED = ("2019-03", "2020-03", "2023-06", "2026-10")


# ---------------------------------------------------------------- pure pieces (unit-tested)

def implied_corr(sig_i: float, sig: list, w: list) -> Optional[float]:
    """rho = (s_I^2 - sum w^2 s^2) / (sum_{i != j} w_i w_j s_i s_j); same scale on every input."""
    a = sum(wi * si for wi, si in zip(w, sig))
    own = sum((wi * si) ** 2 for wi, si in zip(w, sig))
    cross = a * a - own
    return (sig_i ** 2 - own) / cross if cross > 0 else None


def total_var(closes: list) -> Optional[float]:
    """Sum of squared daily log returns (zero mean) over consecutive closes."""
    c = [x for x in closes if x and x > 0]
    if len(c) < 3:
        return None
    return sum(math.log(b / a) ** 2 for a, b in zip(c[:-1], c[1:]))


def pearson(x: list, y: list) -> float:
    mx, my = statistics.mean(x), statistics.mean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return sxy / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))


def avg_pairwise(series: dict) -> Optional[float]:
    """Mean Pearson correlation of daily log returns over all pairs (stocks with equal-length paths)."""
    rets = {k: [math.log(b / a) for a, b in zip(v[:-1], v[1:])] for k, v in series.items() if len(v) >= 4}
    ks = sorted(rets)
    out = []
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            x, y = rets[ks[i]], rets[ks[j]]
            if len(x) != len(y) or statistics.pstdev(x) == 0 or statistics.pstdev(y) == 0:
                continue
            out.append(pearson(x, y))
    return statistics.mean(out) if out else None


def big_jump(closes: list) -> bool:
    return any(not ((1 - CA_JUMP) <= b / a <= 1 / (1 - CA_JUMP)) for a, b in zip(closes[:-1], closes[1:]) if a and b)


def atm_iv(rows: list, f: float, t: float) -> Optional[tuple]:
    """(iv, strike, ce_close, pe_close) at the strike nearest F, both sides traded; else None."""
    ks = sorted({r[0] for r in rows}, key=lambda k: abs(k - f))
    if not ks:
        return None
    k = ks[0]
    ce = next((r for r in rows if r[0] == k and r[1] == "CE" and r[3] > 0 and r[2] > 0), None)
    pe = next((r for r in rows if r[0] == k and r[1] == "PE" and r[3] > 0 and r[2] > 0), None)
    if not ce or not pe:
        return None
    ivs = [p1.b76_iv(ce[2], f, k, t, "CE"), p1.b76_iv(pe[2], f, k, t, "PE")]
    if None in ivs:
        return None
    return statistics.mean(ivs), k, ce[2], pe[2]


def straddle_vega(f: float, k: float, t: float, iv: float) -> float:
    d1 = (math.log(f / k) + 0.5 * iv * iv * t) / (iv * math.sqrt(t))
    return 2 * f * math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) * math.sqrt(t)


# ---------------------------------------------------------------- data

def load_amfi_mcap() -> dict:
    out = {}
    for p in sorted(p1.AMFI_DIR.glob("amfi_*.csv")):
        rows = []
        with open(p, encoding="utf-8", errors="replace") as fh:
            for r in csv.DictReader(fh):
                sym = (r.get("nse_symbol") or "").strip() or ((r.get("symbols") or "").split() or [""])[-1]
                if sym and (r.get("rank") or "").strip().isdigit():
                    try:
                        rows.append((int(r["rank"]), sym, float(r["avg_mcap_cr"])))
                    except (TypeError, ValueError):
                        pass
        out[p.stem.replace("amfi_", "")] = sorted(rows)
    return out


def nifty_rows(raw: bytes, d: date, exp: date) -> list:
    from core.options.vrp.bhavcopy import parse_bhavcopy_zip
    rows = [r for r in parse_bhavcopy_zip(raw, d) if p1.same_month(r.expiry, exp)]
    if not rows:
        return []
    last = max(r.expiry for r in rows)                       # the monthly contract is the month's last expiry
    return [(r.strike, r.option_type.value, r.close, r.volume, r.settle_price) for r in rows if r.expiry == last]


def build() -> list:
    from core.reference.calendar import trading_days
    sessions = [d for d in trading_days(date(2019, 1, 1), p1.LAST_DAY)
                if d.weekday() < 5 and d not in p1.MUHURAT and (p1.RAW / f"{d:%Y%m%d}.zip").exists()]
    amfi = load_amfi_mcap()
    out = []
    for exp in p1.monthly_expiries(sessions):
        if exp >= p1.LAST_DAY:
            continue
        ex = p1.entry_exit(exp, sessions)
        if ex is None or ex[0] < p1.START:
            continue
        e, x = ex
        lst = amfi.get(p1.amfi_list_for(e)) or []
        raw = (p1.RAW / f"{e:%Y%m%d}.zip").read_bytes()
        text = bo.read_zip_text(raw)
        futs = {r.symbol: r.close for r in bf.parse_csv(text, e, None, kind="stock") if p1.same_month(r.expiry, exp)}
        idx = [r for r in bf.parse_csv(text, e, ("NIFTY",), kind="index") if p1.same_month(r.expiry, exp)]
        if not idx:
            continue
        cy = dict(expiry=exp, e=e, x=x, t=(exp - e).days / 365, F_I=idx[0].close, idx_rows=nifty_rows(raw, e, exp),
                  stocks=[], closes=defaultdict(list), x_rows={})
        uni = []
        for rank, sym, mcap in lst:
            hit = next((n for n in p1.names(sym) if n in futs), None)
            if hit and hit not in {u[1] for u in uni}:
                uni.append((rank, hit, mcap))
            if len(uni) == N_STOCKS:
                break
        opts = defaultdict(list)
        for r in bo.parse_csv(text, e, {u[1] for u in uni}):
            if p1.same_month(r.expiry, exp):
                opts[r.symbol].append((r.strike, r.opt, r.close, r.volume, r.settle))
        cy["stocks"] = [dict(sym=s, rank=rk, mcap=m, F=futs[s], rows=opts[s]) for rk, s, m in uni]
        syms = {u[1] for u in uni}
        for s in [d for d in sessions if e <= d <= x]:
            rw = (p1.RAW / f"{s:%Y%m%d}.zip").read_bytes()
            tx = bo.read_zip_text(rw)
            fi = [r for r in bf.parse_csv(tx, s, ("NIFTY",), kind="index") if p1.same_month(r.expiry, exp)]
            if fi:
                cy["closes"]["NIFTY"].append((s, fi[0].close))
            for r in bf.parse_csv(tx, s, None, kind="stock"):
                if r.symbol in syms and p1.same_month(r.expiry, exp):
                    cy["closes"][r.symbol].append((s, r.close))
            if s == x:
                cy["x_rows"]["NIFTY"] = nifty_rows(rw, s, exp)
                xo = defaultdict(list)
                for r in bo.parse_csv(tx, s, syms):
                    if p1.same_month(r.expiry, exp):
                        xo[r.symbol].append((r.strike, r.opt, r.close, r.volume, r.settle))
                cy["x_rows"].update(xo)
        cy["closes"] = dict(cy["closes"])
        out.append(cy)
        print(f"{exp}: E {e} X {x}, {len(cy['stocks'])} stocks, {len(cy['closes'].get('NIFTY', []))} index closes",
              file=sys.stderr, flush=True)
    return out


# ---------------------------------------------------------------- per cycle

def x_price(rows: list, k: float, right: str, f: float) -> float:
    r = next((r for r in rows if r[0] == k and r[1] == right), None)
    if r and r[3] > 0 and r[2] > 0:
        return r[2]
    if r and r[4] > 0:
        return r[4]
    return max(f - k, 0.0) if right == "CE" else max(k - f, 0.0)


def measure(cy: dict, acts: dict) -> dict:
    t = cy["t"]
    out = dict(expiry=cy["expiry"], e=cy["e"], x=cy["x"], dropped=[], ok=False)
    ia = atm_iv(cy["idx_rows"], cy["F_I"], t)
    ci = [c for _, c in cy["closes"].get("NIFTY", [])]
    if ia is None or len(ci) < 3:
        out["why"] = "no NIFTY ATM pair or index path"
        return out
    keep = []
    for s in cy["stocks"]:
        path = [c for _, c in cy["closes"].get(s["sym"], [])]
        ca = [a["purpose"][:30] for n in p1.names(s["sym"]) for a in acts.get(n, []) if cy["e"] < date.fromisoformat(a["ex"]) <= cy["x"]]
        if ca:
            out["dropped"].append(f"{s['sym']} (corporate action: {ca[0]})")
            continue
        if big_jump(path):
            out["dropped"].append(f"{s['sym']} (futures move > 20% in a day)")
            continue
        if len(path) != len(ci):
            out["dropped"].append(f"{s['sym']} (futures path {len(path)} of {len(ci)} closes)")
            continue
        a = atm_iv(s["rows"], s["F"], t)
        if a is None:
            out["dropped"].append(f"{s['sym']} (no traded ATM pair)")
            continue
        keep.append((s, a, path))
    if len(keep) < MIN_STOCKS:
        out["why"] = f"only {len(keep)} stocks"
        return out
    tot = sum(s["mcap"] for s, _, _ in keep)
    w = [s["mcap"] / tot for s, _, _ in keep]
    sig_imp = [a[0] * math.sqrt(t) for _, a, _ in keep]            # total-vol scale
    idx_imp = ia[0] * math.sqrt(t)
    rv = [math.sqrt(total_var(p)) for _, _, p in keep]
    idx_rv = math.sqrt(total_var(ci))
    r_imp, r_real = implied_corr(idx_imp, sig_imp, w), implied_corr(idx_rv, rv, w)
    out.update(ok=r_imp is not None and r_real is not None, n=len(keep), rho_imp=r_imp, rho_real=r_real,
               P=(r_imp - r_real) if (r_imp is not None and r_real is not None) else None,
               avg_pair=avg_pairwise({s["sym"]: p for s, _, p in keep}),
               iv_I=ia[0], rv_I=idx_rv / math.sqrt(t), vrp_I=idx_imp ** 2 - idx_rv ** 2,
               vrp_S=sum(wi * (a ** 2 - b ** 2) for wi, a, b in zip(w, sig_imp, rv)),
               stocks=[(s["sym"], wi, a[0], r / math.sqrt(t)) for (s, a, _), wi, r in zip(keep, w, rv)])
    # cost screen: short NIFTY ATM straddle (Rs 10L notional) vs vega-matched long stock straddles, E -> X close, no hedge
    fx = ci[-1]
    qI = BOOK / cy["F_I"]
    vI = straddle_vega(cy["F_I"], ia[1], t, ia[0]) * qI
    gross = qI * ((ia[2] + ia[3]) - (x_price(cy["x_rows"].get("NIFTY", []), ia[1], "CE", fx) + x_price(cy["x_rows"].get("NIFTY", []), ia[1], "PE", fx)))
    cost = qI * (p1.leg_cost(ia[2], x_price(cy["x_rows"].get("NIFTY", []), ia[1], "CE", fx), H_ATM, p1.MIN_HAIRCUT)
                 + p1.leg_cost(ia[3], x_price(cy["x_rows"].get("NIFTY", []), ia[1], "PE", fx), H_ATM, p1.MIN_HAIRCUT))
    for (s, a, path), wi in zip(keep, w):
        q = wi * vI / straddle_vega(s["F"], a[1], t, a[0])
        xr = cy["x_rows"].get(s["sym"], [])
        pc, pp = x_price(xr, a[1], "CE", path[-1]), x_price(xr, a[1], "PE", path[-1])
        gross += q * ((pc + pp) - (a[2] + a[3]))
        cost += q * (p1.leg_cost(pc, a[2], H_ATM, p1.MIN_HAIRCUT) + p1.leg_cost(pp, a[3], H_ATM, p1.MIN_HAIRCUT))
    out.update(gross=gross, cost=cost, net=gross - cost)
    return out


# ---------------------------------------------------------------- reports

def verdict(ms: list) -> dict:
    ps = [(m["expiry"], m["P"]) for m in ms if m["ok"]]
    v = [p for _, p in ps]
    h1 = [p for d, p in ps if d < HALF_SPLIT]
    h2 = [p for d, p in ps if d >= HALF_SPLIT]
    by = defaultdict(list)
    for d, p in ps:
        by[d.year].append(p)
    best = max(by, key=lambda y: statistics.mean(by[y]))
    wo = [p for d, p in ps if d.year != best]
    checks = {"mean P > 0, t >= 2.0": statistics.mean(v) > 0 and p1.tstat(v) >= T_PASS,
              "> 0 in both halves": statistics.mean(h1) > 0 and statistics.mean(h2) > 0,
              f"> 0 without the best year ({best})": statistics.mean(wo) > 0}
    return dict(n=len(v), mean=statistics.mean(v), t=p1.tstat(v), h1=statistics.mean(h1), h2=statistics.mean(h2),
                best=best, without_best=statistics.mean(wo), checks=checks, alive=all(checks.values()))


def full_report(ms: list) -> list:
    v = verdict(ms)
    out = ["# E2 phase 1 full run: implied-correlation premium, NIFTY monthly", "",
           f"cycles measured {v['n']} of {len(ms)}; mean P = rho_imp - rho_real {v['mean']:+.3f} (t {v['t']:.2f}); "
           f"halves {v['h1']:+.3f} / {v['h2']:+.3f}; without {v['best']} {v['without_best']:+.3f}", ""]
    out += [f"- {k}: {'holds' if ok else 'FAILS'}" for k, ok in v["checks"].items()]
    out += ["", f"**PHASE 1: {'ALIVE' if v['alive'] else 'DEAD'}**", "",
            "| Year | Cycles | rho_imp | rho_real | P | avg pairwise | NIFTY IV | NIFTY RV | idx var prem | stock var prem | gross Rs | cost Rs | net Rs |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for m in ms:
        if m["ok"]:
            by[m["expiry"].year].append(m)
    mean = lambda xs: statistics.mean(xs) if xs else float("nan")  # noqa: E731
    for y, g in sorted(by.items()):
        out.append(f"| {y} | {len(g)} | {mean([m['rho_imp'] for m in g]):.3f} | {mean([m['rho_real'] for m in g]):.3f} | "
                   f"{mean([m['P'] for m in g]):+.3f} | {mean([m['avg_pair'] for m in g if m['avg_pair'] is not None]):.3f} | "
                   f"{mean([m['iv_I'] for m in g]):.1%} | {mean([m['rv_I'] for m in g]):.1%} | "
                   f"{mean([m['vrp_I'] for m in g]) * 1e4:+.1f} | {mean([m['vrp_S'] for m in g]) * 1e4:+.1f} | "
                   f"{mean([m['gross'] for m in g]):,.0f} | {mean([m['cost'] for m in g]):,.0f} | {mean([m['net'] for m in g]):,.0f} |")
    ok = [m for m in ms if m["ok"]]
    g, c, n = [m["gross"] for m in ok], [m["cost"] for m in ok], [m["net"] for m in ok]
    out += ["", "Variance premia in bps of total variance (implied minus realised, E -> X).",
            f"Cost screen (Rs 10L short NIFTY straddle vs vega-matched long stock straddles, E -> X, no hedge): "
            f"gross mean Rs {statistics.mean(g):,.0f}/cycle (t {p1.tstat(g):.2f}); costs Rs {statistics.mean(c):,.0f}; "
            f"net Rs {statistics.mean(n):,.0f} (t {p1.tstat(n):.2f}); gross/cost {statistics.mean(g) / statistics.mean(c):.2f}x",
            "", "Cycles (P, flagged when realised avg pairwise > 0.6):", ""]
    for m in ms:
        if m["ok"]:
            flag = " CRASH-LIKE" if (m["avg_pair"] or 0) > 0.6 else ""
            out.append(f"- {m['expiry']:%Y-%m}: n {m['n']}, rho_imp {m['rho_imp']:.3f}, rho_real {m['rho_real']:.3f}, P {m['P']:+.3f}, "
                       f"net Rs {m['net']:,.0f}{flag}" + (f"; dropped {', '.join(m['dropped'])}" if m["dropped"] else ""))
        else:
            out.append(f"- {m['expiry']:%Y-%m}: NOT MEASURED ({m.get('why')})")
    return out


def worked(ms: list) -> list:
    out = ["# E2 worked cases (no averages across cycles)", ""]
    for m in ms:
        if f"{m['expiry']:%Y-%m}" not in WORKED:
            continue
        out.append(f"## {m['expiry']} (E {m['e']}, X {m['x']})")
        if not m["ok"]:
            out += [f"not measured: {m.get('why')}", ""]
            continue
        out.append(f"NIFTY ATM IV {m['iv_I']:.1%}, realised {m['rv_I']:.1%}; rho_imp {m['rho_imp']:.3f}, rho_real {m['rho_real']:.3f}, "
                   f"P {m['P']:+.3f}; avg pairwise realised {m['avg_pair']:.3f}; n {m['n']}")
        out.append("| Stock | Weight | ATM IV | Realised vol |")
        out.append("|---|---|---|---|")
        out += [f"| {s} | {w:.3f} | {iv:.1%} | {rv:.1%} |" for s, w, iv, rv in m["stocks"]]
        if m["dropped"]:
            out.append("Dropped: " + ", ".join(m["dropped"]))
        out.append("")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worked", action="store_true")
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args(argv)
    if CACHE.exists() and not a.rebuild:
        cycles = pickle.loads(CACHE.read_bytes())
    else:
        cycles = build()
        CACHE.write_bytes(pickle.dumps(cycles))
    acts = json.loads(ACTIONS.read_text()) if ACTIONS.exists() else {}
    ms = [measure(cy, acts) for cy in cycles]
    out = worked(ms) if a.worked else full_report(ms)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
