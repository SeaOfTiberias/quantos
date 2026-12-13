"""Builder presets: rules we have already tested, as starting points (each run is still a logged trial)."""

_IND = {"st": {"type": "supertrend", "period": 10, "mult": 2}, "rsi": {"type": "rsi", "period": 14},
        "bb": {"type": "bb", "period": 20, "mult": 2}}
_F4 = [["close", ">", "st"], ["rsi", ">", 70], ["close", ">", "pivot.r1"], ["close", ">", "bb.upper"]]
_WIN = {"first": "09:18", "last": "15:00", "square_off": "15:15"}

PRESETS = [
    {"id": "quantman_f_ce", "label": "Quantman ST-RSI 4-condition, buy ATM CE (round F, PASS on NIFTY)",
     "spec": {"name": "Quantman 4-condition buy CE", "underlying": "NIFTY", "timeframe": 3, "indicators": _IND,
              "entry": {"all": _F4}, "exit": {"any": [["close", "<", "st"]]}, "window": _WIN, "days": "all",
              "max_trades_per_day": 1, "legs": [{"action": "buy", "kind": "option", "right": "CE", "strike_offset": 0,
                                                 "expiry": "current", "lots": 1}]}},
    {"id": "quantman_f_pe", "label": "Quantman ST-RSI 4-condition, sell ATM PE, up to 3 a day (round F, PASS)",
     "spec": {"name": "Quantman 4-condition sell PE x3", "underlying": "BANKNIFTY", "timeframe": 3, "indicators": _IND,
              "entry": {"all": _F4}, "exit": {"any": [["close", "<", "st"]]}, "window": _WIN, "days": "all",
              "max_trades_per_day": 3, "legs": [{"action": "sell", "kind": "option", "right": "PE", "strike_offset": 0,
                                                 "expiry": "current", "lots": 1}]}},
    {"id": "round_c_pick", "label": "Round C pick: ST + RSI > 70 + close > previous high, 0.25 ATR stop (NIFTY PASS, tuned)",
     "spec": {"name": "Round C pick", "underlying": "NIFTY", "timeframe": 3,
              "indicators": {"st": _IND["st"], "rsi": _IND["rsi"]},
              "entry": {"all": [["st.dir", ">", 0], ["rsi", ">", 70], ["close", ">", "prev.high"]]},
              "exit": {"any": [["st.dir", "<", 0]]}, "window": _WIN, "days": "all", "max_trades_per_day": 1,
              "index_stop_atr": 0.25,
              "legs": [{"action": "buy", "kind": "option", "right": "CE", "strike_offset": 0, "expiry": "current", "lots": 1}]}},
    {"id": "v2_futures", "label": "ST-RSI v2 signals on 5m, front-month future (FAILS at 2026 costs)",
     "spec": {"name": "v2 on futures", "underlying": "BANKNIFTY", "timeframe": 5,
              "indicators": {"st": {"type": "supertrend", "period": 10, "mult": 3}, "rsi": _IND["rsi"],
                             "bb": {"type": "bb", "period": 20, "mult": 1}},
              "entry": {"all": [["st.dir", ">", 0], ["rsi", ">", 70], ["close", ">", "pivot.r1"], ["close", ">", "bb.upper"]]},
              "exit": {"any": [["st.dir", "<", 0]]}, "window": {"first": "09:30", "last": "13:30", "square_off": "15:15"},
              "days": "skip_expiry", "max_trades_per_day": 1, "index_stop_atr": 0.25,
              "legs": [{"action": "buy", "kind": "future", "lots": 1}]}},
]
