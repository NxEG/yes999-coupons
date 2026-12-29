#!/usr/bin/env python3
"""The visible-date guard must fail a page that prints the wrong date, and pass a right one.

On 28 Dec 2026 six pages printed «آخر تحديث 1 ديسمبر 2026» while their JSON-LD said 24 or 10
December: the visible line was a literal in the body, dateModified came from the record. The
fix stamps the line from the field; this holds it. Both directions are here, because a guard
that only ever passes is a comment.

The code card's own "last updated" belongs to the discount code, not to the page, so it must
not be read as the page's date - that mistake flagged 179 pages instead of six.

Run: python3 tests/visible_date_cases.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GUARD = os.path.join(ROOT, "scripts", "check_visible_dates.py")

PAGE = """<html><head><script type="application/ld+json">{"@type": "BlogPosting",
"dateModified": "%(mod)s"}</script></head><body><article>
<p class="meta">مقارنات وأدلة · آخر تحديث <bdi>%(meta)s</bdi></p>
<div class="codecard"><span class="cc-d">آخر تحديث: <bdi>1 ديسمبر 2026</bdi></span></div>%(card)s
</article><footer class="ft"><p class="ftn">قد نحصل على عمولة. %(label)s: <bdi>%(foot)s</bdi></p></footer></body></html>"""


# The code card's own date: when the codes were last checked, from data/price-reads.json.
# It is read from the record, not typed: the fixtures said 27 December and went stale the
# moment a read landed on the 28th, failing three cases that were describing a real page.
import json as _json, os as _os
_AR_M = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس',
         'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
_root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_reads = _json.load(open(_os.path.join(_root, 'data', 'price-reads.json'), encoding='utf-8'))['reads']
_d = max(r['date'] for r in _reads if r.get('date'))
_y, _m, _dd = (int(x) for x in _d.split('-'))
CARD_DATE = '%d %s %d' % (_dd, _AR_M[_m - 1], _y)
CARD_OK = ('<div class="codetoday"><span class="ct-v">آخر تحقّق من الأكواد: '
           '<bdi class="ct-verified" data-ct-verified>%s</bdi></span></div>' % CARD_DATE)
CARD_WRONG = ('<div class="codetoday"><span class="ct-v">آخر تحقّق من الأكواد: '
              '<bdi class="ct-verified" data-ct-verified>20 ديسمبر 2026</bdi></span></div>')
CARD_UNLABELLED = ('<div class="codetoday"><span class="ct-d">الصقه في السلة · '
                   '<bdi class="ct-date" data-ct-date>%s</bdi></span></div>' % CARD_DATE)


def page(mod, meta, foot=None, label="آخر تحديث للموقع", card=CARD_OK):
    return PAGE % {"mod": mod, "meta": meta, "foot": foot or meta, "label": label, "card": card}


def run(pages):
    d = tempfile.mkdtemp()
    for name, html in pages:
        p = os.path.join(d, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(html)
    r = subprocess.run([sys.executable, GUARD, "--root", d], capture_output=True, text=True)
    return r.returncode, r.stdout


CASES = [
    ("the page prints its own dateModified", [
        ("a/index.html", page("2026-12-24", "24 ديسمبر 2026"))], 0),
    ("the page prints an older date", [
        ("a/index.html", page("2026-12-24", "1 ديسمبر 2026"))], 1),
    ("the code card's date is not the page's date", [
        ("a/index.html", page("2026-12-10", "10 ديسمبر 2026"))], 0),
    ("nothing to compare is a failure, not a pass", [
        ("a/index.html", "<html><body><p>no dates at all</p></body></html>")], 1),
    # The footer prints the site's date, not the page's: an older page under a newer site
    # date is correct, which is the whole point of the wording.
    ("an older page under a newer site date in the footer", [
        ("a/index.html", page("2026-12-28", "28 ديسمبر 2026")),
        ("b/index.html", page("2026-12-10", "10 ديسمبر 2026", foot="28 ديسمبر 2026"))], 0),
    # The bug of 28 Dec 2026: a literal footer date on every page while the site moved on.
    ("a footer date that is not the newest dateModified on the site", [
        ("a/index.html", page("2026-12-28", "28 ديسمبر 2026")),
        ("b/index.html", page("2026-12-10", "10 ديسمبر 2026", foot="1 ديسمبر 2026"))], 1),
    ("a footer date with no word saying it is the site's", [
        ("a/index.html", page("2026-12-24", "24 ديسمبر 2026", label="آخر تحديث"))], 1),
    # The third date: the code card says when the codes were last checked, and that value
    # comes from the price reads, not from the page.
    ("the code card prints the last price read and says what it is", [
        ("a/index.html", page("2026-12-24", "24 ديسمبر 2026"))], 0),
    ("the code card prints a date that is not the last price read", [
        ("a/index.html", page("2026-12-24", "24 ديسمبر 2026", card=CARD_WRONG))], 1),
    ("the code card prints a date with no label saying what it is", [
        ("a/index.html", page("2026-12-24", "24 ديسمبر 2026", card=CARD_UNLABELLED))], 1),
]

failures = 0
for name, pages, want in CASES:
    code, out = run(pages)
    ok = code == want
    print(("PASS  " if ok else "FAIL  ") + name + " (exit %d, wanted %d)" % (code, want))
    if not ok:
        failures += 1
        print("      " + out.replace("\n", "\n      "))

print("%d case(s), %d failure(s)" % (len(CASES), failures))
sys.exit(1 if failures else 0)
