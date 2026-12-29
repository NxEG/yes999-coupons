#!/usr/bin/env python3
"""The plan must read every row it named for today.

A row named in the deferral file with a day is a promise. If the next day's plan does not include
it, the row is deferred twice in a row - which the guard fails, and rightly: the promise was the
only thing standing between that row and silence. So the plan puts named rows first, then fills
the rest of the allowance with the oldest rows, and the case here holds it to that on the real
record as it stands.

Run: python3 tests/plan_cases.py
"""
import contextlib
import datetime
import importlib.util
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location(
    "rp", os.path.join(ROOT, "scripts", "refresh_prices.py"))
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)

failures = 0


def plan(record, deferrals, at):
    d = tempfile.mkdtemp(prefix="plan-y999-")
    rp_path = os.path.join(d, "price-reads.json")
    with open(rp_path, "w", encoding="utf-8") as f:
        json.dump(record, f)
    dpath = os.path.join(d, "price-deferrals.json")
    with open(dpath, "w", encoding="utf-8") as f:
        json.dump(deferrals, f)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rp.plan(record, at, dpath)
    out = buf.getvalue()
    # the slice is the block under "read these next"; the deferred and untouched lists that
    # follow also carry URLs, and counting those was how a 15-row slice read as 20.
    chosen, inside = [], False
    for line in out.splitlines():
        if line.startswith("  read these next"):
            inside = True
            continue
        if inside and not line.startswith("    "):
            inside = False
        if inside and "https://" in line:
            chosen.append(line.split()[-1])
    return out, chosen


def row(url, day, article="a-prices", price="10.00"):
    return {"date": day, "read_at": day + "T09:00:00+02:00", "article": article,
            "url": url, "status": 200, "price": price}


reads = [row("https://example.test/%d" % i, "2026-12-28") for i in range(20)]
named = [{"url": "https://example.test/%d" % i, "article": "a-prices", "deferred_on": "2026-12-29",
          "read_on": "2026-12-30", "times": 1, "reason": "case"} for i in range(9)]
out, chosen = plan({"reads": reads}, {"deferred": named}, datetime.datetime(2026, 12, 30, 10, 0))
missing = [d["url"] for d in named if d["url"] not in chosen]
ok = not missing and len(chosen) == rp.DAILY_CAP
print(("ok    " if ok else "WRONG ") + "every row named for today is in the day's slice (%d of %d "
      "chosen, %d named missing)" % (len(chosen), rp.DAILY_CAP, len(missing)))
failures += 0 if ok else 1

# more named rows than the allowance: the plan cannot keep the promise, and must say so rather
# than quietly drop one.
named_many = [{"url": "https://example.test/%d" % i, "article": "a-prices",
               "deferred_on": "2026-12-29", "read_on": "2026-12-30", "times": 1,
               "reason": "case"} for i in range(20)]
out, chosen = plan({"reads": reads}, {"deferred": named_many}, datetime.datetime(2026, 12, 30, 10, 0))
ok = len(chosen) == rp.DAILY_CAP and "named as deferred for today" in out
print(("ok    " if ok else "WRONG ") + "more named rows than the allowance: the slice stops at the "
      "cap (%d chosen)" % len(chosen))
failures += 0 if ok else 1

print("%d case(s), %d failure(s)" % (2, failures))
sys.exit(1 if failures else 0)
