"""Round C option fetch, run ON THE VM from ~/quantos (read-only Breeze history; never an order).
Reads ~/.quantos/research_cache/st_rsi_c_requests.csv, appends to ~/.quantos/research_cache/st_rsi_c_options.jsonl.
Resumable; ~90 calls/min; stops on a rate/cap error. A strike with no rows is retried one step up and down."""
import csv, json, sys, time
from pathlib import Path
sys.path.insert(0, ".")
from agent.auth import breeze_auth as B
D = Path.home() / ".quantos/research_cache"
import os
TAG = os.getenv("ST_RSI_TAG", "c")
REQ, OUT = D / f"st_rsi_{TAG}_requests.csv", D / f"st_rsi_{TAG}_options.jsonl"
CODE = {"NIFTY": "NIFTY", "BANKNIFTY": "CNXBAN"}
STEP = {"NIFTY": 50, "BANKNIFTY": 100}
done = set()
if OUT.exists():
    for line in OUT.open():
        r = json.loads(line); done.add((r["index"], r["day"], r["expiry"], r["req_strike"], r.get("right", "CE")))
B.silence_breeze_logs(); b = B.connect()
def get(n, day, exp, k, right="CE"):
    for attempt in range(3):
        try:
            r = b.get_historical_data_v2(interval="1minute", from_date=f"{day}T09:15:00.000Z", to_date=f"{day}T15:30:00.000Z",
                stock_code=CODE[n], exchange_code="NFO", product_type="options", expiry_date=f"{exp}T07:00:00.000Z",
                right="call" if right == "CE" else "put", strike_price=str(k))
        except Exception as e:
            r = {"Status": None, "Error": f"{type(e).__name__}: {e}"}
        time.sleep(0.65)
        err = str(r.get("Error") or "")
        if r.get("Status") == 200:
            return r.get("Success") or []
        if "limit" in err.lower() or "exceed" in err.lower():
            print("RATE/CAP:", err[:200], flush=True); sys.exit(2)
        time.sleep(3)
    return None
reqs = list(csv.DictReader(REQ.open()))
n_new = 0
with OUT.open("a") as fh:
    for q in reqs:
        key = (q["index"], q["day"], q["expiry"], int(q["strike"]), q.get("right") or "CE")
        if key in done: continue
        k0 = int(q["strike"]); got, used = None, None
        for k in (k0, k0 + STEP[q["index"]], k0 - STEP[q["index"]]):
            rows = get(q["index"], q["day"], q["expiry"], k, key[4])
            if rows:
                got, used = rows, k; break
        bars = [[x["datetime"][11:16], x["open"], x["high"], x["low"], x["close"], x.get("volume")] for x in (got or [])]
        fh.write(json.dumps({"index": key[0], "day": key[1], "expiry": key[2], "req_strike": k0, "right": key[4], "strike": used, "bars": bars}) + "\n"); fh.flush()
        n_new += 1
        if n_new % 100 == 0: print(n_new, key, used, len(bars), flush=True)
print("done", n_new, flush=True)
