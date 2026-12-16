"""
QuantOS — Dashboard-Triggered Fyers Token Refresh
──────────────────────────────────────────────────
Fyers has no refresh-token flow for third-party apps — a human has to
log in on Fyers' own page daily (see agent/auth/fyers_auth.py's module
docstring). That login step is irreducible and stays manual. This
replaces the REST of the previous "SSH in, activate venv, run a script,
paste a code into a terminal" flow with two dashboard-facing calls,
reusing fyers_auth.py's exact session-creation/parse/exchange logic
(single source of truth, not a second implementation):

  POST /auth/fyers/start    -> generates the Fyers login URL server-side
  GET  /auth/fyers/callback -> (added 2026-12-16) Fyers' redirect lands here
                                when the app's redirect URL is this VM; same
                                exchange as /complete, then back to the
                                cockpit -- no pasting, works on a phone
  POST /auth/fyers/complete -> exchanges a pasted code for a real token,
                                writes it to the same path
                                quantos-token-refreshed.path already
                                watches (so the existing token-gated
                                batch — spread-probe, rotation-pilot,
                                paper-momentum, momentum-shortlist —
                                fires automatically, no new plumbing
                                needed there), then restarts
                                quantos-agent so it picks up the fresh
                                token too.

No new auth dependency beyond nginx's existing Basic auth in front of
this whole API (see deploy/nginx/quantos-cockpit.conf) — same protection
model as every other cockpit-facing route (signals/market/discovery/...).
require_cloud_secret (used by /agent/halt) is for the AGENT calling INTO
this API, not the browser calling it, so it doesn't apply here.

The agent restart runs `sudo systemctl restart quantos-agent` directly.
No new sudo grant is being made by adding this: the VM's `ubuntu` user
(quantos-cloud-api.service's own User=) already has unrestricted
passwordless sudo (confirmed via `sudo -l`, same "hobby-project risk
level" tradeoff already documented for this box's lack of TLS — see
deploy/nginx/quantos-cockpit.conf's own comment). The command is still
hardcoded with no user-supplied input reaching the shell, so a bug in
THIS route specifically can't be tricked into running something else,
even though the underlying OS-level door is already open regardless.
"""

from __future__ import annotations

import html
import logging
import subprocess
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from agent.auth.fyers_auth import TOKEN_PATH, exchange_auth_code, generate_auth_url, load_config, save_token

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth/fyers", tags=["auth"])

CONFIG_PATH = "agent/config.yaml"
AGENT_SERVICE = "quantos-agent"
RESTART_TIMEOUT_SECS = 15


CALLBACK_PATH = "/auth/fyers/callback"


def _returns_here(config: dict) -> bool:
    """True when the Fyers app's redirect URL is our own callback, so the browser comes back to
    the cockpit by itself (no copying the URL back). Otherwise the paste flow is the only way."""
    uri = str(config.get("credentials", {}).get("redirect_uri", ""))
    return urlparse(uri).path.rstrip("/") == CALLBACK_PATH


