"""Builder rule format (v1): a JSON-able dict, validated into dataclasses.

Example (the user's Quantman setup, round F, buy CE, version A):
{
  "name": "Quantman ST-RSI 4-condition",
  "underlying": "NIFTY", "timeframe": 3,
  "indicators": {"st": {"type": "supertrend", "period": 10, "mult": 2},
                 "rsi": {"type": "rsi", "period": 14},
                 "bb": {"type": "bb", "period": 20, "mult": 2}},
  "entry": {"all": [["close", ">", "st"], ["rsi", ">", 70], ["close", ">", "pivot.r1"], ["close", ">", "bb.upper"]]},
  "exit": {"any": [["close", "<", "st"]]},
  "window": {"first": "09:18", "last": "15:00", "square_off": "15:15"},
  "days": "all", "max_trades_per_day": 1,
  "legs": [{"action": "buy", "kind": "option", "right": "CE", "strike_offset": 0, "expiry": "current", "lots": 1}]
}

Operands: a number; "open" / "high" / "low" / "close"; an indicator name ("rsi", "st" = Supertrend line, "st.dir"
= +1 up / -1 down, "bb.upper|mid|lower", "ema20" style names for ema/sma/atr); daily values of the previous
session: "pivot.p|r1|r2|r3|s1|s2|s3", "cpr.tc|bc", "prev.high|low|close", "daily_atr".
Operators: ">", "<", ">=", "<=", "crosses_above", "crosses_below".
Groups: {"all": [...]} (AND) or {"any": [...]} (OR); items are conditions or nested groups."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time
from typing import Any, Optional

UNDERLYINGS = ("NIFTY", "BANKNIFTY")
TIMEFRAMES = (3, 5)
IND_TYPES = {"supertrend": ("period", "mult"), "rsi": ("period",), "bb": ("period", "mult"),
             "ema": ("period",), "sma": ("period",), "atr": ("period",)}
OPS = (">", "<", ">=", "<=", "crosses_above", "crosses_below")
PRICE = ("open", "high", "low", "close")
DAILY = {"pivot": ("p", "r1", "r2", "r3", "s1", "s2", "s3"), "cpr": ("tc", "bc"), "prev": ("high", "low", "close")}
DAYS = ("all", "expiry_only", "skip_expiry")
EXPIRIES = ("current", "next", "monthly")


class SpecError(ValueError):
    pass


@dataclass(frozen=True)
class Leg:
    action: str                 # buy / sell
    kind: str                   # option / future
    right: Optional[str] = None  # CE / PE (options)
    strike_offset: int = 0       # strikes from ATM (+ = higher strike)
    expiry: str = "current"
    lots: int = 1
    sl_pct: Optional[float] = None   # premium stop, % of entry premium (options)
    tp_pct: Optional[float] = None   # premium target, % of entry premium (options)
    trail_pct: Optional[tuple] = None  # (X, Y): each X% the premium moves in favour, the SL moves Y% of entry premium (needs sl_pct)

    @property
    def sign(self) -> int:
        """+1 if the leg gains when the index rises."""
        s = 1 if self.action == "buy" else -1
        if self.kind == "option" and self.right == "PE":
            s = -s
        return s


@dataclass(frozen=True)
class Spec:
    name: str
    underlying: str
    timeframe: int
    indicators: dict
    entry: Any
    exit: Any
    first: time
    last: time
    square_off: time
    days: str
    max_trades_per_day: int
    legs: tuple
    index_stop_atr: Optional[float] = None     # index stop at entry close -/+ mult x daily ATR (side of the first leg)
    index_trail: Optional[tuple] = None        # (trigger_atr, keep): once the best index move since entry >= trigger x daily
    #                                            ATR, the stop is entry + keep x that move (only tightens), from the next bar
    raw: dict = field(default_factory=dict, compare=False)


def _t(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def _check_operand(x, inds: dict):
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return
    if not isinstance(x, str):
        raise SpecError(f"bad operand {x!r}")
    if x in PRICE or x == "daily_atr":
        return
    head, _, sub = x.partition(".")
    if head in DAILY:
        if sub not in DAILY[head]:
            raise SpecError(f"{x}: field must be one of {DAILY[head]}")
        return
    if head not in inds:
        raise SpecError(f"{x}: unknown indicator (define it under 'indicators')")
    typ = inds[head]["type"]
    if typ == "supertrend" and sub not in ("", "dir"):
        raise SpecError(f"{x}: supertrend fields are the line ('{head}') or '{head}.dir'")
    if typ == "bb" and sub not in ("upper", "mid", "lower"):
        raise SpecError(f"{x}: bollinger needs .upper/.mid/.lower")
    if typ in ("rsi", "ema", "sma", "atr") and sub:
        raise SpecError(f"{x}: {typ} has no fields")


def check_group(g, inds: dict, depth: int = 0):
    if depth > 4:
        raise SpecError("conditions nested too deep")
    if isinstance(g, dict):
        if len(g) != 1 or next(iter(g)) not in ("all", "any"):
            raise SpecError("a group is {'all': [...]} or {'any': [...]}")
        items = next(iter(g.values()))
        if not isinstance(items, list) or not items:
            raise SpecError("a group needs at least one condition")
        for it in items:
            check_group(it, inds, depth + 1)
        return
    if not (isinstance(g, (list, tuple)) and len(g) == 3):
        raise SpecError(f"a condition is [left, op, right], got {g!r}")
    a, op, b = g
    if op not in OPS:
        raise SpecError(f"operator {op!r} not in {OPS}")
    _check_operand(a, inds)
    _check_operand(b, inds)


def parse(d: dict) -> Spec:
    try:
        u = d["underlying"]
        if u not in UNDERLYINGS:
            raise SpecError(f"underlying must be one of {UNDERLYINGS}")
        tf = int(d.get("timeframe", 3))
        if tf not in TIMEFRAMES:
            raise SpecError(f"timeframe must be one of {TIMEFRAMES} minutes")
        inds = d.get("indicators") or {}
        for name, ind in inds.items():
            if not name.replace("_", "").isalnum() or name in PRICE or name in DAILY or name == "daily_atr":
                raise SpecError(f"bad indicator name {name!r}")
            if ind.get("type") not in IND_TYPES:
                raise SpecError(f"{name}: type must be one of {list(IND_TYPES)}")
            for p in IND_TYPES[ind["type"]]:
                if p not in ind:
                    raise SpecError(f"{name}: missing {p}")
            if int(ind["period"]) < 1 or int(ind["period"]) > 500:
                raise SpecError(f"{name}: period out of range")
        check_group(d["entry"], inds)
        check_group(d["exit"], inds)
        w = d.get("window") or {}
        first, last, sq = _t(w.get("first", "09:18")), _t(w.get("last", "15:00")), _t(w.get("square_off", "15:15"))
        if not (time(9, 15) < first <= last < sq <= time(15, 30)):
            raise SpecError("window must satisfy 09:15 < first <= last < square_off <= 15:30")
        days = d.get("days", "all")
        if days not in DAYS:
            raise SpecError(f"days must be one of {DAYS}")
        mt = int(d.get("max_trades_per_day", 1))
        if not 1 <= mt <= 5:
            raise SpecError("max_trades_per_day must be 1..5")
        legs = []
        for lg in d["legs"]:
            leg = Leg(action=lg["action"], kind=lg.get("kind", "option"), right=lg.get("right"),
                      strike_offset=int(lg.get("strike_offset", 0)), expiry=lg.get("expiry", "current"),
                      lots=int(lg.get("lots", 1)), sl_pct=lg.get("sl_pct"), tp_pct=lg.get("tp_pct"),
                      trail_pct=tuple(float(x) for x in lg["trail_pct"]) if lg.get("trail_pct") else None)
            if leg.trail_pct is not None and (len(leg.trail_pct) != 2 or not leg.sl_pct
                                              or not all(0 < x <= 100 for x in leg.trail_pct)):
                raise SpecError("trail_pct is [X, Y] with 0 < X, Y <= 100 and needs sl_pct")
            if leg.action not in ("buy", "sell") or leg.kind not in ("option", "future"):
                raise SpecError(f"bad leg {lg}")
            if leg.kind == "option" and (leg.right not in ("CE", "PE") or leg.expiry not in EXPIRIES or abs(leg.strike_offset) > 10):
                raise SpecError(f"bad option leg {lg}")
            if leg.kind == "future" and (tf != 5 or leg.sl_pct or leg.tp_pct or leg.trail_pct):
                raise SpecError("futures legs need timeframe 5 and take no premium SL/TP/trail")
            if not 1 <= leg.lots <= 50:
                raise SpecError("lots must be 1..50")
            legs.append(leg)
        if not legs or len(legs) > 4:
            raise SpecError("1 to 4 legs")
        isa = d.get("index_stop_atr")
        if isa is not None and not 0 < float(isa) <= 5:
            raise SpecError("index_stop_atr must be in (0, 5]")
        itr = d.get("index_trail")
        if itr is not None:
            try:
                itr = (float(itr["trigger_atr"]), float(itr["keep"]))
            except (TypeError, KeyError, ValueError):
                raise SpecError("index_trail is {trigger_atr, keep}") from None
            if not (0 < itr[0] <= 5 and 0 < itr[1] < 1):
                raise SpecError("index_trail: 0 < trigger_atr <= 5 and 0 < keep < 1")
        return Spec(name=str(d.get("name", "unnamed"))[:80], underlying=u, timeframe=tf, indicators=inds,
                    entry=d["entry"], exit=d["exit"], first=first, last=last, square_off=sq, days=days,
                    max_trades_per_day=mt, legs=tuple(legs), index_stop_atr=float(isa) if isa is not None else None,
                    index_trail=itr, raw=d)
    except KeyError as e:
        raise SpecError(f"missing field {e}") from None
