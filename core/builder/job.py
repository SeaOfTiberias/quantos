"""One builder run, in its own process (the API spawns it; one at a time, so the 1 GB VM is never asked for two).

    python -m core.builder.job <run_id>

Run folder ~/.quantos/builder/runs/<run_id>/: spec.json, request.json ({"fetch": bool}), status.json, result.json.
Trial registry ~/.quantos/builder/trials.jsonl: one line per distinct rule that completed (N for the deflated
Sharpe = 443 ST-RSI trials + distinct builder rules). Research only: no order, no account data."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import traceback
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
START = date(2019, 4, 1)
MAX_FETCH = 6000


def home() -> Path:
    o = os.getenv("QUANTOS_HOME_DIR")
    return (Path(o) if o else Path.home() / ".quantos") / "builder"


def run_dir(rid: str) -> Path:
    return home() / "runs" / rid


def spec_hash(spec: dict) -> str:
    keep = {k: v for k, v in spec.items() if k != "name"}
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:16]


def trials() -> list[dict]:
    p = home() / "trials.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def n_trials_for(h: str) -> int:
    from core.builder.engine import BASE_TRIALS
    seen = {t["hash"] for t in trials()}
    return BASE_TRIALS + len(seen | {h})


def _status(rid: str, **kw):
    p = run_dir(rid) / "status.json"
    st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    st.update(kw, updated=datetime.now(IST).isoformat(timespec="seconds"))
    p.write_text(json.dumps(st), encoding="utf-8")


def _f(x):
    return None if x is None or (isinstance(x, float) and x != x) else (round(x, 4) if isinstance(x, float) else x)


def summarize(r, h: str) -> dict:
    from core.builder.engine import SEEN_START
    ts = r.trades
    cum, cum_rs, eq = 0.0, 0.0, []
    for t in ts:
        cum += t.net
        cum_rs += t.rupees
        eq.append(dict(t=t.d.isoformat(), bps=round(cum, 2), rs=round(cum_rs)))
    g = r.gates or {}
    gates = None
    if g:
        gates = {k: (_f(v) if not isinstance(v, dict) else {a: _f(b) for a, b in v.items()}) for k, v in g.items()}
    rows = [dict(d=t.d.isoformat(), n=t.n_in_day, entry=t.entry_t, exit=t.exit_t, reason=t.reason, idx_in=round(t.idx_in, 2),
                 idx_out=round(t.idx_out, 2), net_bps=round(t.net, 2), rupees=round(t.rupees), seen=t.d >= SEEN_START,
                 legs=[dict(contract=f.contract, p0=f.p0, p1=f.p1, how=f.exit_how, net_pts=round(f.net_pts, 2), lots=f.lots)
                       for f in t.legs]) for t in ts]
    return dict(hash=h, signals=r.signals, n_trades=len(ts), missing=r.missing, gates=gates,
                by_year=[{k: _f(v) for k, v in y.items()} for y in r.by_year], equity=eq, trades=rows,
                rupees_total=round(sum(t.rupees for t in ts)), gross_rupees_total=round(sum(t.gross_pts * t.lot for t in ts)),
                lot_note="1 unit of each leg's lots at 2026 lot sizes (NIFTY 65, BANKNIFTY 30)")


def main(rid: str) -> int:
    from core.builder import engine as B
    from core.builder.spec import parse
    from core.builder.store import OptionStore, load_expiries
    d = run_dir(rid)
    raw = json.loads((d / "spec.json").read_text(encoding="utf-8"))
    req = json.loads((d / "request.json").read_text(encoding="utf-8")) if (d / "request.json").exists() else {}
    lock = home() / "lock"
    try:
        _status(rid, state="running", message="loading data", pid=os.getpid())
        lock.write_text(rid, encoding="utf-8")
        spec = parse(raw)
        fo = load_expiries()
        store = OptionStore()
        end = max(fo)
        m = B.load_market(spec.underlying, spec.timeframe, fo, START, end, spec.square_off)
        ops = B.operands(m, spec)
        sigs = B.signals(m, spec, ops)
        keys = sorted({k for s in sigs for leg in spec.legs if leg.kind == "option" for k in [B.leg_key(m, s, leg)] if k})
        missing = [k for k in keys if k not in store]
        if req.get("skip"):
            missing = []                       # grade on what is cached; unpriced signals show in result["missing"]
        if missing and not req.get("fetch"):
            _status(rid, state="needs_fetch", message=f"{len(sigs)} signals; {len(missing)} option contract-days not cached",
                    missing=len(missing), est_minutes=round(len(missing) * 1.0 / 60, 1), signals=len(sigs))
            return 0
        if missing:
            if len(missing) > MAX_FETCH:
                _status(rid, state="error", message=f"{len(missing)} contracts to fetch is over the {MAX_FETCH} cap: narrow the rule")
                return 1
            from core.builder.fetch import RateLimited, fetch
            _status(rid, state="fetching", message=f"fetching {len(missing)} contracts from ICICI Breeze", done=0, total=len(missing))
            t0 = time.time()
            try:
                fetch(missing, store, progress=lambda j, n: j % 10 == 0 and _status(rid, done=j, total=n,
                                                                                     eta_s=round((time.time() - t0) / j * (n - j))))
            except RateLimited as e:
                _status(rid, state="error", message=f"Breeze rate limit / daily cap: {e}; run again later (fetched part is kept)")
                return 1
        _status(rid, state="running", message="pricing and grading")
        h = spec_hash(raw)
        n = n_trials_for(h)
        r = B.run(spec, fo, store, START, end, n, market=m)
        out = summarize(r, h) | dict(n_trials=n, name=spec.name, underlying=spec.underlying, window=[START.isoformat(), end.isoformat()])
        (d / "result.json").write_text(json.dumps(out, default=str), encoding="utf-8")
        if r.trades and h not in {t["hash"] for t in trials()}:
            g = r.gates or {}
            with open(home() / "trials.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(dict(hash=h, run=rid, name=spec.name, at=datetime.now(IST).isoformat(timespec="seconds"),
                                         n_trades=len(r.trades), passed=bool(g.get("pass")))) + "\n")
        _status(rid, state="done", message=f"{len(r.trades)} trades", n_trades=len(r.trades),
                passed=bool((r.gates or {}).get("pass")), n_trials=n)
        return 0
    except Exception as e:                                                 # noqa: BLE001
        msg = f"{type(e).__name__}: {str(e)[:300]}"
        if "session" in str(e).lower() and "icici" in str(e).lower():
            msg = "ICICI Direct session missing: log in from the cockpit chip, then press Fetch again"
        _status(rid, state="error", message=msg, trace=traceback.format_exc()[-1500:])
        return 1
    finally:
        try:
            if lock.exists() and lock.read_text(encoding="utf-8") == rid:
                lock.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
