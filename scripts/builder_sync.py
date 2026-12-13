"""Build the Strategy Builder data folder (data_cache/builder/) from the research caches, on this PC.

    python scripts/builder_sync.py            # options.sqlite (all fetched contracts), expiries.json, bar CSVs

Then copy data_cache/builder/ to the VM (~/quantos/data_cache/builder/). Idempotent; options are upserted."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.builder.store import BDIR, OptionStore, export_expiries  # noqa: E402


def main() -> int:
    BDIR.mkdir(parents=True, exist_ok=True)
    st = OptionStore()
    n = 0
    for f in sorted((ROOT / "data_cache/st_rsi_c").glob("options*.jsonl")):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                st.put((r["index"], r["day"], r["expiry"], r["req_strike"], r.get("right") or "CE"), r["strike"], r["bars"])
                n += 1
        st.commit()
    print(f"options: {n} lines read, {st.count()} contract-days in {st.path}")
    from research.atr_vwap import index_options as IO
    export_expiries(IO.load())
    print("expiries.json written")
    for kind in ("index_3m", "index_5m", "futvol_5m"):
        (BDIR / kind).mkdir(exist_ok=True)
        for name in ("NIFTY", "BANKNIFTY"):
            shutil.copy2(ROOT / "data_cache" / kind / f"{name}.csv", BDIR / kind / f"{name}.csv")
    print("bars copied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
