#!/usr/bin/env python3
"""The price refresh reads at most 15 product pages a day, and records them here.

Why this exists: on 27 Dec 2026 the refresh read 48 product pages between 12:59 and 13:22
and the record held 56 reads for that day. Nothing stopped it because nothing was counting.
noon and Namshi are the two stores the user told us never to crawl in volume, and a block
there takes every price page on the site down at once. A daily cap written in a note is not
a limit; the writer has to be the limit.

The record data/price-reads.json is the only place a read can enter, and this script is the
only writer. Pages cannot be fetched from a plain HTTP client here: on 27 Dec 2026 curl got
HTTP/2 INTERNAL_ERROR and then a 30-second timeout on both stores, so a browser session does
the reading and hands the numbers back through --record.

  --plan               today's slice: the pages read longest ago, at most what is left of
                       today's allowance, and how many days full coverage takes at this pace
  --record FILE.json   append the reads a browser session made; refuses more than the day's
                       remaining allowance, or more than the burst cap inside one hour
  --check              what today holds so far, and whether it broke a limit

Reaching the cap is the normal end of a day: it prints the count and the reason and exits 0.
A non-zero exit means a write was refused, never that the cap was reached.

    python3 scripts/refresh_prices.py --plan
    python3 scripts/refresh_prices.py --record /tmp/reads.json
"""
import argparse
import datetime as dt
import json
import math
import os
import time
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD = os.path.join(ROOT, "data", "price-reads.json")

DAILY_CAP = 15          # reads per calendar day, across every article
DASH_DAYS = 7           # a row with no price is re-read weekly, not daily
BURST_WINDOW_MIN = 60   # reads inside one hour are a burst, not a spread
BURST_CAP = 8           # at most this many inside one hour
READS_MAX_AGE_MIN = 60  # a reads file older than this is not from the session that read


def load(path=RECORD):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(doc, path=RECORD):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
        f.write("\n")


def now_minute(at=None):
    return (at or dt.datetime.now()).replace(second=0, microsecond=0)


def day_of(row):
    return row.get("date") or (row.get("read_at") or "")[:10]


def reads_on(reads, day):
    return [r for r in reads if day_of(r) == day]


def in_last_hour(reads, at):
    start = at - dt.timedelta(minutes=BURST_WINDOW_MIN)
    out = []
    for r in reads:
        t = r.get("read_at")
        if not t:
            continue
        when = dt.datetime.fromisoformat(t).replace(tzinfo=None)
        if start < when <= at:
            out.append(r)
    return out


def last_read_by_url(reads):
    last = {}
    for r in reads:
        stamp = r.get("read_at") or (r.get("date") or "") + "T00:00:00"
        if r["url"] not in last or stamp > last[r["url"]][0]:
            last[r["url"]] = (stamp, r.get("article"), r.get("price"))
    return last


