"""Intraday funnel, step 3a: freeze the bid-ask calibration BEFORE any P&L (docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md,
answer 3 and the 2026-12-20 amendment).

Input: the watcher's chain snapshots, ~/.quantos/intraday_watch/spread_samples.jsonl on the VM (copy it to
data_cache/intraday_funnel/spread_samples.jsonl). One row per strike and right:
{at, sym, expiry, spot, atr, lot, strike, right, bid, ask, ltp}.

Definitions (fixed 2026-12-21, before the calibration was run and before any P&L):
  spread %     (ask - bid) / mid, mid = (ask + bid) / 2; rows with bid <= 0, ask <= 0 or ask < bid are not quotes
               and are counted, not used
  moneyness    how far the strike is out of the money for its own right, in ATRs of the stock:
               CE (K - spot) / ATR, PE (spot - K) / ATR; negative = in the money
  buckets      ITM (< 0) | 0-0.25 | 0.25-0.5 | 0.5-1.0 | 1.0-1.5 | > 1.5 ATR OTM
  value        the p75 spread % of each bucket; a bucket with fewer than MIN_ROWS quotes takes the p75 of all quotes
  a fill       pays half of its bucket's p75 (the engine's half_spread), at the leg's moneyness at that moment

    python -m research.intraday_funnel.calibrate data_cache/intraday_funnel/spread_samples.jsonl
      -> research/intraday_funnel/spread_calibration.json (commit it before step 3 runs; never overwritten)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

from core.ops import intraday_watch as W

HERE = Path(__file__).resolve().parent
CAL = HERE / "spread_calibration.json"
EDGES = [(-math.inf, 0.0, "ITM"), (0.0, 0.25, "0-0.25"), (0.25, 0.5, "0.25-0.5"), (0.5, 1.0, "0.5-1.0"),
         (1.0, 1.5, "1.0-1.5"), (1.5, math.inf, ">1.5")]
MIN_ROWS = 30
PCTL = 0.75
SLOTS = {(10, 0), (11, 30), (13, 0)}          # scripts/intraday_watch.py SPREAD_SLOTS


def moneyness(strike: float, right: str, spot: float, atr: float) -> float:
    """OTM distance in ATRs for the option's own right (negative = ITM)."""
    sg = 1 if right == "CE" else -1
    return sg * (strike - spot) / atr


def bucket(m: float) -> str:
    for lo, hi, name in EDGES:
        if lo <= m < hi:
            return name
    return EDGES[-1][2]


def pctl(xs: list[float], q: float = PCTL) -> float:
    """Linear-interpolated percentile (numpy's default)."""
    xs = sorted(xs)
    if not xs:
        return float("nan")
    pos = q * (len(xs) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def spread_pct(bid, ask) -> float | None:
    try:
        bid, ask = float(bid), float(ask)
    except (TypeError, ValueError):
        return None
    if bid <= 0 or ask <= 0 or ask < bid:
        return None
    return (ask - bid) / ((ask + bid) / 2)


def calibrate(rows: list[dict]) -> dict:
    """p75 spread % per moneyness bucket. Pure: the CLI adds provenance."""
    per: dict[str, list[float]] = {name: [] for *_, name in EDGES}
    n_rows = n_noquote = n_bad = 0
    for r in rows:
        n_rows += 1
        s = spread_pct(r.get("bid"), r.get("ask"))
        if s is None:
            n_noquote += 1
            continue
        try:
            m = moneyness(float(r["strike"]), r["right"], float(r["spot"]), float(r["atr"]))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            n_bad += 1
            continue
        per[bucket(m)].append(s)
    every = [s for v in per.values() for s in v]
    allp = pctl(every)
    out = {}
    for *_, name in EDGES:
        xs = per[name]
        own = len(xs) >= MIN_ROWS
        out[name] = dict(n=len(xs), p50=round(pctl(xs, 0.5), 5) if xs else None, p75=round(pctl(xs) if own else allp, 5),
                         source="bucket" if own else f"all quotes (< {MIN_ROWS} in bucket)")
    return dict(buckets=out, p75_all=round(allp, 5), n_rows=n_rows, n_quotes=len(every), n_no_quote=n_noquote,
                n_bad=n_bad)


def half_spread(cal: dict, strike: float, right: str, spot: float, atr: float) -> float:
    """Half the calibrated p75 spread for a fill at this moneyness (fraction of the traded price)."""
    return cal["buckets"][bucket(moneyness(strike, right, spot, atr))]["p75"] / 2


def load(path: Path = CAL) -> dict:
    if not path.exists():
        raise SystemExit(f"{path} missing: freeze the calibration first (python -m research.intraday_funnel.calibrate ...)")
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("samples", type=Path)
    ap.add_argument("--out", type=Path, default=CAL)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists: the calibration is frozen (prereg). Not overwritten.")
    raw = a.samples.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    ats = [r["at"] for r in rows if r.get("at")]
    full, any_ = W.spread_sessions(ats, SLOTS)
    if not W.spread_ready(ats, SLOTS):
        raise SystemExit(f"not ready: {full} full sessions, {any_} sessions in all "
                         f"(needs {W.SPREAD_FULL_MIN} full and {W.SPREAD_SESSIONS} in all). Nothing written.")
    cal = calibrate(rows)
    sessions = sorted({a_[:10] for a_ in ats})
    cal.update(frozen_at=datetime.now().isoformat(timespec="seconds"), samples_sha256=hashlib.sha256(raw).hexdigest(),
               sessions=sessions, full_sessions=full, definition=__doc__.split("Definitions")[1].split("python -m")[0].strip())
    a.out.write_text(json.dumps(cal, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} rows, {cal['n_quotes']} quotes over {sessions}; p75 all {cal['p75_all']:.2%}")
    for name, b in cal["buckets"].items():
        print(f"  {name:>9}: n {b['n']:>6}  p75 {b['p75']:.2%}  ({b['source']})")
    print(f"-> {a.out}. Commit it before running step 3.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
