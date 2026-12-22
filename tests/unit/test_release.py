"""Release page: core/orders/totp.py, core/orders/tickets.py, cloud/api/release_routes.py.
A fake Breeze client and synthetic tickets; nothing reaches a broker."""
from datetime import date, datetime, timedelta

import pytest
from fastapi import HTTPException

from cloud.api import release_routes as rr
from core.orders import tickets as tk
from core.orders.checks import Intent
from core.orders.gateway import IST, Gateway
from core.orders.totp import Verifier, code_at, new_secret
from tests.unit.test_order_gateway import FakeBreeze

EXP = date(2026, 11, 23)
MON = datetime(2026, 10, 26, 10, 0, tzinfo=IST)


# ─── one-time codes ──────────────────────────────────────────────────────────

def test_totp_rfc6238_vector():
    # RFC 6238 appendix B, SHA-1, T = 59 s -> 94287082 (8 digits); the last 6 digits are 287082
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"          # base32 of "12345678901234567890"
    assert code_at(secret, 59 // 30) == "287082"


def _verifier(tmp_path, t=1_000_000.0):
    s = new_secret()
    p = tmp_path / "totp.json"
    p.write_text('{"secret": "%s"}' % s)
    clock = [t]
    return Verifier(p, clock=lambda: clock[0]), s, clock


def test_code_once_only_and_lockout(tmp_path):
    v, s, clock = _verifier(tmp_path)
    good = code_at(s, int(clock[0] // 30))
    assert v.check(good) is None
    assert "already used" in v.check(good)
    for _ in range(5):
        assert v.check("000000" if good != "000000" else "111111") is not None
    clock[0] += 30
    assert "locked" in v.check(code_at(s, int(clock[0] // 30)))


def test_no_secret_means_no_release(tmp_path):
    assert "not set up" in Verifier(tmp_path / "none.json").check("123456")


# ─── tickets ─────────────────────────────────────────────────────────────────

def leg(qty=1000, price=782.0, product="futures", action="buy", right="others", strike=0.0, purpose="entry"):
    return Intent(account="icici-spouse", product=product, code="INDHOT", expiry=EXP, action=action, qty=qty,
                  price=price, purpose=purpose, right=right, strike=strike)


def store(tmp_path, now=MON):
    return tk.Store(tmp_path / "tickets.json", clock=lambda: now)


def gw(tmp_path, live=False):
    g = Gateway(FakeBreeze(), live=live, journal=tmp_path / "orders.jsonl", kill_switch=tmp_path / "ORDERS_OFF",
                clock=lambda: MON, fo_master=tmp_path / "no_master.csv")
    g._lots["INDHOT"] = 1000
    return g


def test_max_loss_by_code():
    assert tk.max_loss([leg()], 770.0) == 12000.0                                       # futures with a stop
    assert tk.max_loss([leg()], None) is None                                           # no stop: unknown
    assert tk.max_loss([leg(product="options", right="call", strike=780, price=12.5)], None) == 12500.0
    spread = [leg(product="options", right="call", strike=780, price=12.5),
              leg(product="options", right="call", strike=800, price=5.0, action="sell")]
    assert tk.max_loss(spread, None) == 7500.0


def test_draft_refuses_exit_legs(tmp_path):
    with pytest.raises(ValueError):
        store(tmp_path).draft([leg(purpose="exit")], symbol="INDHOTEL", why="x", strategy="t", ref_price=782,
                              valid_until=MON + timedelta(hours=1))


def test_release_paper_journals_and_sends_nothing(tmp_path):
    st, g = store(tmp_path), gw(tmp_path, live=False)
    t = st.draft([leg()], symbol="INDHOTEL", why="sweep reclaim", strategy="call-plan", ref_price=782,
                 valid_until=MON + timedelta(hours=1), stop=778.0)                    # Rs 4,000: inside the cap
    out = st.release(t["id"], g, price=782.0)
    assert out["status"] == "released" and out["paper"] and out["results"][0]["order_id"] == "paper"
    assert g.client.calls == []                                                         # nothing reached Breeze
    assert (tmp_path / "orders.jsonl").read_text().count('"live": false') == 1
    with pytest.raises(ValueError):
        st.release(t["id"], g)                                                          # no double release


def test_stale_by_time_and_by_move(tmp_path):
    st, g = store(tmp_path), gw(tmp_path)
    t = st.draft([leg()], symbol="INDHOTEL", why="x", strategy="t", ref_price=782, valid_until=MON - timedelta(minutes=1))
    with pytest.raises(ValueError, match="expired"):
        st.release(t["id"], g)
    t = st.draft([leg()], symbol="INDHOTEL", why="x", strategy="t", ref_price=782, valid_until=MON + timedelta(hours=1))
    with pytest.raises(ValueError, match="moved"):
        st.release(t["id"], g, price=800.0)
    assert st.get(t["id"])["status"] == "expired"


def test_quantity_only_down_in_whole_lots(tmp_path):
    st, g = store(tmp_path), gw(tmp_path)
    t = st.draft([leg(qty=3000)], symbol="INDHOTEL", why="x", strategy="t", ref_price=782,
                 valid_until=MON + timedelta(hours=1), stop=781.0)
    with pytest.raises(ValueError, match="lowered"):
        st.release(t["id"], g, qty_scale=1.5)
    out = st.release(t["id"], g, qty_scale=0.5)
    assert out["results"][0]["leg"]["qty"] == 1000                                     # 1500 -> one lot


def test_refused_leg_marks_ticket_refused(tmp_path):
    st, g = store(tmp_path), gw(tmp_path)
    (tmp_path / "ORDERS_OFF").write_text("on")
    t = st.draft([leg()], symbol="INDHOTEL", why="x", strategy="t", ref_price=782, valid_until=MON + timedelta(hours=1),
                 stop=778.0)
    out = st.release(t["id"], g)
    assert out["status"] == "refused" and out["results"][0]["reasons"]


# ─── the per-trade loss cap and spread tickets (user 2026-12-22, after the phone test) ──

def test_ticket_over_the_loss_cap_is_refused_and_stays_pending(tmp_path):
    st, g = store(tmp_path), gw(tmp_path)
    t = st.draft([leg()], symbol="INDHOTEL", why="x", strategy="t", ref_price=782,
                 valid_until=MON + timedelta(hours=1), stop=770.0)                    # Rs 12,000 at risk
    with pytest.raises(ValueError, match="over the Rs 5,000"):
        st.release(t["id"], g, price=782.0)
    assert st.get(t["id"])["status"] == "pending" and g.client.calls == []
    assert not (tmp_path / "orders.jsonl").exists()                                  # nothing journalled


def test_cut_quantity_passes_the_cap(tmp_path):
    st, g = store(tmp_path), gw(tmp_path)
    t = st.draft([leg(qty=3000)], symbol="INDHOTEL", why="x", strategy="t", ref_price=782,
                 valid_until=MON + timedelta(hours=1), stop=779.0)                    # 3 lots: Rs 9,000
    with pytest.raises(ValueError, match="over"):
        st.release(t["id"], g)
    out = st.release(t["id"], g, qty_scale=0.5)                                      # 1 lot: Rs 3,000
    assert out["status"] == "released" and out["max_loss_sent"] == 3000.0


def test_fno_ticket_with_unknown_max_loss_is_refused(tmp_path):
    st, g = store(tmp_path), gw(tmp_path)
    t = st.draft([leg()], symbol="INDHOTEL", why="x", strategy="t", ref_price=782,
                 valid_until=MON + timedelta(hours=1))                                # futures, no stop
    with pytest.raises(ValueError, match="unknown"):
        st.release(t["id"], g)


def test_the_2026_12_22_phone_ticket_would_be_refused():
    lng = Intent(account="icici-spouse", product="options", code="WAAENE", expiry=date(2026, 12, 29), action="buy",
                 qty=175, price=45.15, purpose="entry", right="put", strike=1920.0)
    sht = Intent(account="icici-spouse", product="options", code="WAAENE", expiry=date(2026, 12, 29), action="sell",
                 qty=175, price=11.15, purpose="entry", right="put", strike=1820.0)
    assert tk.max_loss([lng, sht], None) == 5950.0
    assert "over the Rs 5,000" in tk.cap_reason([lng, sht], None)
    assert tk.debit_spread([lng, sht]) == (lng, sht)
    assert tk.debit_spread([lng]) is None


def _spread_ticket(st, long_px=13.1, short_px=5.3, qty=500):
    from tests.unit.test_qorder import OptBreeze  # noqa: F401  (strikes 820/860 are quoted there)
    legs = [Intent(account="icici-spouse", product="options", code="INDHOT", expiry=EXP, action="buy", qty=qty,
                   price=long_px, purpose="entry", right="call", strike=820.0),
            Intent(account="icici-spouse", product="options", code="INDHOT", expiry=EXP, action="sell", qty=qty,
                   price=short_px, purpose="entry", right="call", strike=860.0)]
    return st.draft(legs, symbol="INDHOTEL", why="x", strategy="t", ref_price=long_px,
                    valid_until=MON + timedelta(hours=1))


def _opt_gw(tmp_path, live):
    from tests.unit.test_qorder import OptBreeze
    g = Gateway(OptBreeze(fill_after=1), live=live, journal=tmp_path / "orders.jsonl",
                kill_switch=tmp_path / "ORDERS_OFF", clock=lambda: MON, fo_master=tmp_path / "no_master.csv")
    g._lots["INDHOT"] = 500
    return g


NOSLEEP = dict(sleep=lambda s: None, wait_s=2, tries=3)


def test_spread_ticket_goes_through_open_spread_long_first(tmp_path):
    st, g = store(tmp_path), _opt_gw(tmp_path, live=True)
    t = _spread_ticket(st)                                                            # debit 7.80 x 500 = 3,900
    out = st.release(t["id"], g, spread_kw=NOSLEEP)
    assert out["status"] == "released" and out["spread"]["max_debit"] == 7.8
    places = [c[1] for c in g.client.calls if c[0] == "place"]
    assert [(p["action"], p["strike_price"]) for p in places] == [("buy", "820"), ("sell", "860")]
    assert [r["leg"]["strike"] for r in out["results"]] == [820.0, 860.0]


def test_spread_ticket_refused_when_the_debit_has_run(tmp_path):
    st, g = store(tmp_path), _opt_gw(tmp_path, live=True)
    t = _spread_ticket(st, long_px=13.1, short_px=5.6)                               # drafted debit 7.50 < quoted 7.80
    out = st.release(t["id"], g, spread_kw=NOSLEEP)
    assert out["status"] == "refused" and out["spread"]["stage"] == "quote"
    assert "over the max" in out["spread"]["reasons"][0] and g.client.calls == []     # nothing sent


def test_spread_ticket_runs_in_the_background_and_paper_sends_nothing(tmp_path):
    st, g = store(tmp_path), _opt_gw(tmp_path, live=False)
    t = _spread_ticket(st)
    jobs = []
    out = st.release(t["id"], g, background=jobs.append, spread_kw=NOSLEEP)
    assert out["status"] == "releasing" and st.get(t["id"])["status"] == "releasing"
    done = jobs[0]()
    assert done["status"] == "released" and done["paper"] and st.get(t["id"])["status"] == "released"
    assert [c for c in g.client.calls if c[0] == "place"] == []


# ─── routes ──────────────────────────────────────────────────────────────────

@pytest.fixture
def routes(tmp_path, monkeypatch):
    v, s, clock = _verifier(tmp_path)
    monkeypatch.setattr(rr, "store", store(tmp_path))
    monkeypatch.setattr(rr, "verifier", v)
    monkeypatch.setattr(rr, "KILL_SWITCH", tmp_path / "ORDERS_OFF")
    monkeypatch.setattr(rr, "JOURNAL", tmp_path / "orders.jsonl")
    made = []
    monkeypatch.setattr(rr, "make_gateway", lambda live: made.append(live) or gw(tmp_path, live=live))
    return dict(s=s, clock=clock, made=made, tmp=tmp_path)


def test_mode_is_paper_unless_both_flags(monkeypatch, tmp_path):
    monkeypatch.setattr(rr, "KILL_SWITCH", tmp_path / "ORDERS_OFF")
    assert rr.mode({"live": True}) == "paper"
    assert rr.mode({"release_page": "live"}) == "paper"
    assert rr.mode({"live": True, "release_page": "live"}) == "live"
    (tmp_path / "ORDERS_OFF").write_text("on")
    assert rr.mode({"live": True, "release_page": "live"}) == "off"


def test_route_release_needs_the_code(routes, monkeypatch):
    monkeypatch.setattr(rr, "orders_cfg", lambda: {"live": True})                     # page not switched live
    t = rr.store.draft([leg()], symbol="INDHOTEL", why="x", strategy="t", ref_price=782,
                       valid_until=MON + timedelta(hours=1), stop=778.0)
    with pytest.raises(HTTPException) as e:
        rr.release(t["id"], rr.ReleaseBody(code="000000" if code_at(routes["s"], 33333) != "000000" else "111111"))
    assert e.value.status_code == 403 and routes["made"] == []                        # no gateway on a bad code
    out = rr.release(t["id"], rr.ReleaseBody(code=code_at(routes["s"], int(routes["clock"][0] // 30))))
    assert out["status"] == "released" and routes["made"] == [False]                  # paper gateway


def test_route_kill_on_blocks_release(routes):
    t = rr.store.draft([leg()], symbol="INDHOTEL", why="x", strategy="t", ref_price=782,
                       valid_until=MON + timedelta(hours=1))
    rr.kill_on()
    with pytest.raises(HTTPException) as e:
        rr.release(t["id"], rr.ReleaseBody(code="123456"))
    assert e.value.status_code == 409
    assert rr.list_tickets()["mode"] == "off"


# ─── closing a position from the page (user 2026-12-22) ─────────────────────

def _close_routes(monkeypatch, tmp_path, live_cfg=False):
    from core.orders.gateway import Gateway as G
    from tests.unit.test_qorder import OptBreeze
    b = OptBreeze(fill_after=1, positions=[
        {"stock_code": "INDHOT", "action": "Buy", "quantity": "1000", "product_type": "Options", "average_price": "13.0",
         "expiry_date": "23-Nov-2026", "right": "Call", "strike_price": "820"},
        {"stock_code": "INDHOT", "action": "Sell", "quantity": "1000", "product_type": "Options", "average_price": "5.0",
         "expiry_date": "23-Nov-2026", "right": "Call", "strike_price": "860"}])

    def make(live):
        g = G(b, live=live, journal=tmp_path / "orders.jsonl", kill_switch=tmp_path / "ORDERS_OFF",
              clock=lambda: MON, fo_master=tmp_path / "no_master.csv")
        g._lots["INDHOT"] = 1000
        return g
    v, s, clock = _verifier(tmp_path)
    monkeypatch.setattr(rr, "verifier", v)
    monkeypatch.setattr(rr, "KILL_SWITCH", tmp_path / "ORDERS_OFF")
    monkeypatch.setattr(rr, "JOBS_PATH", tmp_path / "close_jobs.json")
    monkeypatch.setattr(rr, "make_gateway", make)
    monkeypatch.setattr(rr, "orders_cfg", lambda: {"live": True, "release_page": "live"} if live_cfg else {})
    monkeypatch.setattr(rr, "_spawn", lambda fn: fn())                 # run the close inline
    import core.orders.gateway as gm
    monkeypatch.setattr(gm.time, "sleep", lambda s: None)
    return b, (lambda: code_at(s, int(clock[0] // 30))), clock


def test_route_positions_pairs_the_spread_with_its_close_value(monkeypatch, tmp_path):
    b, _, _ = _close_routes(monkeypatch, tmp_path)
    d = rr.positions()
    assert d["mode"] == "paper" and len(d["positions"]) == 1
    p = d["positions"][0]
    assert p["kind"] == "spread" and p["id"] == "INDHOT|2026-11-23|call|820|860|1000"
    # long bid 12.9 - short ask 5.5 = 7.4 a share; cost 13.0 - 5.0 = 8.0; x1000
    assert p["close"] == dict(per_share=7.4, cost_per_share=8.0, value=7400.0, pnl=-600.0)
    assert b.calls == []


def test_route_close_paper_needs_code_and_sends_nothing(monkeypatch, tmp_path):
    b, code, _ = _close_routes(monkeypatch, tmp_path)
    with pytest.raises(HTTPException) as e:
        rr.close(rr.CloseBody(id="INDHOT|2026-11-23|call|820|860|1000", code="000000"))
    assert e.value.status_code == 403
    j = rr.close(rr.CloseBody(id="INDHOT|2026-11-23|call|820|860|1000", code=code()))
    j = rr.close_job(j["id"])
    assert j["mode"] == "paper" and j["status"] == "done"
    assert [x["leg"] for x in j["result"]["legs"]] == ["short", "long"]
    assert b.calls == []


def test_route_close_live_buys_back_short_first(monkeypatch, tmp_path):
    b, code, _ = _close_routes(monkeypatch, tmp_path, live_cfg=True)
    j = rr.close(rr.CloseBody(id="INDHOT|2026-11-23|call|820|860|1000", code=code()))
    assert rr.close_job(j["id"])["status"] == "done"
    places = [c[1] for c in b.calls if c[0] == "place"]
    assert [(p["action"], p["strike_price"]) for p in places] == [("buy", "860"), ("sell", "820")]


def test_route_close_refuses_changed_position_and_kill_switch(monkeypatch, tmp_path):
    b, code, clock = _close_routes(monkeypatch, tmp_path, live_cfg=True)
    with pytest.raises(HTTPException) as e:
        rr.close(rr.CloseBody(id="INDHOT|2026-11-23|call|820|860|2000", code=code()))
    assert e.value.status_code == 409 and b.calls == []
    (tmp_path / "ORDERS_OFF").write_text("")
    clock[0] += 30
    with pytest.raises(HTTPException) as e:
        rr.close(rr.CloseBody(id="INDHOT|2026-11-23|call|820|860|1000", code=code()))
    assert e.value.status_code == 409 and b.calls == []


def test_breeze_client_reused_until_the_token_changes(monkeypatch):
    from agent.auth import breeze_auth
    rec = {"session_token": "T1"}
    made = []
    monkeypatch.setattr(breeze_auth, "load_session", lambda *a, **k: dict(rec))
    monkeypatch.setattr(breeze_auth, "session_is_today", lambda r: True)
    monkeypatch.setattr(breeze_auth, "connect", lambda: made.append(1) or object())
    monkeypatch.setattr(rr, "_breeze", {"token": None, "client": None})
    a, b = rr.breeze_client(), rr.breeze_client()
    assert a is b and len(made) == 1                     # no new login (and SecurityMaster download) per poll
    rec["session_token"] = "T2"
    assert rr.breeze_client() is not a and len(made) == 2
