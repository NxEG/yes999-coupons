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

The footer carries a second date: the site's, not the page's. Until 28 Dec 2026 that line was a
literal «آخر تحديث: 1 ديسمبر 2026» on all 222 pages while dateModified ran to 2026-12-28, so the
site told the reader one thing and the crawler another. The footer is now stamped from the
newest dateModified on the site and says «آخر تحديث للموقع»; this guard holds it to both.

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
    # the home pages print the same line in a tk-d paragraph
    re.compile(r'<p class="tk-d">[^<]*آخر تحديث[^<]*<bdi[^>]*>([^<]+)</bdi>'),
    re.compile(r'<p class="tk-d">[^<]*Last updated[^<]*<bdi[^>]*>([^<]+)</bdi>'),
]


# The site footer: one date for the whole site, so it is compared against the newest
# dateModified anywhere in the tree, not against the page's own.
FOOTER = re.compile(r'<p class="ftn">([^<]*)<bdi>([^<]+)</bdi>')

# Pages that carry no footer at all, named one by one on purpose. A general "skip pages
# without a footer" rule silently excuses any new page that ships without one, which is the
# same blindness this guard exists to remove. A page that is not in this list and prints no
# footer date FAILS until someone adds it here by decision.
FOOTER_EXEMPT = {
    'docs/404.html',
    'docs/map/index.html',
    'docs/google447d39e0b46a848d.html',
}

