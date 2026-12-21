"""research/intraday_funnel/calibrate.py and run.py (step 3): calibration, option index, trade simulation,
overlap rule, placebo and grading. Synthetic data only: no real prices, no P&L from history."""
import json
import math
from datetime import date, datetime, timedelta

import pytest

from core.ops import intraday_watch as W
from research.intraday_funnel import calibrate as C
from research.intraday_funnel import engine as E
from research.intraday_funnel import run as R

D = date(2023, 5, 10)


# ─── calibration ─────────────────────────────────────────────────────────────

def test_moneyness_and_buckets():
    assert C.moneyness(110, "CE", 100, 10) == 1.0
    assert C.moneyness(90, "PE", 100, 10) == 1.0
    assert C.moneyness(95, "CE", 100, 10) == -0.5
    assert [C.bucket(m) for m in (-0.1, 0, 0.24, 0.25, 0.7, 1.2, 1.5, 9)] == \
        ["ITM", "0-0.25", "0-0.25", "0.25-0.5", "0.5-1.0", "1.0-1.5", ">1.5", ">1.5"]


def test_pctl_matches_numpy_linear():
    np = pytest.importorskip("numpy")
    xs = [0.3, 0.1, 0.7, 0.2, 0.9, 0.5]
    assert C.pctl(xs) == pytest.approx(float(np.percentile(xs, 75)))
    assert C.spread_pct(0, 1) is None and C.spread_pct(2, 1) is None
    assert C.spread_pct(9.5, 10.5) == pytest.approx(0.1)


def _row(strike, right, bid, ask, spot=100.0, atr=10.0, at="2026-12-21T10:00:05"):
    return dict(at=at, sym="X", expiry="2026-12-29", spot=spot, atr=atr, lot=500, strike=strike, right=right,
                bid=bid, ask=ask, ltp=(bid + ask) / 2)


def test_calibrate_buckets_fallback_and_no_quotes():
    rows = [_row(101, "CE", 9.9, 10.1)] * 40                       # 0.1 ATR OTM, 2% spread
    rows += [_row(112, "CE", 1.8, 2.2)] * 40                       # 1.2 ATR OTM, 20% spread
    rows += [_row(140, "CE", 0.9, 1.1)] * 5                        # > 1.5: too few -> all quotes' p75
    rows += [_row(105, "CE", 0, 0)] * 7                            # no quote
    cal = C.calibrate(rows)
    b = cal["buckets"]
    assert b["0-0.25"]["p75"] == pytest.approx(0.02) and b["0-0.25"]["n"] == 40
    assert b["1.0-1.5"]["p75"] == pytest.approx(0.2)
    assert b[">1.5"]["source"].startswith("all quotes") and b[">1.5"]["p75"] == cal["p75_all"]
    assert cal["n_no_quote"] == 7 and cal["n_quotes"] == 85
    assert C.half_spread(cal, 101, "CE", 100, 10) == pytest.approx(0.01)


def test_calibrate_cli_refuses_until_ready_and_never_overwrites(tmp_path):
    p = tmp_path / "s.jsonl"
    out = tmp_path / "cal.json"
    p.write_text("\n".join(json.dumps(_row(101, "CE", 9.9, 10.1)) for _ in range(40)))
    with pytest.raises(SystemExit, match="not ready"):
        C.main([str(p), "--out", str(out)])
    assert not out.exists()
    lines = [_row(101, "CE", 9.9, 10.1, at="2026-12-18T13:00:10")]
    for d in ("21", "22", "23", "24"):
        for hm in ("10:00", "11:30", "13:00"):
            lines += [_row(101, "CE", 9.9, 10.1, at=f"2026-12-{d}T{hm}:10")] * 10
    p.write_text("\n".join(json.dumps(r) for r in lines))
    assert C.main([str(p), "--out", str(out)]) == 0
    cal = json.loads(out.read_text())
    assert cal["full_sessions"] == 4 and len(cal["sessions"]) == 5 and len(cal["samples_sha256"]) == 64
    with pytest.raises(SystemExit, match="frozen"):
        C.main([str(p), "--out", str(out)])


# ─── option index ────────────────────────────────────────────────────────────

def _mins(bs, spec):
    return [dict(t=bs + timedelta(minutes=m), o=o, h=max(o, c), l=min(o, c), c=c, v=1) for m, o, c in spec]


