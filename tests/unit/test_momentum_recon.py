"""Live momentum book reconciliation (go-live G4). Synthetic names and share counts."""

from core.momentum import recon
from core.momentum.basket import LiveBook


def book(**shares):
    return LiveBook(variant="v1", capital0=100_000.0, cash=0.0,
                    holdings={s: {"code": s[:3] + "CO", "shares": n} for s, n in shares.items()})


def basket(lines, targets, month="2027-01", priced="live"):
    return {"month": month, "priced": priced, "targets": targets, "lines": lines}


def line(sym, qty, target_qty, action="buy", order=None):
    x = {"sym": sym, "action": action, "qty": qty, "target_qty": target_qty}
    if order is not None:
        x["order"] = order
    return x


FILLED = {"ok": True, "final": True, "state": "filled"}


def test_no_live_book_means_not_started():
    r = recon.reconcile(None, None, "2027-01")
    assert r["state"] == "not started" and recon.fmt("live book", r) == ["- live book: not started"]


def test_everything_agreeing_is_ok():
    b = basket([line("AAA", 10, 10, order=FILLED), line("BBB", 5, 5, order=FILLED)], ["AAA", "BBB", "CCC"])
    r = recon.reconcile(book(AAA=10, BBB=5, CCC=7), b, "2027-01", {"AAACO": 10, "BBBCO": 5, "CCCCO": 7, "ZZZCO": 99})
    assert r["state"] == "ok" and r["gaps"] == [] and r["demat_read"]     # CCC: inside tolerance, no line; ZZZ: not ours


def test_partial_fill_unreleased_and_refused_lines_are_named():
    b = basket([line("AAA", 10, 10, order={"ok": True, "final": True, "state": "filled 6/10"}),
                line("BBB", 5, 5),
                line("CCC", 4, 4, order={"ok": False, "state": "REFUSED: daily cap"}),
                line("DDD", 3, 3, order={"ok": True, "final": False, "state": "open"})], ["AAA", "BBB", "CCC", "DDD"])
    g = recon.reconcile(book(AAA=6), b, "2027-01")["gaps"]
    assert "AAA: book 6 shares, target 10" in g
    assert "BBB: buy 5 drafted, not released" in g
    assert any(x.startswith("CCC: buy not placed") for x in g)
    assert "DDD: buy order not final: run sync" in g


def test_a_name_that_left_the_list_but_is_still_held():
    b = basket([line("OLD", 8, 0, action="sell", order={"ok": True, "final": True})], ["NEW"], month="2027-02")
    g = recon.reconcile(book(OLD=8), b, "2027-02")["gaps"]           # the sell "filled" but the book still has 8
    assert "OLD: left the list, still 8 in the book" in g
    assert "NEW: in the list, not held" in g


def test_demat_short_of_the_book_is_a_gap_but_extra_demat_is_not():
    b = basket([], ["AAA", "BBB"])
    g = recon.reconcile(book(AAA=10, BBB=5), b, "2027-01", {"AAACO": 7, "BBBCO": 50})["gaps"]
    assert g == ["AAA: demat 7 < book 10 (sold outside the basket, not settled, or split/bonus shares not credited yet)"]


def test_missing_month_basket_and_unread_demat_are_said_out_loud():
    r = recon.reconcile(book(AAA=10), basket([], ["AAA"], month="2027-01"), "2027-02", None)
    assert r["gaps"] == ["no basket drafted for 2027-02"] and not r["demat_read"]
    assert "demat NOT read" in recon.fmt("live book", r)[0]
