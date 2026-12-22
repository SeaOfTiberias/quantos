"""
QuantOS — order release routes (cockpit #/release, user 2026-11-16)
───────────────────────────────────────────────────────────────────
The order rule is unchanged (code drafts, code checks, the user releases); this page replaces
typing `qorder.py --yes` on the VM.

GET  /release                 mode (paper / live / off), tickets (pending first), the setup state
POST /release/{id}/release    {code, qty_scale?}: a 6-digit code from the user's authenticator
                              app, then every leg goes through core/orders/gateway.Gateway.place
                              (the checks on a fresh quote, then the journal)
POST /release/{id}/reject     drop a pending ticket
POST /release/kill            turn the kill switch ON (stops every new order). Turning it OFF
                              stays a deliberate step: scripts/enable-orders.ps1 from the PC.
GET  /release/positions       open option positions at the broker, paired into spreads, with what
                              closing gets at the touch and the P&L against the average prices
POST /release/close           {id, code}: the user closes one position (user 2026-12-22: the broker
                              app has no clean spread close). A 6-digit code, then core/orders/spreads
                              runs it in the background (short leg bought back first); poll
GET  /release/close/{job}     for its result. One close at a time.

Paper first: the page sends live only when BOTH `orders.live: true` and
`orders.release_page: live` are in agent/config.yaml; anything else journals paper orders.
Rule-driven exits stay with the position manager; a close here is the user's own decision, released
with a code like an entry, through the same gateway checks and journal. The /release prefix must be in the VM's
nginx allowlist (deploy/nginx/quantos-locations.conf); the cockpit's basic auth covers it.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.orders import spreads as SP
from core.orders import tickets as tk
from core.orders.gateway import KILL_SWITCH, JOURNAL
from core.orders.totp import Verifier

router = APIRouter(prefix="/release", tags=["release"])

CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "agent" / "config.yaml"
ACCOUNT = "icici-spouse"


def orders_cfg() -> dict:
    try:
        import yaml
        return (yaml.safe_load(CONFIG_PATH.read_text()) or {}).get("orders") or {}
    except Exception:
        return {}


def mode(cfg: Optional[dict] = None) -> str:
    cfg = orders_cfg() if cfg is None else cfg
    if KILL_SWITCH.exists():
        return "off"
    return "live" if cfg.get("live") and cfg.get("release_page") == "live" else "paper"


_breeze = {"token": None, "client": None}
_breeze_lock = threading.Lock()


def breeze_client():
    """One Breeze client per session token, reused across requests (user 2026-12-22: each new
    client re-downloads ICICI's SecurityMaster.zip; when ICICI's server resets those downloads,
    every page poll hung for minutes and the phone gave up with "Load failed"). A new token
    (the morning login) builds a new client; one builder at a time."""
    from agent.auth import breeze_auth
    rec = breeze_auth.load_session() or {}
    if not breeze_auth.session_is_today(rec):
        return breeze_auth.connect()                  # raises the usual "log in from the cockpit"
    tok = rec.get("session_token")
    with _breeze_lock:
        if _breeze["client"] is None or _breeze["token"] != tok:
            _breeze.update(client=breeze_auth.connect(), token=tok)
        return _breeze["client"]


def make_gateway(live: bool):
    """The same gateway qorder uses; patched in tests."""
    from core.orders.gateway import Gateway, limits_from
    return Gateway(breeze_client(), account=ACCOUNT, live=live, limits=limits_from(orders_cfg()))


store = tk.Store()
verifier = Verifier()


class ReleaseBody(BaseModel):
    code: str = Field(..., min_length=6, max_length=6)
    qty_scale: Optional[float] = None


def _recent_journal(n: int = 10) -> list[dict]:
    if not JOURNAL.exists():
        return []
    out = []
    for line in JOURNAL.read_text().splitlines()[-n:]:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        i = r.get("intent") or {}
        out.append(dict(ts=r.get("ts"), kind=r.get("kind"), live=r.get("live"), ok=r.get("ok"), sent=r.get("sent"),
                        code=i.get("code"), action=i.get("action"), qty=i.get("qty"), price=i.get("price"),
                        purpose=i.get("purpose"), reasons=r.get("reasons")))
    return out[::-1]


@router.get("")
def list_tickets():
    m = mode()
    ts = store.all()
    ts.sort(key=lambda t: (t["status"] != "pending", t["created"]), reverse=False)
    return dict(mode=m, kill_switch=KILL_SWITCH.exists(), codes_ready=verifier.configured(),
                tickets=ts, journal=_recent_journal())


@router.post("/{tid}/release")
def release(tid: str, body: ReleaseBody):
    m = mode()
    if m == "off":
        raise HTTPException(status_code=409, detail="the kill switch is on: no orders")
    t = store.get(tid)
    if t is None:
        raise HTTPException(status_code=404, detail="no such ticket")
    if t["status"] != "pending":
        raise HTTPException(status_code=409, detail=f"ticket is {t['status']}")
    bad = verifier.check(body.code)
    if bad:
        raise HTTPException(status_code=403, detail=bad)
    g = make_gateway(live=(m == "live"))
    price = None
    try:
        q = g.quote(tk.intent_from(t["legs"][0]))
        if q.get("bid") and q.get("ask"):
            price = (q["bid"] + q["ask"]) / 2
    except Exception:
        price = None                      # the gateway's own checks still need a fresh quote
    try:
        return store.release(tid, g, qty_scale=body.qty_scale, price=price, background=_spawn)
    except KeyError:
        raise HTTPException(status_code=404, detail="no such ticket")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/{tid}/reject")
def reject(tid: str):
    try:
        return store.reject(tid)
    except KeyError:
        raise HTTPException(status_code=404, detail="no such ticket")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/kill")
def kill_on():
    KILL_SWITCH.parent.mkdir(parents=True, exist_ok=True)
    KILL_SWITCH.write_text("on from the release page\n")
    return dict(kill_switch=True)


# ─── closing a position (user 2026-12-22) ────────────────────────────────────

JOBS_PATH = Path.home() / ".quantos" / "close_jobs.json"
_jobs_lock = threading.Lock()


def _jobs() -> dict:
    try:
        return json.loads(JOBS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_job(j: dict) -> None:
    with _jobs_lock:
        d = _jobs()
        d[j["id"]] = j
        d = dict(sorted(d.items(), key=lambda kv: kv[1]["created"])[-50:])
        JOBS_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = JOBS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1, default=str), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, JOBS_PATH)


def _spawn(fn) -> None:
    """Run the close off the request thread (two worked legs can take a minute); patched in tests."""
    threading.Thread(target=fn, daemon=True).start()


def _quotes(g, o: dict) -> dict:
    strikes = [o["long_k"], o["short_k"]] if o["kind"] == "spread" else [o["strike"]]
    out = {}
    for k in strikes:
        try:
            q = g.quote(SP.option_leg(o["code"], date.fromisoformat(o["expiry"]), o["right"], k, "buy", 1))
            out[float(k)] = dict(bid=q.get("bid"), ask=q.get("ask"))
        except Exception:
            out[float(k)] = {}
    return out


@router.get("/positions")
def positions():
    m = mode()
    try:
        g = make_gateway(live=False)              # reads only
        groups = SP.group_positions(g.position_rows())
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"couldn't read positions from ICICI: {str(e)[:120]}")
    for o in groups:
        q = _quotes(g, o)
        o["quotes"] = {f"{k:g}": v for k, v in q.items()}
        o["close"] = SP.close_value(o, q)
    running = [j for j in _jobs().values() if j["status"] == "running"]
    return dict(mode=m, codes_ready=verifier.configured(), positions=groups, running=running[-1] if running else None)


class CloseBody(BaseModel):
    id: str
    code: str = Field(..., min_length=6, max_length=6)


@router.post("/close")
def close(body: CloseBody):
    m = mode()
    if m == "off":
        raise HTTPException(status_code=409, detail="the kill switch is on: no orders")
    if any(j["status"] == "running" for j in _jobs().values()):
        raise HTTPException(status_code=409, detail="a close is already running: wait for it")
    bad = verifier.check(body.code)
    if bad:
        raise HTTPException(status_code=403, detail=bad)
    g = make_gateway(live=(m == "live"))
    o = next((x for x in SP.group_positions(g.position_rows()) if x["id"] == body.id), None)
    if o is None:
        raise HTTPException(status_code=409, detail="that position has changed or is closed: reload")
    j = dict(id=uuid.uuid4().hex[:10], created=datetime.now(tk.IST).isoformat(timespec="seconds"),
             position=body.id, mode=m, status="running", result=None)
    _save_job(j)
    exp = date.fromisoformat(o["expiry"])

    def run():
        try:
            if o["kind"] == "spread":
                r = SP.close_spread(g, o["code"], exp, o["right"], o["long_k"], o["short_k"], o["qty"])
            else:
                r = SP.close_single(g, o["code"], exp, o["right"], o["strike"], o["qty"])
            j.update(status="done" if r["ok"] else "stopped", result=r)
        except Exception as e:                                         # noqa: BLE001
            j.update(status="error", result=dict(ok=False, reasons=[f"{type(e).__name__}: {str(e)[:160]}"]))
        j["finished"] = datetime.now(tk.IST).isoformat(timespec="seconds")
        _save_job(j)
    _spawn(run)
    return j


@router.get("/close/{jid}")
def close_job(jid: str):
    j = _jobs().get(jid)
    if j is None:
        raise HTTPException(status_code=404, detail="no such close")
    return j
