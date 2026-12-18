"""Intraday funnel option fetch, run ON THE VM from ~/quantos (read-only Breeze history; never an order).

Reads ~/.quantos/research_cache/if_<tag>_requests.csv (sym, day, expiry, strike, right), resolves each NSE symbol
to its ICICI code with get_names (exact NSE match only; cached in if_icici_codes.json), and appends the 1-minute
bars of every request to if_<tag>_options.jsonl. Resumable: a request already in the output is skipped. Stops on
a rate/cap error. A request with no rows is written with rows=[] (an untraded strike is data, not an error).

    .venv/bin/python research/intraday_funnel/fetch_vm.py <tag>
"""
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from agent.auth import breeze_auth as B  # noqa: E402

D = Path.home() / ".quantos" / "research_cache"
TAG = sys.argv[1] if len(sys.argv) > 1 else "worked"
REQ, OUT, CODES = D / f"if_{TAG}_requests.csv", D / f"if_{TAG}_options.jsonl", D / "if_icici_codes.json"
PAUSE = 0.65

B.silence_breeze_logs()
b = B.connect()
codes = json.loads(CODES.read_text()) if CODES.exists() else {}


def code(sym: str):
    if sym not in codes:
        n = b.get_names(exchange_code="NSE", stock_code=sym) or {}
        codes[sym] = (str(n.get("isec_stock_code") or "").strip().upper()
                      if str(n.get("exchange_stock_code") or "").strip().upper() == sym else None)
        CODES.write_text(json.dumps(codes, indent=1))
        time.sleep(PAUSE)
    return codes[sym]


def get(c, day, exp, k, right):
    for _ in range(3):
        try:
            r = b.get_historical_data_v2(interval="1minute", from_date=f"{day}T09:15:00.000Z", to_date=f"{day}T15:30:00.000Z",
                                         stock_code=c, exchange_code="NFO", product_type="options",
                                         expiry_date=f"{exp}T07:00:00.000Z", right="call" if right == "CE" else "put",
                                         strike_price=str(int(k) if float(k).is_integer() else k))
        except Exception as e:                                            # noqa: BLE001
            r = {"Status": None, "Error": f"{type(e).__name__}: {e}"}
        time.sleep(PAUSE)
        err = str(r.get("Error") or "")
        if r.get("Status") == 200:
            return r.get("Success") or []
        if "limit" in err.lower() or "exceed" in err.lower():
            print("RATE/CAP:", err[:200], flush=True)
            sys.exit(2)
        time.sleep(3)
    return None


done = set()
if OUT.exists():
    for line in OUT.open():
        r = json.loads(line)
        done.add((r["sym"], r["day"], r["expiry"], float(r["strike"]), r["right"]))
reqs = list(csv.DictReader(REQ.open()))
n_new = n_empty = n_fail = 0
with OUT.open("a") as fh:
    for q in reqs:
        key = (q["sym"], q["day"], q["expiry"], float(q["strike"]), q["right"])
        if key in done:
            continue
        c = code(q["sym"])
        if not c:
            fh.write(json.dumps(dict(sym=key[0], day=key[1], expiry=key[2], strike=key[3], right=key[4], code=None,
                                     rows=[], note="no ICICI code")) + "\n")
            n_fail += 1
            continue
        rows = get(c, q["day"], q["expiry"], key[3], key[4])
        if rows is None:
            n_fail += 1
            continue
        keep = [dict(t=r["datetime"], o=float(r["open"]), h=float(r["high"]), l=float(r["low"]), c=float(r["close"]),
                     v=int(float(r.get("volume") or 0))) for r in rows]
        fh.write(json.dumps(dict(sym=key[0], day=key[1], expiry=key[2], strike=key[3], right=key[4], code=c,
                                 rows=keep)) + "\n")
        fh.flush()
        n_new += 1
        n_empty += not keep
        if n_new % 100 == 0:
            print(f"{n_new} fetched ({n_empty} empty)", flush=True)
print(f"done: {n_new} new, {n_empty} empty, {n_fail} failed, {len(reqs)} requests")
