"""ORB 18 filtered by ATR-VWAP agreement: docs/ORB_ATRVWAP_AGREEMENT_PREREG_2026-12-07.md.

    python -m research.atr_vwap.orb_agreement      # writes docs/ORB_ATRVWAP_AGREEMENT_RESULTS_2026-12-07.md
"""
from __future__ import annotations

import csv
import math
import pickle
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

from research.atr_vwap import engine as E
from research.atr_vwap.run import ROOT, load

sys.path.insert(0, str(ROOT))
from core.orb_scalping.signal import simulate_day  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
SPLIT = date(2023, 1, 1)
OUT = ROOT / "docs/ORB_ATRVWAP_AGREEMENT_RESULTS_2026-12-07.md"


def orb_directions() -> dict:
    """(index, entry 'YYYY-MM-DD HH:MM' IST) -> 'CALL'/'PUT', from ORB's own simulate_day on the verdict candles."""
    data = pickle.loads((ROOT / "data_cache/orb_fix2_candles.pkl").read_bytes())
    out = {}
    for und, key in (("NIFTY", "nifty"), ("BANKNIFTY", "banknifty")):
        by = defaultdict(list)
        for c in data[key]:
            by[c.timestamp.date()].append(c)
        for d, cs in by.items():
            cs.sort(key=lambda c: c.timestamp)
            tr = simulate_day(cs)
            if tr is None:
                continue
            ts = cs[tr.entry_index].timestamp.astimezone(IST)
            out[(und, f"{ts:%Y-%m-%d %H:%M}")] = tr.direction
    return out


def state(s: E.Session, entry_min: int) -> int:
    """B0 condition on the last completed 5-minute close before the ORB entry bar: +1 / -1 / 0."""
    if not (s.atr > 0) or s.prev_close != s.prev_close or abs(s.open - s.prev_close) > 0.6 * s.atr:
        return 0
    bars = [b for b in s.bars5 if b.end <= entry_min]
    if not bars:
        return 0
    vw = E.vwaps(bars)[-1]
    c = bars[-1].c
    up, lo = s.open + 0.4 * s.atr, s.open - 0.4 * s.atr
    if c > up and c > vw:
        return 1
    if c < lo and c < vw:
        return -1
    return 0


def welch(a, b):
    if len(a) < 2 or len(b) < 2:
        return float("nan")
    va, vb = statistics.variance(a) / len(a), statistics.variance(b) / len(b)
    return (statistics.mean(a) - statistics.mean(b)) / math.sqrt(va + vb)


def pf(xs):
    w, l = sum(x for x in xs if x > 0), -sum(x for x in xs if x < 0)
    return w / l if l else float("inf")


def sharpe(rows):
    if len(rows) < 2:
        return float("nan")
    xs = [r["pct"] / 100 for r in rows]
    days = (rows[-1]["d"] - rows[0]["d"]).days or 1
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / sd * math.sqrt(len(xs) / (days / 365.25)) if sd else float("nan")


