#!/usr/bin/env python3
"""
Market conditions model, step 1: raw data pull (docs/MARKET_CONDITIONS_MODEL_PLAN_2026-12-02.md).
Everything is cached under data_cache/conditions/raw (not in git); re-runs skip what exists.

    python scripts/conditions_fetch.py            # all sources
    python scripts/conditions_fetch.py --only nsdl
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

RAW = Path("data_cache/conditions/raw")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"}
YAHOO = ["^NSEI", "^BSESN", "^INDIAVIX", "INR=X", "^GSPC", "GC=F", "^TNX", "DX-Y.NYB", "^CRSLDX", "BZ=F", "CL=F"]


def get(url: str, data: bytes | None = None, headers: dict | None = None, tries: int = 5, timeout: int = 60) -> bytes:
    err = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception as e:          # network flakiness: retry with backoff
            err = e
            time.sleep(3 * (k + 1))
    raise RuntimeError(f"{url}: {err}")


def yahoo():
    for s in YAHOO:
        p = RAW / f"yahoo_{re.sub(r'[^A-Za-z0-9]', '_', s)}.csv"
        if p.exists():
            continue
        j = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}"
                           f"?interval=1d&period1=0&period2={int(time.time())}"))
        r = j["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        rows = ["date,o,h,l,c"]
        for i, t in enumerate(r["timestamp"]):
            c = q["close"][i]
            if c is None:
                continue
            d = datetime.fromtimestamp(t + r["meta"].get("gmtoffset", 0), timezone.utc).date()
            rows.append(f"{d},{q['open'][i]},{q['high'][i]},{q['low'][i]},{c}")
        p.write_text("\n".join(rows) + "\n")
        print(f"yahoo {s}: {len(rows) - 1} days from {rows[1].split(',')[0]}")


def files():
    for name, url in {"eia_brent_monthly.xls": "https://www.eia.gov/dnav/pet/hist_xls/RBRTEm.xls",
                      "eia_brent_daily.xls": "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls",
                      "gpr_monthly.xls": "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls",
                      "gpr_daily.xls": "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls"}.items():
        p = RAW / name
        if not p.exists():
            p.write_bytes(get(url, timeout=120))
            print(f"{name}: {p.stat().st_size} bytes")


def _cells(r):
    return [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]


def nsdl():
    """Monthly FPI net investment (INR crore) per calendar year 2002-2026 via the page's year dropdown."""
    out_p = RAW / "nsdl_fpi_monthly.json"
    out = json.loads(out_p.read_text()) if out_p.exists() else {}
    url = "https://www.fpi.nsdl.co.in/web/Reports/Yearwise.aspx?RptType=6"
    page = get(url).decode("utf8", "replace")
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
              "October", "November", "December"]
    for y in range(2002, 2027):
        if str(y) in out and len(out[str(y)]["rows"]) == 12:
            continue
        hid = dict(re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', page))
        form = {k: v for k, v in hid.items()}
        form.update({"__EVENTTARGET": "ddl", "__EVENTARGUMENT": "", "ddl": str(y)})
        page = get(url, data=urllib.parse.urlencode(form).encode(),
                   headers={"Content-Type": "application/x-www-form-urlencoded", "Referer": url}).decode("utf8", "replace")
        t = page[page.find('id="rpt"'):]
        hdr = re.search(r"Calendar Year - (\d{4})", t)
        rows = {}
        for r in re.split(r"<tr[^>]*>", t)[1:]:              # newer pages omit </tr>
            c = _cells(r)
            if c and c[0] in months:
                rows[c[0]] = c[1:]
        out[str(y)] = {"year_shown": hdr.group(1) if hdr else None, "rows": rows}
        print(f"nsdl {y}: shown {out[str(y)]['year_shown']}, {len(rows)} months, Jan equity {rows.get('January', ['?'])[0]}")
        time.sleep(1)
    out_p.write_text(json.dumps(out, indent=0))


def nse_pe():
    """NIFTY 50 P/E, P/B, div yield on each month's last trading day from NSE's index-close archive (from 2012)."""
    out_p = RAW / "nse_pe_monthly.json"
    out = json.loads(out_p.read_text()) if out_p.exists() else {}
    days = [l.split(",")[0] for l in (RAW / "yahoo__NSEI.csv").read_text().splitlines()[1:]]
    last = {}
    for d in days:
        last[d[:7]] = d
    for ym, d in sorted(last.items()):
        if ym < "2012-06" or ym in out or ym >= date.today().strftime("%Y-%m"):
            continue
        dd = date.fromisoformat(d)
        for back in range(0, 5):                      # Yahoo's last day may differ from NSE's: step back
            x = date.fromordinal(dd.toordinal() - back)
            try:
                txt = get(f"https://archives.nseindia.com/content/indices/ind_close_all_{x:%d%m%Y}.csv",
                          headers={"Referer": "https://www.nseindia.com/"}, tries=2, timeout=30).decode("utf8", "replace")
            except RuntimeError:
                continue
            row = next((l.split(",") for l in txt.splitlines()
                        if l.split(",")[0].strip() in ("Nifty 50", "CNX Nifty", "S&P CNX Nifty")), None)
            if row:
                out[ym] = {"date": str(x), "close": row[5], "pe": row[10], "pb": row[11], "dy": row[12]}
                break
        print(f"pe {ym}: {out.get(ym)}")
        out_p.write_text(json.dumps(out, indent=0))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["yahoo", "files", "nsdl", "pe"])
    a = ap.parse_args(argv)
    RAW.mkdir(parents=True, exist_ok=True)
    steps = {"yahoo": yahoo, "files": files, "nsdl": nsdl, "pe": nse_pe}
    for k, f in steps.items():
        if a.only in (None, k):
            try:
                f()
            except Exception as e:
                print(f"{k} FAILED: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
