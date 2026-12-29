"""How old a price row may be before it stops being publishable.

The numbers on a price page are a reading, not a standing fact: on 27 Dec 2026 two Namshi
products moved inside two hours (120 -> 115 and 163 -> 154). Age is a property of each row,
and every row states its own read time, so the rule is applied per row:

  up to 48 hours   nothing to say; the row prints its read time
  past 48 hours    the row must carry the warning, and the warning must name that row's date:
                   «آخر تحديث للسعر: <date> — السعر ممكن يكون اتغيّر»
  past 7 days      the page must not publish a table at all; it becomes a store-link page
  no read time     the old 24 hour rule, which is the only case it still governs

Why the change (29 Dec 2026): a 24 hour limit across 48 products and a 15-read cap meant four
days for one full pass, so no page could ever publish. Per-row read times make the page's age
visible to the reader, and a visible age is what the limit was standing in for.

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


ROW_DATE_AR = re.compile(r"(\d{1,2})\s+(\S+)\s+(\d{4})\s*—\s*(\d{1,2}):(\d{2})")
ROW_DATE_EN = re.compile(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4}),?\s*(\d{1,2}):(\d{2})")
WARN_AR = "السعر ممكن يكون اتغيّر"
WARN_EN = "the price may have changed"


def _when(text):
    for pat in (ROW_DATE_AR, ROW_DATE_EN):
        m = pat.search(text)
        if not m:
            continue
        day, mon, year, hh, mm = m.groups()
        month = MONTHS.get(mon.strip().lower())
        if month:
            return datetime.datetime(int(year), month, int(day), int(hh), int(mm))
    return None


def price_rows(html):
    """(price, read time or None, the row's cells) for every row that shows a price."""
    out = []
    for chunk in html.split("<tr>")[1:]:
        row = chunk.split("</tr>")[0]
        cells = re.findall(r"<td>(.*?)</td>", row, re.S)
        if not cells:
            continue
        first = re.sub(r"<[^>]+>", "", cells[0]).strip()
        if not re.fullmatch(r"[\d,]+(\.\d+)?", first):
            continue
        when = None
        for c in cells[1:]:
            when = when or _when(re.sub(r"<[^>]+>", "", c))
        out.append((first, when, row))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--now", default=None, help="ISO timestamp to judge against, for tests")
    ap.add_argument("--max-hours", type=float, default=24.0,
                    help="limit for a row that prints no read time")
    a = ap.parse_args()
    now = datetime.datetime.fromisoformat(a.now) if a.now else datetime.datetime.now()

    pages = sorted(glob.glob(os.path.join(a.root, "docs", "blog", "*prices", "index.html")))
    pages += sorted(glob.glob(os.path.join(a.root, "docs", "en", "blog", "*prices", "index.html")))
    if not pages:
        print("FAIL: no price pages found to check")
        return 1
    bad, ok, warned = [], 0, 0
    for f in pages:
        html = open(f, encoding="utf-8").read()
        rows = price_rows(html)
        if len(rows) < 3:
            if WITHDRAWN_AR in html or WITHDRAWN_EN in html:
                ok += 1
                continue
            bad.append((f, "no price table and no line saying the price has moved: a reader "
                           "gets neither the numbers nor the reason"))
            continue
        stamp = parse_stamp(html)
        for price, when, row in rows:
            if when is None:
                if stamp is None:
                    bad.append((f, "row with price %s prints no read time and the page carries no "
                                   "stamp" % price))
                    continue
                age = (now - stamp).total_seconds() / 3600.0
                if age > a.max_hours:
                    bad.append((f, "row with price %s prints no read time and the page was read "
                                   "%.1f hours ago (limit %g)" % (price, age, a.max_hours)))
                continue
            age = (now - when).total_seconds() / 3600.0
            if age > 24 * 7:
                bad.append((f, "row with price %s was last read %d days ago; past 7 days the table "
                               "must not publish and the page becomes a store link" % (price, age // 24)))
            elif age > 48:
                if WARN_AR not in row and WARN_EN not in row:
                    bad.append((f, "row with price %s is %.1f hours old and carries no warning "
                                   "that the price may have changed" % (price, age)))
                else:
                    warned += 1
        ok += 1
    if bad:
        print("FAIL: %d price row(s) a reader cannot trust" % len(bad))
        for f, why in bad:
            print("  %s: %s" % (os.path.relpath(f, a.root), why))
        print("  Accepted fixes: re-read the row, show the warning that the price may have "
              "changed, or withdraw the table and point at the store page.")
        return 1
    print("price age ok: %d page(s), %d row(s) over 48h and carrying the warning" % (ok, warned))
    return 0


if __name__ == "__main__":
    sys.exit(main())
