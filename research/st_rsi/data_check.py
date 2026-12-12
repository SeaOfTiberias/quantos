"""ST-RSI-R1-BB-v2 data check (prereg docs/ST_RSI_R1_BB_V2_PREREG_2026-12-12.md, "Order of work" step 1).

Reports sessions kept and skipped, signal counts by year and index, and the replication diagnostic:
the spot signal held to the 15:15 close with no stop (gross bps of the index), full day vs 09:30-13:30.
No option P&L. Output: research/st_rsi/data_check_2026-12-12.txt"""
from __future__ import annotations

import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.atr_vwap import index_options as IO  # noqa: E402
from research.st_rsi import engine as E  # noqa: E402

START, END = date(2019, 2, 12), date(2026, 11, 30)
OUT = Path(__file__).with_name("data_check_2026-12-12.txt")


def pf(xs):
    g = sum(x for x in xs if x > 0)
    b = -sum(x for x in xs if x < 0)
    return float("inf") if b == 0 else g / b


def stats(xs):
    if not xs:
        return "n 0"
    sd = statistics.stdev(xs) if len(xs) > 1 else 0
    t = statistics.mean(xs) / (sd / len(xs) ** 0.5) if sd else 0
    return f"n {len(xs)}, mean {statistics.mean(xs):+.2f} bps, PF {pf(xs):.2f}, t {t:+.2f}"


def main():
    fo = IO.load()
    fo_days = sorted(fo)
    lines = [f"ST-RSI-R1-BB-v2 data check, window {START} .. {END}. No option P&L.", ""]
    for index in ("NIFTY", "BANKNIFTY"):
        df = E.load_bars(index)
        dd = E.daily(df)
        eod_rows = {r.d: i for i, r in df[df["t"] == E.EOD_BAR].iterrows()}
        expiry = {d for d, day in fo.items() if index in day and d in day[index].expiries}
        prev_fo = {}
        j = 0
        for d in dd.index:                       # latest bhavcopy day strictly before d
            while j < len(fo_days) and fo_days[j] < d:
                j += 1
            prev_fo[d] = fo_days[j - 1] if j else None

        lines += [f"== {index} ==", f"5m bars {len(df)}, first {df['ts'].iloc[0]}, last {df['ts'].iloc[-1]}"]
        status = {}
        for d, r in dd.iterrows():
            if not (START <= d <= END):
                continue
            if r["nbars"] < E.MIN_SESSION_BARS:
                status[d] = "short session"
            elif d in expiry:
                status[d] = "expiry day"
            elif prev_fo[d] is None or prev_fo[d] != r["prev_d"]:
                status[d] = "no D-1 bhavcopy"
            elif r[["r1", "atr"]].isna().any():
                status[d] = "no D-1 R1/ATR"
            elif d not in eod_rows:
                status[d] = "no 15:10 bar"
            else:
                status[d] = "kept"
        by_y = defaultdict(Counter)
        for d, s in status.items():
            by_y[d.year][s] += 1
        cats = ["kept", "expiry day", "short session", "no D-1 bhavcopy", "no D-1 R1/ATR", "no 15:10 bar"]
        lines.append("Sessions by year: " + " | ".join(cats))
        for y in sorted(by_y):
            lines.append(f"  {y}: " + " | ".join(str(by_y[y][c]) for c in cats))
        tot = Counter(status.values())
        lines.append("  all : " + " | ".join(str(tot[c]) for c in cats))

        # indicator sanity
        w = df[(df["d"] >= START) & (df["d"] <= END)]
        lines.append(f"Indicator NaNs in window: st_dir {int(w['st_dir'].isna().sum())}, rsi {int(w['rsi'].isna().sum())}, "
                     f"bbu {int(w['bbu'].isna().sum())}; uptrend share {(w['st_dir'] == -1).mean():.1%}; "
                     f"RSI>70 share {(w['rsi'] > 70).mean():.1%}")

        variants = {
            "frozen 09:30-13:30 closes": (E.SIG_FIRST, E.SIG_LAST),
            "09:20-13:30 closes (incl. 09:15 bar)": (time(9, 15), E.SIG_LAST),
            "09:20-15:10 closes (all day)": (time(9, 15), time(15, 5)),
        }
        for label, (a, b) in variants.items():
            sig = E.signals(df, dd, index, a, b)
            for skip_expiry in (True, False):
                keep = {d for d, s in status.items()
                        if s == "kept" or (not skip_expiry and s == "expiry day" and d in eod_rows)}
                ss = {d: s for d, s in sig.items() if d in keep}
                rets_c, rets_o, per_y, rets_y = [], [], Counter(), defaultdict(list)
                for d, s in sorted(ss.items()):
                    eod = float(df.at[eod_rows[d], "close"])
                    nxt = s.i_sig + 1
                    if df.at[nxt, "d"] != d:
                        continue
                    o = float(df.at[nxt, "open"])
                    rc = (eod / s.sig_close - 1) * 1e4
                    ro = (eod / o - 1) * 1e4
                    rets_c.append(rc); rets_o.append(ro)
                    per_y[d.year] += 1; rets_y[d.year].append(ro)
                tag = "expiry days skipped" if skip_expiry else "expiry days kept"
                lines.append(f"-- signal {label}, {tag}: sessions with a signal {len(rets_o)} "
                             f"of {len(keep)} ({len(rets_o) / max(1, len(keep)):.1%})")
                lines.append(f"   held to 15:15, entry at signal close: {stats(rets_c)}")
                lines.append(f"   held to 15:15, entry at next open   : {stats(rets_o)}")
                seen = [x for d, x in zip(sorted(ss), rets_o) if d >= date(2024, 1, 1)]
                lines.append(f"   2024-26 (next open): {stats(seen)}")
                if label.startswith("frozen") and skip_expiry:
                    lines.append("   by year (next open): " + "; ".join(
                        f"{y} n{per_y[y]} {statistics.mean(rets_y[y]):+.1f}" for y in sorted(per_y)))
                    tc = Counter(s.t_sig_close for s in ss.values())
                    buckets = Counter()
                    for k, v in tc.items():
                        hh = int(k[:2])
                        buckets["09:30-10:00" if k <= "10:00" else f"{hh:02d}:xx"] += v
                    lines.append("   signal close time: " + ", ".join(f"{k} {buckets[k]}" for k in sorted(buckets)))
        lines.append("")
    lines += ["User's audit (outside the repo), 2019-2026 gross, to compare:",
              "  NIFTY +4.93 bps (with 09:15 bar) -> +7.10 (09:30-13:30); BANKNIFTY +9.03 -> +10.32;",
              "  2024-2026 +3.6 to +4.0 bps; 18-year n 1,703 / 1,705."]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
