"""Go-live G7: corporate actions on the live momentum book. Synthetic symbols, dates and amounts."""

from core.momentum import basket as bk
from core.momentum import recon


def book_with(*fills, corp=None, cash=0.0):
    b = bk.LiveBook(variant="v1", capital0=1_000_000.0, cash=cash)
    for d, sym, action, qty in fills:
        b.apply_fill(sym, sym + "CO", action, qty, 100.0, d, "O")
    b.corp = list(corp or [])
    return b


SPLIT = {"AAA": [{"ex": "2027-01-15", "factor": 0.2, "purpose": "split 10->2", "source": "nse_pr"}]}


def test_split_after_entry_multiplies_the_shares_held_before_ex():
    b = book_with(("2027-01-01", "AAA", "buy", 100))
    c = bk.corp_check(b, SPLIT, {}, "2027-01-20")
    assert [(r["sym"], r["added"]) for r in c["apply"]] == [("AAA", 400)] and not c["block"]
    bk.apply_corp(b, c["apply"])
    assert b.shares() == {"AAA": 500}
    assert bk.corp_check(b, SPLIT, {}, "2027-01-21")["apply"] == []          # idempotent
    bk.apply_corp(b, c["apply"])
    assert b.shares() == {"AAA": 500}


def test_bought_on_or_after_the_ex_date_is_already_post_split():
    for d in ("2027-01-15", "2027-01-16"):
        b = book_with((d, "AAA", "buy", 500))
        assert bk.corp_check(b, SPLIT, {}, "2027-01-20")["apply"] == []


def test_top_up_after_ex_is_not_multiplied():
    b = book_with(("2027-01-01", "AAA", "buy", 100), ("2027-01-18", "AAA", "buy", 50))
    c = bk.corp_check(b, SPLIT, {}, "2027-01-20")
    assert c["apply"][0]["added"] == 400                                       # only the 100 held before ex
    bk.apply_corp(b, c["apply"])
    assert b.shares() == {"AAA": 550}


def test_future_ex_date_is_upcoming_not_applied():
    b = book_with(("2027-01-01", "AAA", "buy", 100))
    c = bk.corp_check(b, SPLIT, {}, "2027-01-10")
    assert c["apply"] == [] and "ex 2027-01-15" in c["upcoming"][0]


def test_bonus_three_for_two_rounds_the_fraction_down():
    acts = {"AAA": [{"ex": "2027-02-01", "factor": 0.4, "purpose": "bonus 3:2"}]}
    b = book_with(("2027-01-01", "AAA", "buy", 33))                           # 33 / 0.4 = 82.5
    c = bk.corp_check(b, acts, {}, "2027-02-02")
    assert c["apply"][0]["added"] == 49 and "rounded down" in c["notes"][0]


def test_two_actions_compound_in_ex_order():
    acts = {"AAA": [{"ex": "2027-03-01", "factor": 0.5}, {"ex": "2027-02-01", "factor": 0.2}]}
    b = book_with(("2027-01-01", "AAA", "buy", 10))
    c = bk.corp_check(b, acts, {}, "2027-03-05")
    assert [r["added"] for r in c["apply"]] == [40, 50]                        # 10 -> 50 -> 100
    bk.apply_corp(b, c["apply"])
    assert b.shares() == {"AAA": 100}


def test_action_before_the_position_or_on_a_name_not_held_is_ignored():
    b = book_with(("2027-01-20", "AAA", "buy", 100))
    acts = {**SPLIT, "ZZZ": [{"ex": "2027-01-25", "factor": 0.1}]}
    assert bk.corp_check(b, acts, {}, "2027-01-30") == {"apply": [], "block": [], "upcoming": [], "notes": []}


def test_sold_and_rebought_position_starts_again():
    b = book_with(("2027-01-01", "AAA", "buy", 100), ("2027-01-10", "AAA", "sell", 100),
                  ("2027-01-16", "AAA", "buy", 500))
    assert bk.position_start(b, "AAA") == "2027-01-16"
    assert bk.corp_check(b, SPLIT, {}, "2027-01-20")["apply"] == []


def test_unexplained_drop_blocks_until_recorded():
    b = book_with(("2027-01-01", "AAA", "buy", 100))
    gaps = {"AAA": [{"date": "2027-01-12", "move": -0.62}]}
    c = bk.corp_check(b, {}, gaps, "2027-01-20")
    assert len(c["block"]) == 1 and "corp --sym AAA --ex 2027-01-12" in c["block"][0]
    # the user records a demerger (factor 1: shares unchanged)
    bk.apply_corp(b, [{"sym": "AAA", "ex": "2027-01-12", "factor": 1.0, "added": 0, "source": "user",
                       "purpose": "demerger", "on": "2027-01-20"}])
    assert b.shares() == {"AAA": 100}
    assert bk.corp_check(b, {}, gaps, "2027-01-21")["block"] == []
    # a drop before the position began is not ours
    b2 = book_with(("2027-01-15", "AAA", "buy", 100))
    assert bk.corp_check(b2, {}, gaps, "2027-01-20")["block"] == []


def test_sync_books_the_fill_on_the_order_date_not_the_sync_date():
    b = {"lines": [{"sym": "AAA", "code": "AAACO", "action": "buy", "qty": 100,
                    "order": {"ok": True, "order_id": "paper", "price": 100.0, "filled": 0,
                              "at": "2027-01-14T09:31:00+05:30"}}]}
    lb = bk.LiveBook(variant="v1", capital0=1e6, cash=1e6)
    bk.sync(b, None, lb, "2027-01-15")                                         # synced on the ex-date
    assert lb.fills[0]["date"] == "2027-01-14"
    assert bk.corp_check(lb, SPLIT, {}, "2027-01-15")["apply"][0]["added"] == 400


def test_preview_price_is_put_on_todays_share_basis():
    acts = SPLIT["AAA"]
    assert bk.price_on_today_basis(1000.0, acts, "2026-12-31", "2027-01-20") == 200.0
    assert bk.price_on_today_basis(1000.0, acts, "2026-12-31", "2027-01-10") == 1000.0   # not ex yet
    assert bk.price_on_today_basis(1000.0, acts, "2027-01-15", "2027-01-20") == 1000.0   # close already post-split


def test_recon_reports_pending_and_blocked_and_scales_targets_after_a_split():
    b = book_with(("2027-01-01", "AAA", "buy", 100))
    basket = {"month": "2027-01", "targets": ["AAA"], "priced": "live", "drafted_at": "2027-01-01T09:30:00+05:30",
              "lines": [{"sym": "AAA", "action": "buy", "qty": 100, "target_qty": 100,
                         "order": {"ok": True, "final": True}}]}
    c = bk.corp_check(b, SPLIT, {}, "2027-01-20")
    r = recon.reconcile(b, basket, "2027-01", None, c)
    assert r["state"] == "gaps" and any("+400 pending" in g for g in r["gaps"])
    bk.apply_corp(b, c["apply"])
    r = recon.reconcile(b, basket, "2027-01", None, bk.corp_check(b, SPLIT, {}, "2027-01-21"))
    assert r["state"] == "ok", r["gaps"]                                       # 500 held vs target 100 x5
