"""Intraday funnel, step 2: five worked days per side (docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md).

  requests  pick 5 long + 5 short first triggers of a day from DISCOVERY (to 2024-12-31), one per year, seeded;
            replay the exits on the stock's 5-minute path; list the option contracts (D-1 bhavcopy: the monthly
            expiry >= D+3, strikes from the first at/beyond entry out to 1.5 ATR) ->
            data_cache/intraday_funnel/worked_trades.json + worked_requests.csv (copy to the VM's research_cache
            as if_worked_requests.csv, run fetch_vm.py worked, copy if_worked_options.jsonl back)
  report    price each day from the Breeze 1-minute bars -> docs/INTRADAY_FUNNEL_WORKED_DAYS_2026-12-18.md

The bid-ask here is PROVISIONAL (1.5% of premium per side, the prereg's fallback) until the 5-session calibration.

    QUANTOS_L1_STORE=data_cache/l1_store_vm python -m research.intraday_funnel.worked requests|report
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from core.ops import intraday_watch as W
from research.intraday_funnel import engine as E

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data_cache" / "intraday_funnel"
FO_RAW = ROOT / "data_cache" / "nse_bhavcopy" / "raw"
DOC = ROOT / "docs" / "INTRADAY_FUNNEL_WORKED_DAYS_2026-12-18.md"
SEED = 20261218
HALF_SPREAD = 0.015          # provisional, per fill


def pick(tr: pd.DataFrame) -> list[dict]:
    rng = random.Random(SEED)
    out = []
    disc = tr[(tr.day <= "2024-12-31") & (tr.n == 1)]
    for side in ("long", "short"):
        d = disc[disc.side == side]
        years = sorted(d.day.str[:4].unique())
        for y in sorted(rng.sample(years, min(5, len(years)))):
            rows = d[d.day.str[:4] == y].to_dict("records")
            out.append(rng.choice(rows))
    return out


def day_bars(st, m5, sym: str, D: date):
    a, _ = st.adjusted(sym)
    df = m5.adjusted(sym, a, st.actions().get(sym, []))
    df = df[(df["dt"].dt.date >= D - timedelta(days=12)) & (df["dt"].dt.date <= D)]
    df = df[df["dt"].dt.hour * 100 + df["dt"].dt.minute <= 1525]
    bars = [W.Bar(t.to_pydatetime(), float(o), float(h), float(l), float(c), float(v))
            for t, o, h, l, c, v in zip(df["dt"], df["o"], df["h"], df["l"], df["c"], df["vol"])]
    return bars


def bhav_before(D: date) -> tuple[str, date]:
    from core.fno import bhavcopy_options as bo
    zs = sorted(p for p in FO_RAW.glob("*.zip") if p.stem < D.strftime("%Y%m%d"))
    p = zs[-1]
    return bo.read_zip_text(p.read_bytes()), datetime.strptime(p.stem, "%Y%m%d").date()


_CHAIN = []


def listed_name(sym: str, d: date, text: str) -> str:
    """The stores keep today's symbol; an old bhavcopy prints the symbol of its day (CADILAHC for ZYDUSLIFE)."""
    if f",{sym}," in text:
        return sym
    if not _CHAIN:
        from core.techno_funda.symbols import SymbolChain
        _CHAIN.append(SymbolChain.load(ROOT / "data_cache" / "nse_symbolchange.csv"))
    for old in _CHAIN[0].renamed():
        if f",{old}," in text and _CHAIN[0].canonical(old, d) == sym:
            return old
    return sym


