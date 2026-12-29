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


def run(reads):
    d = tempfile.mkdtemp()
    path = os.path.join(d, "price-reads.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"note": "case", "reads": reads, "rule": "case"}, f, indent=1)
    p = subprocess.run([sys.executable, GUARD, "--record", path],
                       capture_output=True, text=True)
    return p.returncode, p.stdout


CASES = [
    # name, reads, expected exit code
    ("16 reads on one day is over the 15 cap",
     [read("https://example.test/p%d" % i, "2026-12-28T%02d:%02d:00" % (7 + i // 4, (i % 4) * 15))
      for i in range(16)], 1),
    ("9 reads inside one hour is a burst",
     [read("https://example.test/q%d" % i, "2026-12-28T09:%02d:00" % (i * 6)) for i in range(9)], 1),
    ("8 reads spread over three hours passes",
     [read("https://example.test/r%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(8)], 0),
    ("the excepted day passes and is named",
     [read("https://example.test/s%d" % i, "2026-12-27T13:%02d:00" % i) for i in range(16)], 0),
    # An article is the unit a reader opens: all of its rows on one day, or the article is half
    # checked and the page cannot say which half. Both directions, so the rule is shown to bite.
    ("an article read whole passes",
     [read("https://example.test/w%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(8)], 0),
    ("an article read in parts fails, naming the rows left behind",
     [read("https://example.test/x%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [read("https://example.test/x7", "2026-12-27T09:00:00")], 1),
    # A row with no price rests a week by design: it must not read as a row left behind, and it
    # must be counted out loud rather than silently skipped.
    ("a row with no price does not count as behind",
     [read("https://example.test/n%d" % i, "2026-12-28T%02d:%02d:00" % (8 + i // 3, (i % 3) * 20))
      for i in range(7)] + [{"date": "2026-12-21", "read_at": "2026-12-21T09:00:00",
                             "article": "noon-phone-prices", "url": "https://example.test/n7",
                             "status": 200, "price": None}], 0),
    ("a row with no read_at is counted, and its gap is reported",
     [{"date": "2026-12-28", "article": "noon-phone-prices", "url": "https://example.test/t",
       "status": 200, "price": "1.00"}], 0),
]

failures = 0
for name, reads, want in CASES:
    code, out = run(reads)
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
