#!/usr/bin/env python3
"""The price-read guard must fail a burst, and still pass a day that respects the cap.

On 27 Dec 2026 the record took 56 reads for one day, 48 of them inside 23 minutes, and every
guard in this repo passed because none of them counted reads. The cap now lives in the writer
(scripts/refresh_prices.py); this holds the record to it. Both directions are here: a guard
that only ever passes is a comment, and a guard that fails a normal day gets switched off.

Run: python3 tests/price_read_cases.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GUARD = os.path.join(ROOT, "scripts", "check_price_reads.py")


def read(url, at, status=200):
    return {"date": at[:10], "read_at": at, "article": "noon-phone-prices", "url": url,
            "status": status, "price": "100.00", "was": "120.00", "bank": None}


def run(reads, deferred=()):
    d = tempfile.mkdtemp()
    path = os.path.join(d, "price-reads.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"note": "case", "reads": reads, "rule": "case"}, f, indent=1)
    dpath = os.path.join(d, "price-deferrals.json")
    with open(dpath, "w", encoding="utf-8") as f:
        json.dump({"rule": "case", "deferred": list(deferred)}, f, indent=1)
    p = subprocess.run([sys.executable, GUARD, "--record", path, "--deferrals", dpath],
                       capture_output=True, text=True)
    return p.returncode, p.stdout


CASES = [
    # name, reads, expected exit code
    ("16 reads on one day is over the 15 cap",
     [read("https://example.test/p%d" % i, "2026-12-28T%02d:%02d:00" % (7 + i // 4, (i % 4) * 15))
      for i in range(16)], 1, ()),
    ("9 reads inside one hour is a burst",
     [read("https://example.test/q%d" % i, "2026-12-28T09:%02d:00" % (i * 6)) for i in range(9)], 1, ()),
    ("8 reads spread over three hours passes",
     [read("https://example.test/r%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(8)], 0, ()),
    ("the excepted day passes and is named",
     [read("https://example.test/s%d" % i, "2026-12-27T13:%02d:00" % i) for i in range(16)], 0, ()),
    # No row goes unaccounted. A day may take part of an article as long as every row it did not
    # reach is named with the day it will be read; two deferrals in a row is the failure.
    ("an article read whole passes",
     [read("https://example.test/w%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(8)], 0, ()),
    ("part of an article read, the rest named with a day, passes",
     [read("https://example.test/x%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [read("https://example.test/x7", "2026-12-27T09:00:00")], 0,
     ({"url": "https://example.test/x7", "article": "noon-phone-prices",
       "deferred_on": "2026-12-28", "read_on": "2026-12-29", "times": 1},)),
    ("a row neither read nor named fails",
     [read("https://example.test/y%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [read("https://example.test/y7", "2026-12-27T09:00:00")], 1, ()),
    ("a row deferred twice in a row fails",
     [read("https://example.test/z%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [read("https://example.test/z7", "2026-12-27T09:00:00")], 1,
     ({"url": "https://example.test/z7", "article": "noon-phone-prices",
       "deferred_on": "2026-12-28", "read_on": "2026-12-29", "times": 2},)),
    # A shop that refuses the page is not a choice of ours. It is allowed once, named with its
    # evidence, and it fails the same way as any other deferral if it runs two days.
    ("a row blocked by the shop once passes and is counted as a block",
     [read("https://example.test/b%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [read("https://example.test/b7", "2026-12-27T09:00:00")], 0,
     ({"url": "https://example.test/b7", "article": "noon-phone-prices",
       "deferred_on": "2026-12-28", "read_on": "2026-12-29", "times": 1,
       "type": "external_block",
       "evidence": {"site": "noon.com", "config": "config-h",
                    "behaviour": "empty JS shell, title empty, body length 0"}},)),
    ("a row blocked two days in a row fails",
     [read("https://example.test/c%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [read("https://example.test/c7", "2026-12-27T09:00:00")], 1,
     ({"url": "https://example.test/c7", "article": "noon-phone-prices",
       "deferred_on": "2026-12-28", "read_on": "2026-12-29", "times": 2,
       "type": "external_block",
       "evidence": {"site": "noon.com", "config": "config-h", "behaviour": "Access Denied"}},)),
    ("a row that missed the day it was named for fails",
     [read("https://example.test/v%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [read("https://example.test/v7", "2026-12-27T09:00:00")], 1,
     ({"url": "https://example.test/v7", "article": "noon-phone-prices",
       "deferred_on": "2026-12-26", "read_on": "2026-12-27", "times": 1},)),
    # A deferral names a day. The row below belongs to an article the last round never touched, so
    # nothing in the per-article check looks at it - and on 30 Dec 2026 six noon rows sat exactly
    # like that. The overdue check runs over every deferral, not only over touched articles.
    ("a deferred row that missed its day fails even when its article was not touched",
     [read("https://example.test/d%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(8)], 1,
     ({"url": "https://example.test/other-article-row", "article": "another-article",
       "deferred_on": "2026-12-26", "read_on": "2026-12-27", "times": 1},)),
    ("a row with no read_at is counted, and its gap is reported",
     [{"date": "2026-12-28", "article": "noon-phone-prices", "url": "https://example.test/t",
       "status": 200, "price": "1.00"}], 0, ()),
]

failures = 0
for name, reads, want, deferred in CASES:
    code, out = run(reads, deferred)
    ok = code == want
    print(("PASS  " if ok else "FAIL  ") + name + " (exit %d, wanted %d)" % (code, want))
    if not ok:
        failures += 1
        print("      " + out.replace("\n", "\n      "))
    elif "counted" not in out:
        print("      the guard did not print what it counted")
        failures += 1

print("%d case(s), %d failure(s)" % (len(CASES), failures))
sys.exit(1 if failures else 0)