def test_contract_matches_engine_fills():
    bs = datetime(2023, 5, 10, 10, 0)
    rows = _mins(bs, [(1, 11, 11.5), (3, 13, 13.5), (12, 9, 9.2)])
    c = R.Contract(rows)
    for b in (bs, bs + W.BAR, bs - W.BAR, bs + 2 * W.BAR, bs + 3 * W.BAR):
        assert c.open_in(b) == E.fill_open(rows, b)
        assert c.close_in(b) == E.fill_close(rows, b)
    assert c.mark(bs) == 13.5 and c.mark(bs + W.BAR) is None


def test_option_book_prefers_the_row_with_a_code(tmp_path):
    p = tmp_path / "o.jsonl"
    k = dict(sym="CHOLAFIN", day="2023-05-10", expiry="2023-05-25", strike=1000.0, right="CE")
    good = [dict(t="2023-05-10 10:01:00", o=5, h=5, l=5, c=5, v=1)]
    lines = [dict(k, code=None, rows=[], note="no ICICI code"), dict(k, code="CHOINV", rows=good),
             dict(k, strike=1020.0, code=None, rows=[], note="no ICICI code")]
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    b = R.OptionBook(p)
    c = b.get(("CHOLAFIN", "2023-05-10", "2023-05-25", 1000.0, "CE"))
    assert c.open_in(datetime(2023, 5, 10, 10, 0)) == (5, "10:01")
    assert b.dupes == 1 and b.nocode == 1
    assert b.get(("CHOLAFIN", "2023-05-10", "2023-05-25", 1020.0, "CE")).empty
    assert b.get(("CHOLAFIN", "2023-05-10", "2023-05-25", 1040.0, "CE")) is None
    # a coded row followed by an old no-code row still keeps the coded one
    p.write_text("\n".join(json.dumps(x) for x in (lines[1], lines[0])) + "\n")
    assert not R.OptionBook(p).get(("CHOLAFIN", "2023-05-10", "2023-05-25", 1000.0, "CE")).empty


# ─── simulation ──────────────────────────────────────────────────────────────

def day_bars(closes, start=datetime(2023, 5, 10, 9, 15)):
    out, prev = [], closes[0]
    for i, c in enumerate(closes):
        out.append(W.Bar(start + i * W.BAR, prev, max(prev, c) + 0.1, min(prev, c) - 0.1, c, 1000))
        prev = c
    return out


CAL = dict(buckets={n: dict(p75=0.02) for *_, n in C.EDGES})       # 1% a fill everywhere


def make_ctx(bars, opts, side="long", strikes=(100, 102, 104, 106), lot=500, atr=10.0):
    book = {("X", "2023-05-10", "2023-05-25", float(k), "CE" if side == "long" else "PE"): R.Contract(v)
            for k, v in opts.items()}
    return R.DayCtx("X", "2023-05-10", side, bars, 0, [-1 if side == "long" else 1] * len(bars), atr, 1.0,
                    "2023-05-25", list(strikes), lot, book.get, CAL)


def flat_opts(bars, px: dict):
    """Each strike trades the first minute of every bar at a constant price (open = close)."""
    return {k: [dict(t=b.start + timedelta(minutes=1), o=p, h=p, l=p, c=p, v=1) for b in bars] for k, p in px.items()}


def test_simulate_prices_the_spread_like_the_engine():
    bars = day_bars([99.5] * 4 + [99.8] * 70)                       # entry at bars[4].o = 99.5 -> eod
    ctx = make_ctx(bars, flat_opts(bars, {100: 6.0, 102: 5.0, 104: 4.0, 106: 3.5}))
    r = R.simulate(ctx, 4)
    assert r["status"] == "traded" and r["exit_reason"] == "eod" and r["exit_bar"] == "15:10"
    sp = E.choose_spread({100: 6.0, 102: 5.0, 104: 4.0, 106: 3.5}, "long", 99.5, 10.0, 500, 0.01)
    assert (r["long_k"], r["short_k"]) == (sp["long_k"], sp["short_k"])
    want = E.spread_pnl(sp, 6.0, r["short_in"], 6.0, r["short_out"], 0.01)
    assert r["R"] == want["R"] and r["R"] < 0                       # flat prices: costs only
    assert R.simulate(ctx, 4) is r                                  # cached


def test_no_print_on_the_long_leg_is_no_trade():
    bars = day_bars([99.5] * 74)
    o = flat_opts(bars, {102: 5.0, 104: 4.0})
    o[100] = []                                                     # fetched, never traded
    assert R.simulate(make_ctx(bars, o), 4)["status"] == "no option print"
    o.pop(100)                                                      # never fetched
    assert R.simulate(make_ctx(bars, o), 4)["status"] == "not fetched"


