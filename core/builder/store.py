"""Builder data on disk (docs/BUILDER_PLAN_2026-12-13.md, phase 2), sized for the 1 GB VM.

data_cache/builder/
  options.sqlite      one row per fetched option contract-day: (index, day, expiry, req_strike, right) ->
                      strike used, 1-minute bars as JSON. Read lazily: a run loads only its contracts.
  expiries.json       {day: {index: [listed expiries]}} from the NSE F&O bhavcopy (the D-1 file is used on D).
  index_3m/, index_5m/, futvol_5m/   bar CSVs (ts_ist, open, high, low, close[, volume]).
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parents[2]
BDIR = ROOT / "data_cache" / "builder"

SCHEMA = """CREATE TABLE IF NOT EXISTS opt (
  idx TEXT NOT NULL, day TEXT NOT NULL, expiry TEXT NOT NULL, req_strike INTEGER NOT NULL, rgt TEXT NOT NULL,
  strike INTEGER, bars TEXT NOT NULL, PRIMARY KEY (idx, day, expiry, req_strike, rgt))"""


class OptionStore:
    """Mapping-like view of options.sqlite: key (index, day, expiry, req_strike, right) -> (strike, {HH:MM: bar})."""

    def __init__(self, path: Path = BDIR / "options.sqlite"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path))
        self.db.execute(SCHEMA)
        self._cache: dict = {}

    def _get(self, key):
        if key in self._cache:
            return self._cache[key]
        r = self.db.execute("SELECT strike, bars FROM opt WHERE idx=? AND day=? AND expiry=? AND req_strike=? AND rgt=?",
                            tuple(key)).fetchone()
        v = None if r is None else (r[0], {b[0]: b for b in json.loads(r[1])})
        if len(self._cache) > 4000:
            self._cache.clear()
        self._cache[key] = v
        return v

    def __contains__(self, key) -> bool:
        return self._get(key) is not None

    def __getitem__(self, key):
        v = self._get(key)
        if v is None:
            raise KeyError(key)
        return v

    def have(self, keys: Iterable) -> set:
        return {k for k in keys if self.db.execute(
            "SELECT 1 FROM opt WHERE idx=? AND day=? AND expiry=? AND req_strike=? AND rgt=?", tuple(k)).fetchone()}

    def put(self, key, strike: Optional[int], bars: list):
        self.db.execute("INSERT OR REPLACE INTO opt VALUES (?,?,?,?,?,?,?)", (*key, strike, json.dumps(bars)))
        self._cache.pop(tuple(key), None)

    def commit(self):
        self.db.commit()

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM opt").fetchone()[0]


def load_expiries(path: Path = BDIR / "expiries.json") -> dict:
    """{date: {index: obj with .expiries (set of dates)}}: the shape engine.load_market expects."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return {date.fromisoformat(d): {n: SimpleNamespace(expiries={date.fromisoformat(x) for x in xs}) for n, xs in v.items()}
            for d, v in raw.items()}


def export_expiries(fo: dict, path: Path = BDIR / "expiries.json"):
    out = {d.isoformat(): {n: sorted(x.isoformat() for x in day.expiries) for n, day in v.items()} for d, v in sorted(fo.items())}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")


def bars_path(kind: str, name: str) -> Path:
    """kind: index_3m / index_5m / futvol_5m. The builder copy if present, else the research cache."""
    p = BDIR / kind / f"{name}.csv"
    return p if p.exists() else ROOT / "data_cache" / kind / f"{name}.csv"