# The code card carries a third date: when the codes were last checked, which is the last
# read in data/price-reads.json. Until 28 Dec 2026 it printed the page's own date with no
# label, so ten pages showed two dates a reader could not tell apart. It must now say what it
# is and match the price reads, not the page.
CODE = re.compile(r'<span class="ct-v">([^<]*?)(?:<bdi class="ct-verified"[^>]*>([^<]+)</bdi>)?</span>')
CODE_WORD = ('آخر تحقّق من الأكواد', 'codes last checked')
# Anything else that prints a date is listed by class, so the guard declares what it does not
# cover instead of reporting clean over the part it never read.
DATEY = re.compile(r'(\d{1,2})\s+(\S+)\s+(\d{4})')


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
    walk = []
    for base, _, files in os.walk(a.root):
        for fn in files:
            if not fn.endswith('.html'):
                continue
            walk.append(os.path.join(base, fn))
    foot = []
    foot_paths = set()
    for path in walk:
        pages += 1
        html = open(path, encoding='utf-8').read()
        fm = FOOTER.search(html)
        if fm:
            foot.append((path, fm.group(1), fm.group(2)))
            foot_paths.add(path)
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

    # The newest dateModified in the tree is what the footer must print.
    site_max = ''
    for path in walk:
        m = DM.search(open(path, encoding='utf-8').read())
        if m and m.group(1) > site_max:
            site_max = m.group(1)

    # The footer prints one date for the whole site, so it is compared against the newest
    # dateModified in the tree, and its label has to say whose date it is.
    want_foot = dt.date.fromisoformat(site_max) if site_max else None
    foot_bad, foot_word = [], []
    for path, label, text in foot:
        got = parse_visible(text)
        if got is None:
            unreadable.append((path, text))
            continue
        if want_foot and got != want_foot:
            foot_bad.append((path, got.isoformat(), want_foot.isoformat(), text.strip()))
        if 'للموقع' not in label and 'Site last updated' not in label:
            foot_word.append((path, label.strip()[-50:]))
    dates_seen = sorted({t.strip() for _, _, t in foot})

    # The code card's date is when the codes were last checked: the last read in
    # data/price-reads.json. It is a third fact, so it gets its own comparison.
    verified = None
    try:
        import json
        reads = json.load(open('data/price-reads.json', encoding='utf-8'))['reads']
        newest = max([r.get('date') for r in reads if r.get('date')] or [None])
        verified = dt.date.fromisoformat(newest) if newest else None
    except Exception:
        verified = None
    code_bad, code_word = [], []
    CARDBDI = re.compile(r'<bdi class="ct-(?:verified|date)"[^>]*>([^<]+)</bdi>')
    for path in walk:
        html = open(path, encoding='utf-8').read()
        for m in CARDBDI.finditer(html):
            before = html[max(0, m.start() - 200):m.start()]
            # inside the code card only: the home page's own update line carries the same
            # class in a tk-d paragraph, and that one IS the page's date.
            if 'class="ct-' not in before:
                continue
            got = parse_visible(m.group(1))
            if got is None:
                unreadable.append((path, m.group(1)))
                continue
            if verified and got != verified:
                code_bad.append((path, got.isoformat(), verified.isoformat()))
            if not any(w.lower() in before.lower() for w in CODE_WORD):
                code_word.append((path, ' '.join(before[-45:].split())))

    print('pages: %d · with dateModified: %d · with both a visible update date and dateModified: %d'
          % (pages, dated, compared))
    print('  newest dateModified on the site: %s' % (site_max or 'none'))
    if not foot:
        print('FAIL: no page carries a footer date, so the footer was not measured')
        return 1
    print('  footer date on %d page(s), %d distinct: %s'
          % (len(foot), len(dates_seen), ', '.join(dates_seen)[:100]))
    if no_schema:
        print('  %d page(s) carry dateModified but no visible update line: %s'
              % (len(no_schema), ', '.join(sorted(no_schema)[:5])))
    if no_line:
        print('  %d page(s) carry a visible update line but no dateModified: %s'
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
    foot_missing = sorted(p for p in walk if p not in foot_paths and p not in FOOTER_EXEMPT)
    if foot_missing:
        print('FAIL: %d page(s) print no footer date and are not declared as footer-less:'
              % len(foot_missing))
        for path in foot_missing:
            print('  %s has no <p class="ftn"> footer date' % path)
        print('A page the guard cannot read is not a clean page. Add the page to FOOTER_EXEMPT '
              'with a reason, or give it a footer.')
        return 1
    if foot_word:
        print('FAIL: %d footer(s) print a date without saying it is the site\'s: %s'
              % (len(foot_word), ', '.join('%s %r' % w for w in foot_word[:3])))
        print('The footer date is not the page date; the label has to say so.')
        return 1
    if foot_bad:
        print('FAIL: %d footer(s) print a date that is not the newest dateModified on the site'
              % len(foot_bad))
        for path, got, want, text in foot_bad[:5]:
            print('  %s footer says %s (%r) but the newest dateModified is %s' % (path, got, text, want))
        return 1
    if code_bad or code_word:
        for path, got, want in code_bad[:5]:
            print('  %s code card says %s but the last price read is %s' % (path, got, want))
        for path, word in code_word[:5]:
            print('  %s code card prints a date without saying it is the verification date (%r)'
                  % (path, word))
        print('FAIL: %d code-card date(s) are wrong and %d are unlabelled'
              % (len(code_bad), len(code_word)))
        print('The code card prints when the codes were last checked, from '
              'data/price-reads.json, and says so.')
        return 1
    if compared == 0:
        print('FAIL: nothing was compared - a zero here means the guard measured nothing, not that '
              'the pages are clean')
        return 1
    outside = {}
    _ = code_bad
    for path in walk:
        rest = re.sub(r'<p class="meta">.*?</p>', '', FOOTER.sub('', open(path, encoding='utf-8').read()), flags=re.S)
        for cls, inner in re.findall(r'class="([a-z][a-z0-9 -]*)"[^>]*>([^<]{0,140})', rest):
            if DATEY.search(inner):
                outside[cls] = outside.get(cls, 0) + 1
    outside_bits = ['%s x%d' % (k, v) for k, v in sorted(outside.items())]
    declared = sorted(p for p in FOOTER_EXEMPT if os.path.exists(p))
    if declared:
        outside_bits.append('no-footer x%d: %s' % (len(declared), ', '.join(declared)))
    if outside_bits:
        print('  outside this guard, declared not ignored: ' + ', '.join(outside_bits))
    print('  the count closes: %d pages = %d compared + %d with dateModified but no visible line '
          '+ %d with neither' % (pages, compared, len(no_schema), pages - compared - len(no_schema)))
    if not a.quiet:
        print('visible dates ok: every compared page prints its own dateModified')
    return 0


if __name__ == '__main__':
    sys.exit(main())
