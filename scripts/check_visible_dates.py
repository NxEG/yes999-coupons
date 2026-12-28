#!/usr/bin/env python3
"""A page may not print one date and tell Google another.

On 28 Dec 2026 six pages printed «آخر تحديث 1 ديسمبر 2026» in the body while their JSON-LD
said dateModified 2026-12-24 (three Arabic articles) or 2026-12-10 (three English pages). The
cause was one thing, not six: the visible date was a literal inside the body, while
dateModified came from data/page_dates.json or the article's `mod`. Two sources for one fact,
so the sixth page would have been born wrong the next time someone wrote a body.

The fix is in build.py: the visible line is stamped from the same field that fills
dateModified. This guard holds the built pages to it - it reads what the reader sees and what
the crawler is told, and fails when they disagree.

Pages with no dateModified, or with no visible update line, are counted and reported rather
than passed silently: a page the guard could not read is not a clean page.

    python3 scripts/check_visible_dates.py [--root docs] [--quiet]
"""
import argparse
import datetime as dt
import os
import re
import sys

MONTHS = {
    'يناير': 1, 'فبراير': 2, 'مارس': 3, 'أبريل': 4, 'مايو': 5, 'يونيو': 6, 'يوليو': 7,
    'أغسطس': 8, 'سبتمبر': 9, 'أكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12,
    'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5, 'june': 6, 'july': 7,
    'august': 8, 'september': 9, 'october': 10, 'november': 11, 'december': 12,
}
DM = re.compile(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})')
# Only the page's own meta line counts. The code card carries its own "last updated" - that
# date belongs to the discount code, not to the page - so a guard that reads every
# "last updated" on the page reports 179 pages and buries the six real ones.
VISIBLE = [
    re.compile(r'<p class="meta">[^<]*آخر تحديث[^<]*<bdi>([^<]+)</bdi>'),
    re.compile(r'<p class="meta">[^<]*Last updated[^<]*<bdi>([^<]+)</bdi>'),
]


def parse_visible(text):
    text = text.strip()
    m = re.fullmatch(r'(\d{1,2})\s+(\S+)\s+(\d{4})', text)
    if not m:
        return None
    day, mon, year = m.groups()
    month = MONTHS.get(mon.lower())
    if not month:
        return None
    return dt.date(int(year), month, int(day))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='docs')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()

    pages = dated = compared = 0
    no_line, no_schema, unreadable = [], [], []
    bad = []
    for base, _, files in os.walk(a.root):
        for fn in files:
            if not fn.endswith('.html'):
                continue
            path = os.path.join(base, fn)
            pages += 1
            html = open(path, encoding='utf-8').read()
            m = DM.search(html)
            seen = []
            for pat in VISIBLE:
                seen += pat.findall(html)
            if not m:
                if seen:
                    no_line.append(path)
                continue
            dated += 1
            if not seen:
                no_schema.append(path)
                continue
            want = dt.date.fromisoformat(m.group(1))
            parsed = 0
            for text in seen:
                got = parse_visible(text)
                if got is None:
                    unreadable.append((path, text))
                    continue
                parsed += 1
                if got != want:
                    bad.append((path, got.isoformat(), want.isoformat(), text.strip()))
            if parsed:
                compared += 1

    print('pages: %d · with dateModified: %d · with both a visible update date and dateModified: %d'
          % (pages, dated, compared))
    if no_schema:
        print('  %d page(s) carry a visible update line but no dateModified: %s'
              % (len(no_schema), ', '.join(sorted(no_schema)[:5])))
    if no_line:
        print('  %d page(s) carry dateModified but no visible update line: %s'
              % (len(no_line), ', '.join(sorted(no_line)[:5])))
    if unreadable:
        print('  %d visible date(s) could not be parsed: %s'
              % (len(unreadable), ', '.join('%s %r' % u for u in unreadable[:3])))
    if bad:
        print('FAIL: %d page(s) print a date that is not their dateModified' % len(bad))
        for path, got, want, text in bad:
            print('  %s prints %s (%r) but dateModified is %s' % (path, got, text, want))
        print('The visible line is stamped in build.py from the same field; a literal date in a '
              'body is the bug.')
        return 1
    if compared == 0:
        print('FAIL: nothing was compared - a zero here means the guard measured nothing, not that '
              'the pages are clean')
        return 1
    if not a.quiet:
        print('visible dates ok: every compared page prints its own dateModified')
    return 0


if __name__ == '__main__':
    sys.exit(main())
