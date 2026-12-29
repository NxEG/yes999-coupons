#!/usr/bin/env python3
"""A price table older than 24 hours must not ship as if it were today's price.

The numbers on a price page are a reading, not a standing fact: on 27 Dec 2026 two Namshi
products moved inside two hours (120 -> 115 and 163 -> 154). So age is a property of the
page, and it is checked here rather than promised in a sentence.

Two ways to satisfy it, and both pass:
  - the table is fresh (read within 24 hours), or
  - the table is not shown: the page says the price has moved and points at the store page.
A stale table that is still displayed fails, and the message names the page and the two
accepted fixes.

    python3 scripts/check_price_age.py [--root .] [--now 2026-12-27T13:00] [--max-hours 24]
"""
import argparse, datetime, os, re, sys, glob

MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "أغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
AR = re.compile(r"آخر فحص للسعر:\s*(\d{1,2})\s+(\S+)\s+(\d{4})\s*—\s*(\d{1,2}):(\d{2})")
EN = re.compile(r"Price last checked:\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4}),?\s*(\d{1,2}):(\d{2})")
WITHDRAWN_AR = "افتح صفحة المتجر"
WITHDRAWN_EN = "open the store page"


ROW_AR = re.compile(r"(\d{1,2})\s+(\S+)\s+(\d{4})\s*—\s*(\d{1,2}):(\d{2})")
ROW_EN = re.compile(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4}),?\s*(\d{1,2}):(\d{2})")


def parse_stamp(html):
    """When the table was read.

    Two shapes, and both are read: one stamp for the whole table (older pages) and a read
    time inside every row (price tables from 29 Dec 2026). A per-row table is as old as its
    oldest row, because the reader reads the table as one thing and the stalest number in it
    is the one that misleads. Falling back to the rows is what keeps this guard alive now
    that the single stamp is gone: without it the page answered "no readable read time" and
    the check stopped measuring anything.
    """
    for pat in (AR, EN):
        m = pat.search(html)
        if not m:
            continue
        day, mon, year, hh, mm = m.groups()
        month = MONTHS.get(mon.strip().lower())
        if not month:
            continue
        return datetime.datetime(int(year), month, int(day), int(hh), int(mm))
    found = []
    for pat in (ROW_AR, ROW_EN):
        for m in pat.finditer(html):
            day, mon, year, hh, mm = m.groups()
            month = MONTHS.get(mon.strip().lower())
            if month:
                found.append(datetime.datetime(int(year), month, int(day), int(hh), int(mm)))
    return min(found) if found else None


def has_table(html):
    """A price table is three or more rows whose first cell is a number.

    The cells hold links, so the row is cut at </tr> and only the first cell is read.
    """
    priced = 0
    for chunk in html.split("<tr>")[1:]:
        row = chunk.split("</tr>")[0]
        first = re.search(r"<td>([^<]*)</td>", row)
        if first and re.fullmatch(r"[\d,]+(\.\d+)?", first.group(1).strip()):
            priced += 1
    return priced >= 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--now", default=None, help="ISO timestamp to judge against, for tests")
    ap.add_argument("--max-hours", type=float, default=24.0)
    a = ap.parse_args()
    now = datetime.datetime.fromisoformat(a.now) if a.now else datetime.datetime.now()

    pages = sorted(glob.glob(os.path.join(a.root, "docs", "blog", "*prices", "index.html")))
    pages += sorted(glob.glob(os.path.join(a.root, "docs", "en", "blog", "*prices", "index.html")))
    if not pages:
        print("FAIL: no price pages found to check")
        return 1
    bad, ok = [], 0
    for f in pages:
        html = open(f, encoding="utf-8").read()
        shown = has_table(html)
        if not shown:
            if WITHDRAWN_AR in html or WITHDRAWN_EN in html:
                ok += 1
                continue
            bad.append((f, "no price table and no line saying the price has moved: a reader "
                           "gets neither the numbers nor the reason"))
            continue
        stamp = parse_stamp(html)
        if stamp is None:
            bad.append((f, "shows a price table with no readable read time"))
            continue
        age = (now - stamp).total_seconds() / 3600.0
        if age > a.max_hours:
            bad.append((f, "price table read %.1f hours ago is still shown (limit %g)"
                           % (age, a.max_hours)))
        else:
            ok += 1
    if bad:
        print("FAIL: %d price page(s) would ship a price a reader cannot trust" % len(bad))
        for f, why in bad:
            print("  %s: %s" % (os.path.relpath(f, a.root), why))
        print("  Two accepted fixes: re-read the prices and stamp them, or withdraw the table "
              "and say the price has moved so the reader opens the store page.")
        return 1
    print("price age ok: %d page(s) fresh or withdrawn" % ok)
    return 0


if __name__ == "__main__":
    sys.exit(main())
