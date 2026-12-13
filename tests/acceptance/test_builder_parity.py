"""Builder engine parity with the ST-RSI research code (rounds C and F): same trades, same net per cell.
Needs data_cache (index 3m bars, bhavcopy expiries, option cache); skipped where it is absent. Slow (~minutes).

    python -m pytest tests/acceptance/test_builder_parity.py -q"""
from collections import Counter
from datetime import date

import pytest

from core.builder import engine as B
from core.builder.spec import parse

pytestmark = pytest.mark.skipif(not (B.DATA / "index_3m/NIFTY.csv").exists() or not (B.DATA / "st_rsi_c/options.jsonl").exists(),
                                reason="data_cache not present")
START, END = date(2019, 4, 1), date(2026, 11, 27)


def spec(u, entry, legs, mt=1, stop=None, exit_=None):
    d = dict(name="parity", underlying=u, timeframe=3,
             indicators=dict(st=dict(type="supertrend", period=10, mult=2), rsi=dict(type="rsi", period=14),
                             bb=dict(type="bb", period=20, mult=2)),
             entry=dict(all=entry), exit=dict(any=exit_ or [["close", "<", "st"]]),
             window=dict(first="09:18", last="15:00", square_off="15:15"), days="all", max_trades_per_day=mt, legs=legs)
    if stop:
        d["index_stop_atr"] = stop
    return parse(d)


Q0 = [["close", ">", "st"], ["rsi", ">", 70]]
# Round C tested the Supertrend DIRECTION; on a flip bar TradingView's algorithm can turn "up" with the close
# still under the line, so the literal "close > line" differs there. Parity with round C uses the direction.
Q0_DIR = [["st.dir", ">", 0], ["rsi", ">", 70]]
EXIT_DIR = [["st.dir", "<", 0]]
F4 = Q0 + [["close", ">", "pivot.r1"], ["close", ">", "bb.upper"]]
CE = [dict(action="buy", kind="option", right="CE")]
PE_SELL = [dict(action="sell", kind="option", right="PE")]


@pytest.fixture(scope="module")
def ctx():
    from research.st_rsi import round_c as C, round_f as F
    fo, idx = C.setup()
    F.prep(idx)
    return dict(C=C, F=F, fo=fo, idx=idx, opts=B.load_options(), copts=F.load_opts(),
                mk={n: B.load_market(n, 3, fo, START, END) for n in C.INDICES})


def same(ours, theirs):
    a = [(t.d, round(t.net, 6)) for t in ours]          # entry_t: signal close here, fill minute there
    b = [(t.d, round(float(t.net), 6)) for t in theirs]
    assert len(a) == len(b)
    assert a == b


@pytest.mark.parametrize("n", ["NIFTY", "BANKNIFTY"])
def test_round_c_q0_and_pick(ctx, n):
    C, fo = ctx["C"], ctx["fo"]
    ix = ctx["idx"][n]
    copts = C.load_opts()
    for cfg, entry, stop in ((("all", "none", "q0"), Q0_DIR, None), (("all", "beyond_range", "q0_stop"), Q0_DIR + [["close", ">", "prev.high"]], 0.25)):
        theirs = [t for d, i in [(d, ix.entry(d, cfg[0], cfg[1])) for d in ix.kept] if i is not None
                  for t in [C.price(ix, copts, cfg, d, i, Counter())] if t is not None]
        r = B.run(spec(n, entry, CE, stop=stop, exit_=EXIT_DIR), fo, ctx["opts"], START, END, 347, with_gates=False, market=ctx["mk"][n])
        same(r.trades, theirs)


@pytest.mark.parametrize("n", ["NIFTY", "BANKNIFTY"])
def test_round_f_cells(ctx, n):
    F = ctx["F"]
    ix = ctx["idx"][n]
    for leg, legs in (("long_ce", CE), ("short_pe", PE_SELL)):
        for v, mt in (("A", 1), ("B", 3)):
            theirs = F.price_all(ix, F.Cfg(leg, v), ctx["copts"], Counter())
            r = B.run(spec(n, F4, legs, mt=mt), ctx["fo"], ctx["opts"], START, END, 347, with_gates=False, market=ctx["mk"][n])
            same(r.trades, theirs)
