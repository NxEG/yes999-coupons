#!/usr/bin/env python3
"""The page-date guard must catch a price row that lies about when it was read.

The row's date cell is the one place on a price page that may carry a date other than the
page's dateModified, and until 29 Dec 2026 it was the one place nothing checked. Two ways it
goes wrong, both seen that day: a row read two days ago with nothing saying so, and a row
wearing a date the record does not support.

Every case is a whole page and a whole record, run through the guard the deploy runs. Four
must fail and two must pass: a guard that only ever passes is a comment, and a guard that
fails a correct page gets switched off.

Run: python3 tests/price_row_date_cases.py
"""
import datetime
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GUARD = os.path.join(ROOT, "scripts", "check_page_dates.py")
URL = "https://www.noon.com/saudi-en/technic-backhoe-loader/Z9441B5293BE146CD2142Z/p/"

PAGE = """<!doctype html><html lang="ar"><head><meta charset="utf-8"><title>case</title>
<script type="application/ld+json">{"@type":"Article","datePublished":"2026-12-01",
"dateModified":"2026-12-29"}</script></head><body>
<h2>الأسعار</h2><table><tr><th>السعر (ريال)</th><th>صفحة الطقم</th><th>آخر قراءة</th></tr>
%s</table>
</body></html>"""

OLD = "آخر تحقق من السعر: 27 ديسمبر 2026 — 13:21 — السعر ممكن يكون اتغيّر"
OLD_BARE = "27 ديسمبر 2026 — 13:21"
FRESH = "29 ديسمبر 2026 — 13:00"
FRESH_WARNED = "آخر تحقق من السعر: 29 ديسمبر 2026 — 13:00 — السعر ممكن يكون اتغيّر"
# a row wearing today's date while the record's newest read for it is two days old
BORROWED = "29 ديسمبر 2026 — 13:21"


def row(cell, url=URL):
    return '<tr><td>36.50</td><td><a href="%s" rel="nofollow">افتح</a></td><td>%s</td></tr>' % (url, cell)


def record(*stamps):
    return {"reads": [{"date": t[:10], "read_at": t, "article": "noon-lego-prices",
                       "url": URL, "status": 200, "price": "36.50"} for t in stamps]}


CASES = [
    # name, rows, record stamps, now, expected exit code
    ("a row two days old that says nothing about it fails",
     [row(OLD_BARE)], ["2026-12-27T13:21:00"], "2026-12-30T09:00", 1),
    ("the same row carrying the warning passes",
     [row(OLD)], ["2026-12-27T13:21:00"], "2026-12-30T09:00", 0),
    ("a row left behind by its own table fails, with no clock needed",
     [row(FRESH), row(OLD_BARE)], ["2026-12-29T13:00:00", "2026-12-27T13:21:00"],
     "2026-12-29T13:30", 1),
    ("a row wearing a date the record does not support fails",
     [row(BORROWED)], ["2026-12-27T13:21:00"], "2026-12-29T13:30", 1),
    ("a row read this hour with no warning passes",
     [row(FRESH)], ["2026-12-29T13:00:00"], "2026-12-29T13:30", 0),
    ("a fresh row carrying the warning fails",
     [row(FRESH_WARNED)], ["2026-12-29T13:00:00"], "2026-12-29T13:30", 1),
]

# The guard must judge a row's age on the clock the record is written in, not the clock of the
# machine it runs on. It used the machine's clock on 29 Dec 2026, CI runs in UTC, and a row the
# build had correctly warned about looked 46 hours old - so the guard failed the deploy for a
# warning that was right. These three checks hold the clock to the record.
spec = importlib.util.spec_from_file_location("cpd", GUARD)
cpd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cpd)

failures = 0
CLOCK_CASES = [
    ("the clock comes from the record's +02:00 stamps",
     cpd.site_offset([{"read_at": "2026-12-27T13:21:00+02:00"}]), datetime.timedelta(hours=2)),
    ("a UTC record gets a UTC clock",
     cpd.site_offset([{"read_at": "2026-12-27T13:21:00+00:00"}]), datetime.timedelta(0)),
    ("a record with no offset falls back to the site's two hours",
     cpd.site_offset([]), datetime.timedelta(hours=2)),
]
for name, got, want in CLOCK_CASES:
    ok = got == want
    print(("ok    " if ok else "WRONG ") + name + " (got %s, wanted %s)" % (got, want))
    failures += 0 if ok else 1
cairo_now = (datetime.datetime.now(datetime.timezone.utc)
             .astimezone(datetime.timezone(datetime.timedelta(hours=2))).replace(tzinfo=None))
got = cpd.now_for([{"read_at": "2026-12-27T13:21:00+02:00"}])
ok = abs((got - cairo_now).total_seconds()) < 120
print(("ok    " if ok else "WRONG ") + "the guard's now is the site's now (got %s, site %s)"
      % (got.strftime("%H:%M"), cairo_now.strftime("%H:%M")))
failures += 0 if ok else 1

for name, rows, stamps, now, want in CASES:
    d = tempfile.mkdtemp(prefix="prd-y999-")
    page = os.path.join(d, "index.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(PAGE % "".join(rows))
    rec = os.path.join(d, "price-reads.json")
    with open(rec, "w", encoding="utf-8") as f:
        json.dump(record(*stamps), f)
    p = subprocess.run([sys.executable, GUARD, page, "--record", rec, "--now", now],
                       capture_output=True, text=True)
    ok = p.returncode == want
    print(("ok    " if ok else "WRONG ") + name + " (exit %d, wanted %d)" % (p.returncode, want))
    if not ok:
        failures += 1
        print("      " + (p.stdout + p.stderr).replace("\n", "\n      "))
    elif "price row(s)" not in p.stdout:
        print("      the guard did not say how many price rows it checked")
        failures += 1

print("%d case(s), %d failure(s)" % (len(CASES) + len(CLOCK_CASES) + 1, failures))
sys.exit(1 if failures else 0)