def plan(doc, at):
    reads = doc["reads"]
    today = at.date().isoformat()
    used = len(reads_on(reads, today))
    left = max(0, DAILY_CAP - used)
    last = last_read_by_url(reads)
    # A row with no price is due once a week, not once a day: there is no price that can go
    # stale, and re-reading it daily spends a read that a row with a price needs. This is what
    # makes the day's fifteen add up - an article with one such row costs seven reads, so eight
    # and seven fill the day exactly instead of leaving seven reads unused. The row's cell says
    # "مفيش سعر متاح — آخر محاولة: <date>" so a week-old attempt is stated, not implied.
    due, resting = {}, 0
    for url, (stamp, article, price) in last.items():
        no_price = price is None or str(price).strip() in ("—", "")
        if no_price:
            read_at = dt.datetime.fromisoformat(stamp)
            if read_at.tzinfo is not None:
                read_at = read_at.replace(tzinfo=None)
            age_days = (at - read_at).days
            if age_days < DASH_DAYS:
                resting += 1
                continue
        due[url] = (stamp, article, price)
    if resting:
        print("  %d row(s) with no price are read weekly and are not due yet" % resting)
    order = sorted(due.items(), key=lambda kv: (kv[1][0], kv[1][1] or "", kv[0]))
    print("price refresh plan for %s" % today)
    print("  reads recorded today: %d of %d, allowance left: %d" % (used, DAILY_CAP, left))
    print("  tracked product pages: %d" % len(last))
    if left == 0:
        print("  cap reached: nothing to read today. This is the cap working, not a fault.")
        return 0
    # A slice takes whole articles, not the first N pages in the queue. On 29 Dec 2026 the plan
    # filled the allowance row by row and left one row of noon-small-appliance unread - the
    # article had seven of its eight prices refreshed and one a day older, and nobody could see
    # that from the plan. An article is the unit a reader opens, so it is the unit that gets
    # read: an article whose whole set does not fit waits for the next day.
    by_article = {}
    for url, (stamp, article, _price) in order:
        by_article.setdefault(article, []).append((url, stamp))
    print("  read these next, whole articles, oldest first:")
    taken, skipped = 0, []
    for article in sorted(by_article, key=lambda a: min(st for _, st in by_article[a])):
        rows = by_article[article]
        if taken + len(rows) <= left:
            for url, stamp in rows:
                print("    %-28s %s  %s" % (article, stamp[:16], url))
            taken += len(rows)
        else:
            skipped.append((article, len(rows)))
    if skipped:
        print("  left for another day, because an article is read whole:")
        for article, n in skipped:
            print("    %-28s %d row(s) - needs %d, %d left today" % (article, n, n, left - taken))
    # Days to full coverage, packing whole articles. 48 pages at 15 a day looks like four days,
    # but every article here has eight rows and two articles need sixteen, so a day carries one
    # article and the estimate that ignored packing promised a day that cannot happen.
    sizes = sorted((len(v) for v in by_article.values()), reverse=True)
    days, room = 0, 0
    for n in sizes:
        if n > room:
            days += 1
            room = DAILY_CAP
        room -= n
    print("  at %d a day in whole articles, full coverage of %d pages takes %d day(s)"
          % (DAILY_CAP, len(last), days))
    print("  burst rule: at most %d reads inside %d minutes, and %d is the whole day"
          % (BURST_CAP, BURST_WINDOW_MIN, DAILY_CAP))
    return 0