@router.post("/start")
async def start_fyers_login():
    """Returns the Fyers login URL -- no side effects, safe to call repeatedly.
    returns_here tells the cockpit whether Fyers will send the browser back to /auth/fyers/callback
    (open the login in the same tab) or to Fyers' own page (new tab, paste the URL back)."""
    try:
        config = load_config(CONFIG_PATH)
        auth_url = generate_auth_url(config)
    except Exception as e:
        logger.error("Fyers auth URL generation failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    return {"auth_url": auth_url, "returns_here": _returns_here(config)}


def _page(ok: bool, text: str) -> HTMLResponse:
    """Result page for the redirect. On success it goes back to the cockpit by itself after 2 s
    (on a phone there is no other tab to go back to)."""
    colour = "#22c55e" if ok else "#ef4444"
    back = "<meta http-equiv='refresh' content='2;url=/#/'>" if ok else ""
    body = (f"<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width'>{back}"
            f"<title>Fyers login</title>"
            f"<body style='background:#0A0E1A;color:#e5e7eb;font-family:monospace;padding:32px'>"
            f"<h2 style='color:{colour}'>{'Fyers connected' if ok else 'Fyers login failed'}</h2>"
            f"<p>{html.escape(text)}</p><p><a style='color:#60a5fa' href='/#/'>Back to the cockpit</a></p></body>")
    return HTMLResponse(body, status_code=200 if ok else 400)


@router.get("/callback")
async def fyers_callback(request: Request):
    """Fyers sends the browser here after login (when the app's redirect URL is
    https://<vm>/auth/fyers/callback) with ?s=ok&auth_code=...&state=quantos. Same exchange, save
    and agent restart as /complete, then back to the cockpit."""
    q = request.query_params
    code = q.get("auth_code") or q.get("code") or ""
    if q.get("s", "ok") != "ok" or not code:
        return _page(False, f"Fyers did not return a login code ({q.get('message') or q.get('s') or 'no code'}). "
                            "Log in again from the cockpit.")
    try:
        config = load_config(CONFIG_PATH)
        access_token = await run_in_threadpool(exchange_auth_code, config, code)
    except (ValueError, RuntimeError) as e:
        return _page(False, f"{e}. Log in again from the cockpit.")
    except Exception as e:
        logger.error("Fyers token exchange failed unexpectedly: %s", e)
        return _page(False, "Unexpected error; see the cloud API log.")
    save_token(access_token)
    restarted, detail = await run_in_threadpool(_restart_agent)
    note = "Token saved." if restarted else f"Token saved; agent restart failed ({detail})."
    return _page(True, f"{note} Going back to the cockpit...")


class CompleteRequest(BaseModel):
    code: str  # the pasted redirect URL, or just the auth_code value


@router.post("/complete")
async def complete_fyers_login(body: CompleteRequest):
    """Exchanges the pasted code for a real access token, persists it,
    and restarts quantos-agent. Returns 400 (not 500) on a bad/expired
    code -- that's a normal retry-with-a-fresh-login case, not a server
    error."""
    try:
        config = load_config(CONFIG_PATH)
        access_token = exchange_auth_code(config, body.code)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Fyers token exchange failed unexpectedly: %s", e)
        raise HTTPException(status_code=500, detail=str(e))

    save_token(access_token)
    restarted, detail = _restart_agent()
    return {"status": "ok", "agent_restarted": restarted, "restart_detail": detail}


def _restart_agent() -> tuple[bool, str]:
    """Best-effort: the token is already saved by the time this runs, so
    a restart failure here is reported back but doesn't undo that --
    the existing token-refreshed.path pipeline still fires regardless,
    and a manual `sudo systemctl restart quantos-agent` remains the
    fallback exactly like every other step in this flow used to be."""
    try:
        result = subprocess.run(
            ["sudo", "/usr/bin/systemctl", "restart", AGENT_SERVICE],
            capture_output=True, text=True, timeout=RESTART_TIMEOUT_SECS,
        )
        if result.returncode == 0:
            return True, "restarted"
        return False, f"systemctl exited {result.returncode}: {result.stderr.strip()}"
    except Exception as e:
        logger.error("Agent restart failed: %s", e)
        return False, str(e)


@router.get("/status")
async def fyers_status():
    """Whether the Fyers token file was written today (IST). Fyers tokens
    expire daily, so 'written today' is what the cockpit's header chip shows;
    it doesn't call Fyers."""
    from datetime import datetime, timedelta, timezone
    ist = timezone(timedelta(hours=5, minutes=30))
    try:
        at = datetime.fromtimestamp(TOKEN_PATH.stat().st_mtime, ist)
    except OSError:
        return {"refreshed_today": False, "at": None}
    return {"refreshed_today": at.date() == datetime.now(ist).date(), "at": at.isoformat(timespec="seconds")}
