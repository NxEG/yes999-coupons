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
DEFERRALS = os.path.join(ROOT, "data", "price-deferrals.json")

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


def load_deferrals(path=DEFERRALS):
    if not os.path.exists(path):
        return {"rule": "a row read today, or named here with the day it will be read",
                "deferred": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_deferrals(doc, path=DEFERRALS):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")


def plan(doc, at, deferrals_path=DEFERRALS):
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
    # Rows named as deferred for today come first, then the oldest rows fill the rest of the
    # allowance. The whole-article rule is gone: what matters is that no row goes unaccounted,
    # and a row named for today that is not read today is exactly that. On 30 Dec 2026 nine rows
    # of the 29 Dec round are named for today and fifteen reads cannot also take two whole
    # eight-row articles - so the named rows are the slice, not the leftovers of it.
    due_named = {d["url"] for d in load_deferrals(deferrals_path).get("deferred", [])
                 if d.get("read_on") and d["read_on"] <= at.date().isoformat()}
    rows = sorted((stamp, article, url) for url, (stamp, article, _p) in due.items())
    print("  %d row(s) named as deferred for today or earlier" % len(due_named & {u for _, _, u in rows}))
    print("  read these next, named rows first, then oldest first:")
    chosen, taken = [], 0
    for stamp, article, url in rows:
        if taken >= left:
            break
        if url in due_named:
            chosen.append((article, stamp, url))
            taken += 1
    for stamp, article, url in rows:
        if taken >= left:
            break
        if url in due_named:
            continue
        chosen.append((article, stamp, url))
        taken += 1
    for article, stamp, url in sorted(chosen):
        print("    %-28s %s  %s" % (article, stamp[:16], url))
    by_article = {}
    for stamp, article, url in rows:
        by_article.setdefault(article, []).append(url)
    touched = {a for a, _st, _u in chosen}
    deferred_rows = [(a, u) for a in sorted(touched) for u in by_article[a]
                     if u not in {u2 for _, _, u2 in chosen}]
    untouched = sorted((a, len(v)) for a, v in by_article.items() if a not in touched)
    if deferred_rows:
        print("  named as deferred to %s, %d row(s) - the allowance ran out:"
              % ((at + dt.timedelta(days=1)).date().isoformat(), len(deferred_rows)))
        for article, url in deferred_rows:
            print("    %-28s %s" % (article, url))
    if untouched:
        print("  not due today, so not deferred - nothing of them was read:")
        for article, n in untouched:
            print("    %-28s %d row(s)" % (article, n))
    # Days to full coverage, filling each day the way the plan fills it: whole articles, then
    # the oldest rows of one more. 48 pages at 15 a day was called four days when a day could
    # carry one 8-row article and stop at eight; this counts the fill.
    sizes = sorted((len(v) for v in by_article.values()), reverse=True)
    days, room = 0, 0
    for n in sizes:
        need = n
        while need > 0:
            if room == 0:
                days += 1
                room = DAILY_CAP
            take = min(room, need)
            room -= take
            need -= take
    print("  at %d a day, filling each day, full coverage of %d pages takes %d day(s)"
          % (DAILY_CAP, len(last), days))
    print("  burst rule: at most %d reads inside %d minutes, and %d is the whole day"
          % (BURST_CAP, BURST_WINDOW_MIN, DAILY_CAP))
    return 0


def record(doc, path, at, data_path=RECORD, deferrals_path=DEFERRALS):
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

    # Name what this round did not reach. A row is either read today or it is written down here
    # with the day it will be read and why it waited, so no row goes quiet - which is the real
    # fault that made the plan take whole articles this afternoon. A row already deferred once
    # and deferred again is counted: two deferrals in a row is the guard's failure, not a note.
    last = last_read_by_url(reads)
    # Everything read today, not only this batch. Three records in one day on 30 Dec 2026 turned
    # rows read in the first batch back into deferrals in the third, because the cleanup looked at
    # the batch in hand instead of the day.
    read_today = {r["url"] for r in reads if day_of(r) == today}
    articles_today = {r.get("article") for r in incoming}
    deferred = load_deferrals(deferrals_path)
    entries = [d for d in deferred.get("deferred", []) if d["url"] not in read_today]
    tomorrow = (at + dt.timedelta(days=1)).date().isoformat()
    added = []
    for url, (stamp, article, price) in last.items():
        if article not in articles_today or url in read_today:
            continue
        if price is None or str(price).strip() in ("—", ""):
            continue  # a row with no price rests a week by design, not deferred
        prev = [d for d in entries if d["url"] == url]
        # `times` counts days deferred, not record calls: the same day deferred twice is one day.
        if prev and prev[0].get("deferred_on") != today:
            times = prev[0].get("times", 1) + 1
        elif prev:
            times = prev[0].get("times", 1)
        else:
            times = 1
        entries = [d for d in entries if d["url"] != url]
        entries.append({"url": url, "article": article, "deferred_on": today,
                        "read_on": tomorrow, "times": times,
                        "reason": "the day's allowance ran out before this row"})
        added.append((article, url, times))
    deferred["deferred"] = entries
    save_deferrals(deferred, deferrals_path)
    if added:
        print("named %d row(s) as deferred to %s:" % (len(added), tomorrow))
        for article, url, times in added:
            print("  %-28s %s%s" % (article, url,
                                    "" if times == 1 else "  (deferred %d times in a row)" % times))
    if total >= DAILY_CAP:
        print("cap reached: that is the whole day's allowance. Stopping here is the correct end of a day.")
    return 0


def block(site, config, behaviour, at, deferrals_path=DEFERRALS):
    """Record that a shop refused the page, on the rows it refused.

    A deferral says "we did not reach this row". This says why, with evidence, and it is a
    different kind of record: on 30 Dec 2026 noon.com served an empty JS shell on one config and
    Access Denied on another, and the rows it refused must not look like rows we skipped by choice.
    The evidence is written where the guard reads it, so the next day's failure can name the site,
    the config and what the page did instead of saying "deferred twice".
    """
    deferred = load_deferrals(deferrals_path)
    touched = []
    for d in deferred.get("deferred", []):
        if site in d.get("url", ""):
            d["type"] = "external_block"
            d["evidence"] = {"site": site, "config": config, "behaviour": behaviour,
                             "at": at.isoformat()}
            d["block_days"] = d.get("block_days", 0) + 1
            touched.append(d["url"])
    save_deferrals(deferred, deferrals_path)
    print("recorded an external block on %s: %d deferred row(s) now carry the evidence" % (site, len(touched)))
    for u in touched:
        print("  " + u)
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
    ap.add_argument("--block", metavar="SITE", help="record that a shop refused the page")
    ap.add_argument("--config", default="", help="the browser config that was refused")
    ap.add_argument("--behaviour", default="", help="what the page did, in words")
    ap.add_argument("--at", help="local time 'YYYY-MM-DDTHH:MM', for a replay")
    ap.add_argument("--data", default=RECORD, help="record file, for a replay on a copy")
    ap.add_argument("--deferrals", default=DEFERRALS, help="the deferral list this plan writes")
    a = ap.parse_args()
    at = now_minute(dt.datetime.fromisoformat(a.at) if a.at else None)
    doc = load(a.data)
    if a.record:
        return record(doc, a.record, at, a.data, a.deferrals)
    if a.block:
        return block(a.block, a.config, a.behaviour, at, a.deferrals)
    if a.check:
        return check(doc, at)
    return plan(doc, at)


if __name__ == "__main__":
    sys.exit(main())