def cmd_requests() -> int:
    from core.fno import bhavcopy_options as bo
    from core.market_map.l1_store import Store, default_root
    from core.market_map.m5_store import M5Store
    st = Store(default_root())
    m5 = M5Store(st.root)
    tr = pd.read_csv(OUT / "triggers.csv")
    trades, reqs = [], []
    for t in pick(tr):
        D = date.fromisoformat(t["day"])
        bars = day_bars(st, m5, t["sym"], D)
        dirs = W._ind(bars)[0]
        day = [(i, b) for i, b in enumerate(bars) if b.start.date() == D]
        idx = next(i for i, b in day if b.start.strftime("%H:%M") == t["bar"])
        k = idx + 1
        first = day[0][0]
        ex = E.exits(bars[first:], k - first, t["side"], t["atr"], list(dirs[first:]))
        exit_bar = bars[first + ex.i]
        text, bday = bhav_before(D)
        name = listed_name(t["sym"], bday, text)                 # the symbol as the bhavcopy printed it then
        rows = bo.parse_csv(text, bday, {name})
        exps = [r.expiry for r in rows]
        x = E.monthly_expiry(exps, D)
        right = "CE" if t["side"] == "long" else "PE"
        raw_px, raw_atr = bars[k].o * t["raw_f"], t["atr"] * t["raw_f"]
        ks = E.candidate_strikes([r.strike for r in rows if r.expiry == x and r.opt == right], t["side"], raw_px, raw_atr)
        lot = E.lot_new(text, name) if "TradDt" in text.splitlines()[0] else E.lot_gcd(text, name)
        trades.append(dict(t, entry_bar=bars[k].start.isoformat(), entry_px=bars[k].o, raw_entry=round(raw_px, 2),
                           raw_atr=round(raw_atr, 2), exit_bar=exit_bar.start.isoformat(), exit_at=ex.at,
                           exit_reason=ex.reason, exit_stock=ex.stock_px, expiry=x.isoformat(), right=right,
                           strikes=ks, lot=lot, bhav=bday.isoformat(),
                           path=[dict(t=b.start.strftime("%H:%M"), o=b.o, h=b.h, l=b.l, c=b.c, st=int(dirs[first + j]))
                                 for j, (_, b) in enumerate(day)]))
        reqs += [dict(sym=t["sym"], day=t["day"], expiry=x.isoformat(), strike=k_, right=right) for k_ in ks]
        print(f"{t['day']} {t['sym']} {t['side']} trigger {t['bar']} entry {bars[k].o:.2f} -> {ex.reason} "
              f"{exit_bar.start:%H:%M} {ex.stock_px:.2f}; {x} {right} strikes {ks} lot {lot}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "worked_trades.json").write_text(json.dumps(trades, indent=1, default=str))
    with open(OUT / "worked_requests.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["sym", "day", "expiry", "strike", "right"])
        w.writeheader()
        w.writerows(reqs)
    print(f"{len(trades)} trades, {len(reqs)} requests -> {OUT / 'worked_requests.csv'}")
    return 0


def cmd_report() -> int:
    trades = json.loads((OUT / "worked_trades.json").read_text())
    opts = {}
    for line in (OUT / "worked_options.jsonl").open():
        r = json.loads(line)
        opts[(r["sym"], r["day"], float(r["strike"]))] = [
            dict(x, t=datetime.strptime(x["t"], "%Y-%m-%d %H:%M:%S")) for x in r["rows"]]
    L = ["# Intraday funnel: worked days (step 2, discovery period only)", "",
         "Five first-of-day triggers per side from 2019–2024, one per year, picked with seed 20261218 before any "
         "price was looked at. The rule: `core/ops/intraday_watch.py` (pool, arm, trigger), exits and fills from "
         "`research/intraday_funnel/engine.py`. Option prices are real ICICI Breeze 1-minute trades. "
         f"**Bid-ask is provisional: {HALF_SPREAD:.1%} of premium on every fill** (the 5-session calibration replaces it). "
         "Charges at 2026 rates. R = net ÷ the debit paid (the spread's maximum loss). Check each day against the chart.", ""]
    summary = []
    for t in trades:
        eb = datetime.fromisoformat(t["entry_bar"])
        xb = datetime.fromisoformat(t["exit_bar"])
        px_in, rows_of = {}, {}
        for k in t["strikes"]:
            rows = opts.get((t["sym"], t["day"], float(k)), [])
            rows_of[k] = rows
            f = E.fill_open(rows, eb)
            if f:
                px_in[k] = f[0]
        sp = E.choose_spread(px_in, t["side"], t["raw_entry"], t["raw_atr"], int(t["lot"] or 0), HALF_SPREAD)
        L += [f"## {t['day']} {t['sym']} {t['side'].upper()}", "",
              f"- **Pool:** a {'breakout' if t['side'] == 'long' else 'breakdown'} {int(t['age'])} session(s) before D on "
              f"{t['vol_x']}x volume.",
              f"- **Trigger:** the {t['bar']} 5-minute bar, close {t['close']:g}, VWAP {t['vwap']:g}, RVOL {t['rvol']}, RSI {t['rsi']}; "
              f"ATR {t['atr']:g}.",
              f"- **Entry:** {eb:%H:%M} open {t['entry_px']:g} (unadjusted {t['raw_entry']:g}). Stop "
              f"{t['entry_px'] - (1 if t['side'] == 'long' else -1) * 0.25 * t['atr']:.2f}.",
              f"- **Exit:** {t['exit_reason']} on the {xb:%H:%M} bar ({t['exit_at']}), stock {t['exit_stock']:g}.",
              f"- **Options:** {t['expiry']} {t['right']}, lot {t['lot']} (bhavcopy {t['bhav']}). Entry prices (first traded "
              f"minute of the {eb:%H:%M} bar): " + ", ".join(f"{k:g}: {px_in.get(k, '—')}" for k in t["strikes"]) + "."]
        if not sp:
            L += ["- **No structure:** no strike pair fits the Rs 5,000 cap with a debit at most half the width "
                  "(or no option prints at entry). No trade.", ""]
            summary.append((t, None))
            continue
        out = {}
        for leg in ("long_k", "short_k"):
            rows = rows_of[sp[leg]]
            f = E.fill_close(rows, xb) if t["exit_at"] == "close" else (E.fill_open(rows, xb) or E.fill_close(rows, xb))
            out[leg] = f
        if not all(out.values()):
            L += ["- **Exit not priced:** a leg has no print after the exit. Counted as a data gap.", ""]
            summary.append((t, None))
            continue
        pnl = E.spread_pnl(sp, px_in[sp["long_k"]], px_in[sp["short_k"]], out["long_k"][0], out["short_k"][0], HALF_SPREAD)
        L += [f"- **Spread:** buy {sp['long_k']:g} / sell {sp['short_k']:g}, debit {pnl['debit']} a share = "
              f"Rs {pnl['risk_rs']:,} at risk.",
              f"- **Exit prices:** long {out['long_k'][0]} ({out['long_k'][1]}), short {out['short_k'][0]} ({out['short_k'][1]}).",
              f"- **Result:** gross {pnl['gross']} a share, charges {pnl['charges']}, net {pnl['net']} = "
              f"**Rs {pnl['net_rs']:,}, {pnl['R']:+.2f} R**.", "",
              "| Bar | O | H | L | C | ST |", "|---|---|---|---|---|---|"]
        for p in t["path"]:
            if eb.strftime("%H:%M") <= p["t"] <= xb.strftime("%H:%M") or p["t"] == t["bar"]:
                L.append(f"| {p['t']} | {p['o']:g} | {p['h']:g} | {p['l']:g} | {p['c']:g} | {'up' if p['st'] == -1 else 'down'} |")
        L.append("")
        summary.append((t, pnl))
    L += ["## Summary", "", "| Day | Stock | Side | Exit | R | Rs |", "|---|---|---|---|---|---|"]
    for t, p in summary:
        L.append(f"| {t['day']} | {t['sym']} | {t['side']} | {t['exit_reason']} | "
                 f"{'—' if not p else format(p['R'], '+.2f')} | {'no trade' if not p else format(p['net_rs'], ',')} |")
    L += ["", "Ten days are a check of the machinery, not a result: nothing is graded from them."]
    DOC.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[-14:]))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("requests", "report"))
    a = ap.parse_args(argv)
    return cmd_requests() if a.cmd == "requests" else cmd_report()


if __name__ == "__main__":
    raise SystemExit(main())
