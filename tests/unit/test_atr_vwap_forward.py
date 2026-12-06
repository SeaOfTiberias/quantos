"""ATR-VWAP forward log: record, append (idempotent), summary gating and brief lines."""
from datetime import date

import pytest

from core.ops import atr_vwap_forward as F
from research.atr_vwap.engine import Bar


def bars(level_after_0945=106.0):
    out = []
    for m in range(0, 375, 5):
        p = 100.0 if m < 30 else level_after_0945
        out.append(Bar(m, p, p, p, p, 1000.0))
    return out


DAILY = [(105.0, 95.0, 100.0)] * 20          # TR 10 every day -> ATR 10


def test_wilder_atr():
    assert F.wilder_atr(DAILY) == pytest.approx(10.0)
    assert F.wilder_atr(DAILY[:10]) is None


def test_record_long_signal():
    r = F.record("NIFTY", date(2026, 12, 7), bars(), DAILY)
    assert r["signal"] == "long" and r["signal_time"] == "10:15"
    assert r["entry"] == 106.0 and r["price_1515"] == 106.0 and r["signed_bps"] == 0.0


def test_record_no_signal_and_short_session():
    assert F.record("NIFTY", date(2026, 12, 7), bars(100.0), DAILY)["signal"] is None
    assert "skip" in F.record("NIFTY", date(2026, 12, 7), bars()[:30], DAILY)


def test_append_idempotent_and_summary_gate(tmp_path):
    p = tmp_path / "log.jsonl"
    r = F.record("NIFTY", date(2026, 12, 7), bars(), DAILY)
    assert len(F.append(p, [r])) == 1
    assert F.append(p, [r]) == []
    s = F.summary(F.read_log(p))
    assert s["signals"] == 1 and "mean_bps" not in s
    lines = F.brief_lines(F.read_log(p), "2026-12-07")
    assert any("LONG" in x for x in lines) and any("no means" in x for x in lines)
    many = [dict(date=f"2027-01-{i % 28 + 1:02d}", index=f"I{i}", signal="long", signed_bps=1.0 + (i % 3))
            for i in range(F.FIRST_LOOK)]
    s2 = F.summary(many)
    assert s2["signals"] == F.FIRST_LOOK and s2["mean_bps"] == pytest.approx(2.0, abs=0.05)
