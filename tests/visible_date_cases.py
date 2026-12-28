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
"dateModified": "%s"}</script></head><body><article>
<p class="meta">مقارنات وأدلة · آخر تحديث <bdi>%s</bdi></p>
<div class="codecard"><span class="cc-d">آخر تحديث: <bdi>1 ديسمبر 2026</bdi></span></div>
</article></body></html>"""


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
        ("a/index.html", PAGE % ("2026-12-24", "24 ديسمبر 2026"))], 0),
    ("the page prints an older date", [
        ("a/index.html", PAGE % ("2026-12-24", "1 ديسمبر 2026"))], 1),
    ("the code card's date is not the page's date", [
        ("a/index.html", PAGE % ("2026-12-10", "10 ديسمبر 2026"))], 0),
    ("nothing to compare is a failure, not a pass", [
        ("a/index.html", "<html><body><p>no dates at all</p></body></html>")], 1),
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