def test_no_structure_when_the_cap_binds():
    bars = day_bars([99.5] * 74)
    ctx = make_ctx(bars, flat_opts(bars, {100: 60.0, 102: 30.0}), lot=5000)
    assert R.simulate(ctx, 4)["status"] == "no structure"


def test_overlap_trigger_ignored_and_free_after_exit():
    bars = day_bars([99.5] * 74)
    ctx = make_ctx(bars, flat_opts(bars, {100: 6.0, 102: 5.5, 104: 4.0}))   # 100/102: debit 0.62 <= 1
    trig = [dict(n=1, bar="09:35", age=0, vol_x=2.0, rvol=1.5, close=99.5, vwap=99.0),
            dict(n=2, bar="10:10", age=0, vol_x=2.0, rvol=1.5, close=99.5, vwap=99.0)]
    out = R.real_trades(ctx, trig)                                  # trade 1 holds to 15:15
    assert [t["status"] for t in out] == ["traded", "overlap"]
    assert out[0]["placebo"][0] == 2 and bars[out[0]["placebo"][-1]].start.strftime("%H:%M") == "13:25"
    # a first trigger with no structure leaves the stock free for the second
    ctx2 = make_ctx(bars, flat_opts(bars, {100: 60.0, 102: 30.0}), lot=5000)
    assert [t["status"] for t in R.real_trades(ctx2, trig)] == ["no structure", "no structure"]


def test_stop_exit_and_futures_r():
    closes = [100.0] * 5 + [97.0] * 70                              # drops through the 0.25 ATR stop
    bars = day_bars(closes)
    ctx = make_ctx(bars, flat_opts(bars, {100: 6.0, 102: 5.0, 104: 4.0}))
    r = R.simulate(ctx, 4)
    assert r["exit_reason"] == "stop" and r["exit_stock"] == pytest.approx(97.5)
    assert r["fut_R"] < -1.0 + 1e-9                                 # -1 R at the stop, less charges


# ─── grading ─────────────────────────────────────────────────────────────────

def test_monthly_and_pf():
    tr = [dict(day="2023-01-05", R=1.0), dict(day="2023-01-20", R=-0.5), dict(day="2023-03-02", R=2.0)]
    m = R.monthly(tr, date(2023, 1, 1), date(2023, 3, 31))
    assert m == {"2023-01": pytest.approx(0.0125), "2023-02": 0.0, "2023-03": pytest.approx(0.05)}
    assert R.pf([1, -0.5, 2]) == 6.0 and math.isinf(R.pf([1.0])) and math.isnan(R.pf([]))


def test_placebo_is_seeded_and_percentile():
    tr = [dict(sym="X", day="2023-05-10", side="long", placebo=[1, 2, 3])] * 10
    plc = {("X", "2023-05-10", "long", 1): -1.0, ("X", "2023-05-10", "long", 2): 0.0,
           ("X", "2023-05-10", "long", 3): None}
    a = R.placebo_test(tr, plc, seeds=50)
    assert a == R.placebo_test(tr, plc, seeds=50)
    assert -1.0 <= a["mean"] <= 0.0 and a["p95"] >= a["mean"] and a["cover"] < 10


def test_grade_discovery_flags():
    a50 = {m: 0.01 * (1 if i % 2 else -0.5) for i, m in enumerate(R.months_between(date(2019, 3, 1), date(2024, 12, 31)))}
    good = []
    for i, m in enumerate(R.months_between(date(2019, 3, 1), date(2024, 12, 31))):
        for d, x in (("05", 1.5), ("12", -0.5), ("20", 0.8)):
            good.append(dict(sym="X", side="long", day=f"{m}-{d}", R=x, R2=x - 0.2, net_rs=x * 5000, placebo=[1]))
    plc = {("X", t["day"], "long", 1): -0.3 for t in good}
    g = R.grade_discovery(good, plc, a50)
    assert g["R1"] and g["R2"] and g["R3"] and g["R4"]
    bad = [dict(t, R=-abs(t["R"]), R2=-abs(t["R"])) for t in good]
    gb = R.grade_discovery(bad, plc, a50)
    assert not any(gb[f"R{i}"] for i in (1, 2, 3, 4, 5, 6)) and not gb["pass_R1_R6"]


def test_holdout_r7():
    tr = [dict(day="2025-02-03", R=0.5, R2=0.3, net_rs=100), dict(day="2025-03-03", R=-0.2, R2=-0.4, net_rs=-50)]
    assert R.grade_holdout(tr)["R7"]
    assert not R.grade_holdout([dict(t, R=-1.0) for t in tr])["R7"]
