"""ST-RSI round G: trailing exits on the round F cells (tuning round). Pre-registration:
docs/ST_RSI_ROUND_G_PREREG_2026-12-13.md (f9a1bcf). Engine: the Strategy Builder (reproduces round F exactly).

    python -m research.st_rsi.round_g check    # five worked trades per trail style, 2019-23 only; no summary
    python -m research.st_rsi.round_g full     # 8 cells x (baseline + 12 configs); writes round_g_full_2026-12-13.txt/.json"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import date
from pathlib import Path

from core.builder import engine as B
from core.builder.spec import parse
from core.builder.store import OptionStore, load_expiries

OUT = Path(__file__).resolve().parent
START, END = date(2019, 4, 1), date(2026, 11, 27)
IS_END = date(2023, 12, 31)
N_TRIALS = 443
F4 = [["close", ">", "st"], ["rsi", ">", 70], ["close", ">", "pivot.r1"], ["close", ">", "bb.upper"]]
LEGS = {"buy CE": dict(action="buy", kind="option", right="CE"), "sell PE": dict(action="sell", kind="option", right="PE")}
CELLS = [(n, leg, v) for n in ("NIFTY", "BANKNIFTY") for leg in ("buy CE", "sell PE") for v in ("A", "B")]
GRID = ([("index", dict(trigger_atr=t, keep=k)) for t in (0.3, 0.6, 1.0) for k in (0.5, 0.75)]
        + [("premium", dict(sl=s, x=x, y=y)) for s in (30, 50) for x, y in ((10, 10), (20, 10), (20, 20))])


def label(cfg) -> str:
    kind, p = cfg
    return f"idx trig {p['trigger_atr']} keep {p['keep']}" if kind == "index" else f"prem SL {p['sl']} trail {p['x']}/{p['y']}"


def spec(n: str, leg: str, v: str, cfg=None):
    lg = dict(LEGS[leg])
    d = dict(name=f"round G {n} {leg} {v}", underlying=n, timeframe=3,
             indicators=dict(st=dict(type="supertrend", period=10, mult=2), rsi=dict(type="rsi", period=14),
                             bb=dict(type="bb", period=20, mult=2)),
             entry=dict(all=F4), exit=dict(any=[["close", "<", "st"]]),
             window=dict(first="09:18", last="15:00", square_off="15:15"), days="all",
             max_trades_per_day=1 if v == "A" else 3, legs=[lg])
    if cfg and cfg[0] == "index":
        d["index_trail"] = cfg[1]
    elif cfg:
        lg |= dict(sl_pct=cfg[1]["sl"], trail_pct=[cfg[1]["x"], cfg[1]["y"]])
    return parse(d)


def fired(t) -> bool:
    return t.reason == "trail" or any(f.exit_how in ("tsl", "sl") for f in t.legs)


def check():
    fo, store = load_expiries(), OptionStore()
    m = B.load_market("NIFTY", 3, fo, START, END)
    for cfg in (GRID[2], GRID[7]):                       # idx 0.6/0.5 and premium SL 30 trail 20/10, NIFTY buy CE A
        sp = spec("NIFTY", "buy CE", "A", cfg)
        r = B.run(sp, fo, store, START, END, N_TRIALS, with_gates=False, market=m)
        shown = 0
        print(f"\n=== {label(cfg)}: NIFTY buy CE A, first five trades the trail closed (2019-23) ===")
        for t in r.trades:
            if t.d > IS_END or not fired(t):
                continue
            f = t.legs[0]
            i = next(j for j in m.rows[t.d] if m.close_dt(j).strftime("%H:%M") == t.entry_t)
            atr = m.dd.at[t.d, "p_atr"]
            path = [(m.ts[j].strftime("%H:%M"), m.h[j], m.l[j], m.c[j]) for j in m.rows[t.d] if j > i][:12]
            print(f"{t.d} entry {t.entry_t} idx {t.idx_in:.2f} ATR {atr:.1f} -> exit {t.exit_t} {t.reason} idx {t.idx_out:.2f}")
            print(f"   leg {f.contract} {f.p0} -> {f.p1} ({f.exit_how}) gross {f.gross_pts:.2f} cost {f.cost_pts:.2f} net {t.net:+.2f} bps")
            print("   index bars after entry (start, high, low, close):", [(a, round(b, 1), round(c, 1), round(d, 1)) for a, b, c, d in path])
            if cfg[0] == "premium":
                bars = store[(B.leg_key(m, B.Sig(t.d, 1, i, i, "", 0.0), sp.legs[0]))][1]
                mins = sorted(k for k in bars if k >= (m.close_dt(i)).strftime("%H:%M"))[:25]
                print("   premium minutes (start, high, low):", [(k, bars[k][2], bars[k][3]) for k in mins])
            shown += 1
            if shown == 5:
                break


def full():
    fo, store = load_expiries(), OptionStore()
    mk = {n: B.load_market(n, 3, fo, START, END) for n in ("NIFTY", "BANKNIFTY")}
    rows, lines = [], []
    for n, leg, v in CELLS:
        base = B.run(spec(n, leg, v), fo, store, START, END, N_TRIALS, market=mk[n])
        bmap = {(t.d, t.entry_t): t.net for t in base.trades}
        cell = []
        for cfg in [None] + GRID:
            r = base if cfg is None else B.run(spec(n, leg, v, cfg), fo, store, START, END, N_TRIALS, market=mk[n])
            g = r.gates
            fr = [t for t in r.trades if fired(t)]
            same = [(t.net, bmap[(t.d, t.entry_t)]) for t in fr if (t.d, t.entry_t) in bmap]
            row = dict(cell=f"{n} {leg} {v}", config="baseline (no trail)" if cfg is None else label(cfg), grid=GRID.index(cfg) if cfg else -1,
                       disc=g["disc"], seen=g["seen"], dsr=g["dsr"], placebo=[g["placebo_real"], g["placebo_p95"]],
                       G={k: g[k] for k in ("G1", "G2", "G3", "G4", "G5")}, n=len(r.trades), fired=len(fr),
                       fired_net=statistics.mean(a for a, _ in same) if same else None,
                       base_net_same=statistics.mean(b for _, b in same) if same else None)
            cell.append(row)
            rows.append(row)
            print(row["cell"], row["config"], f"disc sh {g['disc']['sh']:.2f}", file=sys.stderr)
        b0 = cell[0]
        cands = [r for r in cell[1:]]
        pick = max(cands, key=lambda r: (r["disc"]["sh"], -r["grid"]))
        improves = (pick["disc"]["sh"] > b0["disc"]["sh"] and all(pick["G"][k] for k in ("G1", "G2", "G3", "G5")))
        holds = pick["seen"]["net"] >= b0["seen"]["net"]
        verdict = ("IMPROVES, holds up in 2024-26" if improves and holds else
                   "improves 2019-23, does not hold up in the seen years" if improves else "no improvement: keep no trail")
        lines.append(f"\n## {b0['cell']}: pick = {pick['config']} -> {verdict}\n")
        lines.append("| Config | Trades | 2019-23 net | PF | Sharpe | DSR | G3 real vs p95 | 2024-26 net (n) | trail fired | fired: net vs baseline same signal |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in cell:
            fz = "" if r["fired_net"] is None else f"{r['fired_net']:+.2f} vs {r['base_net_same']:+.2f}"
            mark = " **pick**" if r is pick else ""
            lines.append(f"| {r['config']}{mark} | {r['n']} | {r['disc']['net']:+.2f} | {r['disc']['pf']:.2f} | {r['disc']['sh']:.2f} | "
                         f"{r['dsr']:.3f} | {r['placebo'][0]:+.2f} vs {r['placebo'][1]:+.2f} | {r['seen']['net']:+.2f} ({r['seen']['n']}) | "
                         f"{r['fired']} | {fz} |")
    head = [f"# ST-RSI round G full run ({date.today()}), prereg f9a1bcf, N = {N_TRIALS}. Net in bps of index per trade, "
            "2026 costs. 2019-23 discovery, 2024-26 seen. Labelled TUNED."]
    (OUT / "round_g_full_2026-12-13.txt").write_text("\n".join(head + lines) + "\n", encoding="utf-8")
    (OUT / "round_g_full_2026-12-13.json").write_text(json.dumps(rows, default=str, indent=1), encoding="utf-8")
    print("\n".join(head + lines))


if __name__ == "__main__":
    {"check": check, "full": full}[sys.argv[1]]()
