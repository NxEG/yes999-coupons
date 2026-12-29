#!/usr/bin/env python3
"""The day's price reads stay inside the cap, and out of one burst.

The cap lives in scripts/refresh_prices.py, which is the only writer of
data/price-reads.json. A cap in the writer is worth nothing if nobody checks what the record
actually holds: on 27 Dec 2026 the record took 56 reads for one day, 48 of them between 12:59
and 13:22, and every guard in this repo passed, because none of them counted reads.

Two limits, both about staying unblocked rather than about tidiness:
  - no day holds more than DAILY_CAP reads, and
  - no rolling 60-minute window holds more than BURST_CAP reads.

A row without read_at cannot be placed in a window. Those rows are counted for their day and
reported, so a missing timestamp shows up as a measurement gap instead of a clean result.

    python3 scripts/check_price_reads.py [--record data/price-reads.json] [--quiet]
"""
import argparse
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_RECORD = os.path.join(ROOT, "data", "price-reads.json")

DAILY_CAP = 15
BURST_WINDOW_MIN = 60
BURST_CAP = 8

# A day that broke a limit before the limit existed. Named with its reason, counted, and
# printed on every run, so an exception can never be mistaken for a pass.
EXCEPTIONS = {
    "2026-12-27": "the day the cap was written: 56 reads, 48 of them inside 23 minutes, "
                  "before any counter existed",
}


# Articles read in parts: some rows read on one day, the rest on another. On 29 Dec 2026 a
# seven-read round gave noon-small-appliance seven fresh prices and left one row a day older;
# the round was reported as done and the article read as if all of it had been checked that
# day. The plan now takes whole articles, so no new split can be created; these are the ones
# already in the record, each named with the day it split and the day it must be whole by. The
# exception clears itself the moment every row of the article shares a read day, and it fails
# the guard past its deadline whatever the record says.
COVERAGE_EXCEPTIONS = {
    ("noon-small-appliance-prices", "2026-12-29"): (
        "2027-01-02", "the row the 29 Dec round left behind: 1 of 8 still read on 27 Dec"),
    ("noon-phone-prices", "2026-12-29"): (
        "2027-01-02", "5 of 8 rows read on 28 Dec, the rest on 29 Dec"),
    ("namshi-shoe-prices", "2026-12-29"): (
        "2027-01-02", "3 of 8 rows read on 28 Dec, the rest on 29 Dec"),
}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["reads"]


def day_of(row):
    return row.get("date") or (row.get("read_at") or "")[:10]


def busiest_hour(reads):
    stamps = []
    for r in reads:
        t = r.get("read_at")
        if t:
            stamps.append(dt.datetime.fromisoformat(t).replace(tzinfo=None))
    stamps.sort()
    best, best_end, start = 0, None, 0
    for i, t in enumerate(stamps):
        while t - stamps[start] > dt.timedelta(minutes=BURST_WINDOW_MIN):
            start += 1
        if i - start + 1 > best:
            best, best_end = i - start + 1, t
    return best, best_end


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", default=DEFAULT_RECORD)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    reads = load(a.record)
    days = {}
    for r in reads:
        days.setdefault(day_of(r), []).append(r)

    print("counted %d reads across %d day(s) in %s"
          % (len(reads), len(days), os.path.relpath(a.record, ROOT)))

    failures = []
    for day in sorted(days):
        rows = days[day]
        n = len(rows)
        hour_n, hour_end = busiest_hour(rows)
        no_time = sum(1 for r in rows if not r.get("read_at"))
        line = "  %s: %d read(s), busiest %d minute(s): %d" % (
            day, n, BURST_WINDOW_MIN, hour_n)
        if no_time:
            line += " (%d without read_at, so their window is unmeasured)" % no_time
        if day in EXCEPTIONS:
            line += " - excepted: %s" % EXCEPTIONS[day]
            print(line)
            continue
        print(line)
        if n > DAILY_CAP:
            failures.append("%s holds %d reads, over the %d cap" % (day, n, DAILY_CAP))
        if hour_n > BURST_CAP:
            failures.append("%s holds %d reads inside %d minutes ending %s, over the %d burst cap"
                            % (day, hour_n, BURST_WINDOW_MIN, hour_end, BURST_CAP))

    # Every row of an article, not most of them. An article is the unit a reader opens, so a
    # price checked for seven of its eight rows is an article half checked, and the page cannot
    # say which half. The record is read here the way the plan writes it.
    last = {}
    for r in reads:
        stamp = r.get("read_at") or (r.get("date") or "") + "T00:00:00"
        if r["url"] not in last or stamp > last[r["url"]][0]:
            last[r["url"]] = (stamp, r.get("article"), r.get("price"))
    # A row with no price rests a week by design (scripts/refresh_prices.py), so it is expected
    # to sit behind its article's newest read. It is left out of the coverage comparison and
    # counted out loud, so a row that really was forgotten cannot hide behind that exemption.
    by_article, resting = {}, 0
    for url, (stamp, article, price) in last.items():
        if price is None or str(price).strip() in ("—", ""):
            resting += 1
            continue
        by_article.setdefault(article, []).append(stamp)
    whole, today = 0, dt.date.today()
    for article in sorted(by_article):
        stamps = sorted(by_article[article])
        newest = stamps[-1][:10]
        behind = sum(1 for st in stamps if st[:10] != newest)
        if not behind:
            whole += 1
            continue
        key = (article, newest)
        if key in COVERAGE_EXCEPTIONS:
            deadline, reason = COVERAGE_EXCEPTIONS[key]
            if today.isoformat() <= deadline:
                print("  %s: %d of %d row(s) behind its newest read on %s - excepted until %s: %s"
                      % (article, behind, len(stamps), newest, deadline, reason))
                continue
            failures.append("%s still reads in parts (%d of %d behind %s) past its %s deadline: %s"
                            % (article, behind, len(stamps), newest, deadline, reason))
            continue
        failures.append("%s has %d of %d row(s) read before its newest read on %s: an article is "
                        "read whole, not row by row" % (article, behind, len(stamps), newest))
    print("  %d article(s) of %d read whole, %d in parts, %d row(s) with no price outside "
          "the count (read weekly)" % (whole, len(by_article), len(by_article) - whole, resting))

    if failures:
        print("FAIL: the price reads broke a limit")
        for f in failures:
            print("  " + f)
        print("The writer is scripts/refresh_prices.py: read the slice it plans, not the whole set.")
        return 1
    if not a.quiet:
        print("price reads ok: every day and every hour inside its cap (any excepted day is named above)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
