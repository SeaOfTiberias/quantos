"""
QuantOS — Strategy Builder routes (cockpit #/builder; docs/BUILDER_PLAN_2026-12-13.md)
──────────────────────────────────────────────────────────────────────────────────────
  GET  /lab/builder/meta              indicator types, operands, operators, presets, data window, trial count
  POST /lab/builder/runs              {"spec": {...}, "fetch": false} -> {"id"}: validates, starts one job
  POST /lab/builder/runs/{id}/fetch   fetch the run's missing option contracts from Breeze, then grade
                                      (?skip=true: grade now on the cached contracts; signals without prices are counted, not priced)
  GET  /lab/builder/runs              recent runs (id, name, state, trades, pass)
  GET  /lab/builder/runs/{id}         status + result (gates, by year, equity, trades)

Each run is a separate process (core/builder/job.py), one at a time (409 while one is running), so the VM's
API never holds a backtest in memory. Every completed distinct rule is a logged trial (N in the deflated
Sharpe). Research only: backtests on index/option history; no orders, no account data.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException

from core.builder import job as J
from core.builder.presets import PRESETS
from core.builder.spec import DAILY, IND_TYPES, OPS, PRICE, SpecError, parse

router = APIRouter(prefix="/lab/builder", tags=["builder"])
ROOT = Path(__file__).resolve().parents[2]
IST = timezone(timedelta(hours=5, minutes=30))
STALE_LOCK_S = 3 * 3600


def _busy() -> str | None:
    lock = J.home() / "lock"
    if not lock.exists():
        return None
    if time.time() - lock.stat().st_mtime > STALE_LOCK_S:
        lock.unlink(missing_ok=True)
        return None
    rid = lock.read_text(encoding="utf-8").strip()
    st = J.run_dir(rid) / "status.json"
    if st.exists() and json.loads(st.read_text(encoding="utf-8")).get("state") in ("done", "error", "needs_fetch"):
        lock.unlink(missing_ok=True)
        return None
    return rid


def _limit():                                     # Linux only: cap the job's address space
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (2_500_000_000, 2_500_000_000))
    except Exception:                             # noqa: BLE001
        pass


def _spawn(rid: str):
    b = _busy()
    if b:
        raise HTTPException(409, f"another run is in progress ({b}); try again when it finishes")
    J.home().mkdir(parents=True, exist_ok=True)
    (J.home() / "lock").write_text(rid, encoding="utf-8")
    log = open(J.run_dir(rid) / "job.log", "a", encoding="utf-8")
    kw = dict(cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    if os.name == "posix":
        kw["preexec_fn"] = _limit
    subprocess.Popen([sys.executable, "-m", "core.builder.job", rid], **kw)


@router.get("/meta")
def meta():
    from core.builder.engine import BASE_TRIALS
    data_end = None
    try:
        from core.builder.store import BDIR
        data_end = max(json.loads((BDIR / "expiries.json").read_text(encoding="utf-8")))
    except Exception:                             # noqa: BLE001
        pass
    return {"indicator_types": {k: list(v) for k, v in IND_TYPES.items()}, "price": list(PRICE),
            "daily": {k: list(v) for k, v in DAILY.items()} | {"daily_atr": []}, "ops": list(OPS),
            "presets": PRESETS, "window": [J.START.isoformat(), data_end],
            "trials": {"base": BASE_TRIALS, "builder_rules": len({t["hash"] for t in J.trials()})}}


@router.post("/runs")
def start_run(body: dict = Body(...)):
    spec = body.get("spec")
    if not isinstance(spec, dict):
        raise HTTPException(422, "body needs a 'spec' object")
    try:
        parse(spec)
    except SpecError as e:
        raise HTTPException(422, f"rule not valid: {e}")
    b = _busy()
    if b:
        raise HTTPException(409, f"another run is in progress ({b}); try again when it finishes")
    rid = datetime.now(IST).strftime("%Y%m%d-%H%M%S-") + J.spec_hash(spec)[:6] + "-" + os.urandom(2).hex()
    d = J.run_dir(rid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    (d / "request.json").write_text(json.dumps({"fetch": bool(body.get("fetch"))}), encoding="utf-8")
    (d / "status.json").write_text(json.dumps({"state": "queued", "name": spec.get("name")}), encoding="utf-8")
    _spawn(rid)
    return {"id": rid}


@router.post("/runs/{rid}/fetch")
def fetch_run(rid: str, skip: bool = False):
    d = J.run_dir(rid)
    if not (d / "spec.json").exists():
        raise HTTPException(404, "unknown run")
    b = _busy()
    if b:
        raise HTTPException(409, f"another run is in progress ({b}); try again when it finishes")
    (d / "request.json").write_text(json.dumps({"skip": True} if skip else {"fetch": True}), encoding="utf-8")
    (d / "status.json").write_text(json.dumps({"state": "queued", "name": json.loads((d / "spec.json").read_text(encoding="utf-8")).get("name")}), encoding="utf-8")
    _spawn(rid)
    return {"id": rid}


@router.get("/runs")
def list_runs(limit: int = 30):
    root = J.home() / "runs"
    out = []
    for d in sorted(root.glob("*"), reverse=True)[:max(1, min(limit, 200))] if root.exists() else []:
        st = json.loads((d / "status.json").read_text(encoding="utf-8")) if (d / "status.json").exists() else {}
        sp = json.loads((d / "spec.json").read_text(encoding="utf-8")) if (d / "spec.json").exists() else {}
        out.append({"id": d.name, "name": sp.get("name"), "underlying": sp.get("underlying"), "state": st.get("state"),
                    "n_trades": st.get("n_trades"), "passed": st.get("passed"), "message": st.get("message")})
    return {"runs": out}


@router.get("/runs/{rid}")
def get_run(rid: str):
    d = J.run_dir(rid)
    if not (d / "spec.json").exists():
        raise HTTPException(404, "unknown run")
    st = json.loads((d / "status.json").read_text(encoding="utf-8")) if (d / "status.json").exists() else {}
    st.pop("trace", None) if st.get("state") != "error" else None
    res = json.loads((d / "result.json").read_text(encoding="utf-8")) if (d / "result.json").exists() else None
    return {"id": rid, "spec": json.loads((d / "spec.json").read_text(encoding="utf-8")), "status": st, "result": res}
