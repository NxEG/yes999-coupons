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


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["reads"]


def load_deferrals(path):
    if not os.path.exists(path):
        return {"deferred": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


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
    ap.add_argument("--deferrals", default=os.path.join(ROOT, "data", "price-deferrals.json"),
                    help="the list of rows deferred to a named day")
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

    # Every row accounted for. The rule used to be "every row of an article on the same day",
    # written because a seven-read round left one row of noon-small-appliance a day older and
    # nothing said so. The fault was a row nobody counted, not a split article: a day may take
    # part of an article as long as every row it did not reach is named in the deferral list
    # with the day it will be read. Two deferrals in a row is the failure, not the split.
    last, last_day = {}, max(day_of(r) for r in reads)
    for r in reads:
        stamp = r.get("read_at") or (r.get("date") or "") + "T00:00:00"
        if r["url"] not in last or stamp > last[r["url"]][0]:
            last[r["url"]] = (stamp, r.get("article"), r.get("price"))
    touched = {a for stamp, a, _ in last.values() if stamp[:10] == last_day}
    deferred = {d["url"]: d for d in load_deferrals(a.deferrals).get("deferred", [])}
    named = read_today = resting = blocks = 0
    for url, (stamp, article, price) in sorted(last.items()):
        if article not in touched:
            continue
        if price is None or str(price).strip() in ("—", ""):
            resting += 1
            continue
        if stamp[:10] == last_day:
            read_today += 1
            continue
        d = deferred.get(url)
        short = url.rsplit("/", 2)[-2][:28]
        # A row can be deferred because we chose not to read it, or because the shop refused to
        # serve the page. The two are not the same and the record must not blur them: a voluntary
        # deferral is a choice, an external block is evidence. Both are allowed once and neither is
        # allowed twice in a row - a block that runs two days is a problem, not a schedule.
        kind = (d or {}).get("type", "voluntary")
        if d and kind == "external_block" and d.get("times", 1) >= 2:
            failures.append("%s: row %s was blocked by the shop two days in a row (last %s, config "
                            "%s: %s)" % (article, short, d.get("deferred_on"),
                                         (d.get("evidence") or {}).get("config", "?"),
                                         (d.get("evidence") or {}).get("behaviour", "no evidence recorded")))
        elif d and kind == "external_block":
            blocks += 1
        elif not d:
            failures.append("%s: row %s was neither read on %s nor named in the deferral list"
                            % (article, short, last_day))
        elif kind == "voluntary" and d.get("times", 1) >= 2:
            failures.append("%s: row %s was deferred twice in a row (last on %s, to be read on %s)"
                            % (article, short, d.get("deferred_on"), d.get("read_on")))
        elif d.get("read_on") and d["read_on"] < last_day:
            failures.append("%s: row %s was deferred to %s and is still unread on %s"
                            % (article, short, d["read_on"], last_day))
        else:
            named += 1
    # A deferral names a day. If that day passes and the row is still unread, the promise was
    # broken - and the check belongs here, over every deferral, not only over the articles the last
    # round happened to touch: on 30 Dec 2026 six noon rows were due that day, noon refused the
    # pages, and no round touched those articles, so nothing looked at them at all. A documented
    # block explains one missed day; it does not excuse a second.
    overdue = 0
    for url, d in sorted(deferred.items()):
        due = d.get("read_on")
        if not due or due > last_day:
            continue
        st = last.get(url)
        if st and st[0][:10] >= due:
            continue
        short = url.rsplit("/", 2)[-2][:28]
        if d.get("type") == "external_block" and d.get("block_days", 0) <= 1:
            overdue += 1
            continue
        if any(url in f for f in failures):
            continue
        failures.append("%s: row %s was named for %s and is still unread (deferred %s, type %s)"
                        % (d.get("article", "?"), short, due, d.get("deferred_on"),
                           d.get("type", "voluntary")))
    if overdue:
        print("  %d row(s) missed the day they were named for, each explained by a documented "
              "block (allowed once)" % overdue)

    print("  last round %s: %d row(s) read, %d named as deferred with a day (%d of them a documented "
          "external block), %d with no price (read weekly), %d article(s) touched"
          % (last_day, read_today, named, blocks, resting, len(touched)))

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
