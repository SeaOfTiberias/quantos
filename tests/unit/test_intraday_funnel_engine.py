"""research/intraday_funnel/engine.py: v2 exits, option fills, contracts, lot GCD, spread P&L. Synthetic data."""
from datetime import date, datetime, timedelta

from core.ops import intraday_watch as W
from research.intraday_funnel import engine as E

T0 = datetime(2023, 5, 10, 9, 15)


def bars(rows):
    return [W.Bar(T0 + i * W.BAR, o, h, l, c, 100) for i, (o, h, l, c) in enumerate(rows)]


def test_stop_intrabar_and_gap_through():
    b = bars([(100, 100.5, 99.5, 100), (100, 100.2, 97.0, 98)])          # atr 10 -> stop 97.5
    x = E.exits(b, 1, "long", 10, [-1, -1])
    assert (x.reason, x.i, x.stock_px) == ("stop", 1, 97.5)
    b = bars([(100, 100.5, 99.5, 100), (100, 100.2, 99.9, 100), (96, 96.5, 95, 96)])
    x = E.exits(b, 1, "long", 10, [-1] * 3)
    assert (x.reason, x.stock_px) == ("stop", 96)                            # opened through the stop


def test_trail_from_next_bar_and_eod():
    rows = [(100, 100, 100, 100)] + [(100, 107, 100, 106)] + [(106, 106.5, 103.0, 104)] + [(104, 104, 104, 104)] * 3
    x = E.exits(bars(rows), 1, "long", 10, [-1] * 6)                       # peak 7 >= 6 -> stop 103.5 from bar 2
    assert (x.reason, x.i, x.stock_px) == ("trail", 2, 103.5)


def test_flip_exits_next_open_and_short_mirror():
    rows = [(100, 100, 100, 100), (100, 101, 99.9, 100.5), (100.5, 100.6, 99.8, 100), (99.9, 100, 99.5, 99.7)]
    x = E.exits(bars(rows), 1, "long", 10, [-1, -1, 1, 1])
    assert (x.reason, x.i, x.at, x.stock_px) == ("flip", 3, "open", 99.9)
    rows = [(100, 100, 100, 100), (100, 100.1, 99, 99.2), (99.2, 102.8, 99, 102)]
    x = E.exits(bars(rows), 1, "short", 10, [1, 1, 1])                     # stop 102.5
    assert (x.reason, x.stock_px) == ("stop", 102.5)


def test_eod_bar():
    start = datetime(2023, 5, 10, 15, 5)
    b = [W.Bar(start, 100, 100.2, 99.9, 100, 1), W.Bar(start + W.BAR, 100, 100.3, 99.9, 100.1, 1)]
    x = E.exits(b, 0, "long", 10, [-1, -1])
    assert (x.reason, x.i, x.stock_px) == ("eod", 1, 100.1)


def test_option_fills():
    bs = datetime(2023, 5, 10, 10, 0)
    rows = [dict(t=bs + timedelta(minutes=m), o=10 + m, c=10.5 + m) for m in (1, 3)]
    assert E.fill_open(rows, bs) == (11, "10:01")
    assert E.fill_close(rows, bs) == (13.5, "10:03")
    assert E.fill_open(rows, bs + timedelta(minutes=5)) is None
    late = [dict(t=bs + timedelta(minutes=12), o=9, c=9.2)]
    assert E.fill_close(late, bs) == (9, "10:12 (late)")


def test_monthly_expiry_and_candidates():
    ex = [date(2023, 5, 25), date(2023, 6, 29), date(2023, 7, 27)]
    assert E.monthly_expiry(ex, date(2023, 5, 10)) == date(2023, 5, 25)
    assert E.monthly_expiry(ex, date(2023, 5, 23)) == date(2023, 6, 29)       # < 3 days to the May expiry
    assert E.candidate_strikes([90, 95, 100, 105, 110, 120], "long", 98, 10) == [100, 105, 110]
    assert E.candidate_strikes([90, 95, 100, 105], "short", 98, 10) == [95, 90]


def test_lot_gcd_old_format():
    text = "INSTRUMENT,SYMBOL,OPEN_INT,CHG_IN_OI\nFUTSTK,SYN,7000,1400\nOPTSTK,SYN,2100,-700\nFUTSTK,OTH,5,5\n"
    assert E.lot_gcd(text, "SYN") == 700


def test_spread_pnl_units():
    sp = dict(lot=100)
    r = E.spread_pnl(sp, 10, 4, 16, 7, 0.0)
    assert r["debit"] == 6 and r["gross"] == 3 and r["net"] < 3 and 0.45 < r["R"] < 0.5