def record(doc, path, at, data_path=RECORD):
    reads = doc["reads"]
    today = at.date().isoformat()
    used = len(reads_on(reads, today))
    left = DAILY_CAP - used
    # A reads file has to say when it was captured and by which session. On 29 Dec 2026 a
    # stale /tmp/reads.json from the previous day was sitting in the other box, was picked up
    # by this command, and eight reads from 28 December were written as today's - the record
    # then claimed a reading nobody had taken. The file's age is checked twice: the file's
    # mtime (any touch moves it) and a captured_at written inside it (nothing but the session
    # moves that). An array on its own can say neither, so it is refused.
    if os.path.getmtime(path) < time.time() - READS_MAX_AGE_MIN * 60:
        print("refused: %s was last written %.0f minutes ago; a reads file older than %d "
              "minutes is not from this session." % (path, (time.time() - os.path.getmtime(path)) / 60,
                                                     READS_MAX_AGE_MIN))
        return 2
    with open(path, encoding="utf-8") as f:
        doc_in = json.load(f)
    if isinstance(doc_in, list):
        print("refused: %s is a bare array. It must be an object with session_id, captured_at "
              "and reads, so the record can say when and by which session the reads were taken."
              % path)
        return 2
    if not isinstance(doc_in, dict):
        print("refused: %s must hold an object with session_id, captured_at and reads" % path)
        return 2
    missing = [k for k in ("session_id", "captured_at", "reads") if not doc_in.get(k)]
    if missing:
        print("refused: %s is missing %s" % (path, ", ".join(missing)))
        return 2
    try:
        captured = dt.datetime.fromisoformat(doc_in["captured_at"])
    except ValueError:
        print("refused: captured_at is not an ISO timestamp: %r" % doc_in["captured_at"])
        return 2
    if captured.tzinfo is None:
        captured = captured.replace(tzinfo=dt.timezone(dt.timedelta(hours=2)))
    # `at` is the clock this run recorded with and it may be naive; compare like with like.
    _captured = captured.replace(tzinfo=None) if at.tzinfo is None else captured
    _at = at if at.tzinfo is not None else at
    age_min = (_at - _captured).total_seconds() / 60
    if age_min > READS_MAX_AGE_MIN or age_min < -5:
        print("refused: the file says it was captured at %s, %.0f minutes from now (%s); a "
              "reads file older than %d minutes is not from this session."
              % (doc_in["captured_at"], age_min, at.isoformat(), READS_MAX_AGE_MIN))
        return 2
    incoming = doc_in["reads"]
    if not isinstance(incoming, list) or not incoming:
        print("refused: %s holds no reads, so nothing was recorded" % path)
        return 2

    known = last_read_by_url(reads)
    notes = {}
    for r in reversed(reads):
        if r.get("article") and r.get("note"):
            notes.setdefault(r["article"], r["note"])

    errors = []
    for i, r in enumerate(incoming, 1):
        url = r.get("url")
        if url not in known:
            errors.append("read %d: %s is not a tracked product page; a new page needs a table row first"
                          % (i, url))
            continue
        if r.get("status") is None:
            errors.append("read %d: no status" % i)
        if not r.get("article"):
            r["article"] = known[url][1]
        if not r.get("note"):
            r["note"] = notes.get(r.get("article"), "")
    if errors:
        print("refused, nothing written:")
        for e in errors:
            print("  " + e)
        return 2

    if left <= 0:
        print("cap reached: %d of %d reads already recorded for %s, so these %d were not recorded."
              % (used, DAILY_CAP, today, len(incoming)))
        print("This is the cap working, not a fault. The pages stay on their previous read date.")
        return 0
    if len(incoming) > left:
        print("refused: %d reads offered, %d left today (%d of %d used). Split the slice or stop."
              % (len(incoming), left, used, DAILY_CAP))
        return 2
    recent = in_last_hour(reads, at)
    if len(recent) + len(incoming) > BURST_CAP:
        print("refused: %d reads inside the last %d minutes and %d offered; the burst cap is %d."
              % (len(recent), BURST_WINDOW_MIN, len(incoming), BURST_CAP))
        print("Spread the reads out: a daily cap in one burst is not a spread.")
        return 2

    for r in incoming:
        r["date"] = today
        r["read_at"] = at.isoformat()
        reads.append(r)
    save(doc, data_path)
    total = used + len(incoming)
    print("recorded %d read(s): %d of %d today. %d left." % (len(incoming), total, DAILY_CAP, DAILY_CAP - total))
    if total >= DAILY_CAP:
        print("cap reached: that is the whole day's allowance. Stopping here is the correct end of a day.")
    return 0


def check(doc, at):
    reads = doc["reads"]
    today = at.date().isoformat()
    used = reads_on(reads, today)
    recent = in_last_hour(reads, at)
    undated = [r for r in used if not r.get("read_at")]
    print("counted %d reads in the record across %d day(s)" % (len(reads), len({day_of(r) for r in reads})))
    print("  today %s: %d of %d" % (today, len(used), DAILY_CAP))
    print("  last %d minutes: %d of %d" % (BURST_WINDOW_MIN, len(recent), BURST_CAP))
    if undated:
        print("  %d read(s) today carry no read_at, so the burst window could not be measured for them"
              % len(undated))
    ok = True
    if len(used) > DAILY_CAP:
        print("FAIL: %d reads on %s is over the %d cap" % (len(used), today, DAILY_CAP))
        ok = False
    if len(recent) > BURST_CAP:
        print("FAIL: %d reads inside %d minutes is over the %d burst cap" % (len(recent), BURST_WINDOW_MIN, BURST_CAP))
        ok = False
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--record", metavar="FILE")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--at", help="local time 'YYYY-MM-DDTHH:MM', for a replay")
    ap.add_argument("--data", default=RECORD, help="record file, for a replay on a copy")
    a = ap.parse_args()
    at = now_minute(dt.datetime.fromisoformat(a.at) if a.at else None)
    doc = load(a.data)
    if a.record:
        return record(doc, a.record, at, a.data)
    if a.check:
        return check(doc, at)
    return plan(doc, at)


if __name__ == "__main__":
    sys.exit(main())