def main():
    sessions = load()
    sess = {(n, s.d): s for n, ss in sessions.items() for s in ss}
    dirs = orb_directions()
    rows, miss = [], Counter()
    for r in csv.DictReader(open(ROOT / "research/lab/trades/orb_18.csv", encoding="utf-8")):
        idx = r["chart_symbol"]
        key = (idx, r["entry_time"])
        if key not in dirs:
            miss["no direction match"] += 1
            continue
        d = date.fromisoformat(r["entry_time"][:10])
        s = sess.get((idx, d))
        if s is None:
            miss["no index/futures-volume session"] += 1
            continue
        hh, mm = int(r["entry_time"][11:13]), int(r["entry_time"][14:16])
        entry_min = hh * 60 + mm - (9 * 60 + 15)
        side = 1 if dirs[key] == "CALL" else -1
        st = state(s, entry_min)
        cls = "neutral" if st == 0 else ("agree" if st == side else "oppose")
        prem = float(r["entry_price"]) * float(r["qty"])
        net = float(r["net"])
        rows.append(dict(d=d, idx=idx, cls=cls, net=net, pct=net / prem * 100, side=side))
    rows.sort(key=lambda x: x["d"])
    late = [x for x in rows if x["d"] >= SPLIT and x["d"] <= date(2026, 9, 30)]
    early = [x for x in rows if x["d"] < SPLIT]

    def split(rs):
        a = [x["pct"] for x in rs if x["cls"] == "agree"]
        o = [x["pct"] for x in rs if x["cls"] != "agree"]
        return a, o

    a2, o2 = split(late)
    a1, o1 = split(early)
    agree_late = [x for x in late if x["cls"] == "agree"]
    t2 = welch(a2, o2)
    c1 = len(a2) > 1 and len(o2) > 1 and statistics.mean(a2) > statistics.mean(o2) and t2 >= 2.0
    c2 = len(a1) > 1 and len(o1) > 1 and statistics.mean(a1) > statistics.mean(o1)
    pf_a = pf([x["net"] for x in agree_late])
    sh_a = sharpe(agree_late)
    c3 = pf_a > 1.0 and sh_a > 0.5
    c4 = len(agree_late) >= 100
    ok = lambda b: "PASS" if b else "fail"
    f = lambda v, p=2: "n/a" if v != v else f"{v:+.{p}f}"
    L = ["# ORB 18 filtered by ATR-VWAP agreement: results (2026-12-07)", "",
         "Pre-registration: `docs/ORB_ATRVWAP_AGREEMENT_PREREG_2026-12-07.md` (ee67d8a, wording fix d0f7c5e), committed before this run. "
         f"Code: `research/atr_vwap/orb_agreement.py`. ORB trades matched: {len(rows)} of 2,279; dropped {dict(miss)}.", "",
         f"**Verdict: {'PASS' if all((c1, c2, c3, c4)) else 'FAIL'}**", "",
         "| # | Test | Value | |", "|---|---|---|---|",
         f"| 1 | 2023-26: agree beats the rest, Welch t >= 2 | agree {f(statistics.mean(a2) if a2 else float('nan'))}% (n {len(a2)}) vs rest {f(statistics.mean(o2) if o2 else float('nan'))}% (n {len(o2)}) of premium per trade; t {f(t2)} | {ok(c1)} |",
         f"| 2 | 2021-06..2022: same sign | agree {f(statistics.mean(a1) if a1 else float('nan'))}% (n {len(a1)}) vs rest {f(statistics.mean(o1) if o1 else float('nan'))}% (n {len(o1)}); t {f(welch(a1, o1))} | {ok(c2)} |",
         f"| 3 | 2023-26 agree-only PF > 1.0 and Sharpe > 0.5 | PF {pf_a:.2f}, Sharpe {f(sh_a)} | {ok(c3)} |",
         f"| 4 | >= 100 agree trades in 2023-26 | {len(agree_late)} | {ok(c4)} |", "",
         "## Reported, not graded", "",
         "| Period | Class | n | mean net % of premium | PF (rupees) | net Rs total |", "|---|---|---|---|---|---|"]
    for lab, rs in (("2021-06..2022", early), ("2023..2026-09", late), ("all", rows)):
        for cls in ("agree", "neutral", "oppose"):
            g = [x for x in rs if x["cls"] == cls]
            if g:
                L.append(f"| {lab} | {cls} | {len(g)} | {f(statistics.mean(x['pct'] for x in g))} | {pf([x['net'] for x in g]):.2f} | {sum(x['net'] for x in g):+,.0f} |")
        L.append(f"| {lab} | ORB unfiltered | {len(rs)} | {f(statistics.mean(x['pct'] for x in rs))} | {pf([x['net'] for x in rs]):.2f} | {sum(x['net'] for x in rs):+,.0f} |")
    L += ["", "| Year | agree | neutral | oppose | agree mean % | rest mean % |", "|---|---|---|---|---|---|"]
    for y in sorted({x["d"].year for x in rows}):
        g = [x for x in rows if x["d"].year == y]
        a = [x["pct"] for x in g if x["cls"] == "agree"]
        o = [x["pct"] for x in g if x["cls"] != "agree"]
        cc = Counter(x["cls"] for x in g)
        L.append(f"| {y} | {cc['agree']} | {cc['neutral']} | {cc['oppose']} | {f(statistics.mean(a)) if a else 'n/a'} | {f(statistics.mean(o)) if o else 'n/a'} |")
    L += ["", "| Index, 2023-26 | agree n | agree mean % | rest mean % | t |", "|---|---|---|---|---|"]
    for n in ("NIFTY", "BANKNIFTY"):
        a, o = split([x for x in late if x["idx"] == n])
        L.append(f"| {n} | {len(a)} | {f(statistics.mean(a)) if a else 'n/a'} | {f(statistics.mean(o)) if o else 'n/a'} | {f(welch(a, o))} |")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
