#!/usr/bin/env python3
"""One definition of "the page's own content", held to both directions of the rule.

On 27 Dec 2026 the code card lost a duplicated date. check_mod.py called that "no change"
(it strips dates before hashing) and check_sitemaps.py called it "body changed" (it compared
markup), so the same commit could not pass both guards. They now import one function.

  * a date moving, the related cards changing, or JSON-LD being added is NOT the page changing;
  * a word of the article changing IS the page changing.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from content import content_hash  # noqa: E402
from content import price_cell, price_value, same_price  # noqa: E402

PAGE = """<html><head></head><body><main><article>
<h1>عنوان المقال</h1>
<p class="meta">عروض نون · آخر تحديث <bdi>27 ديسمبر 2026</bdi></p>
<p>النص الأصلي للمقال، وهو ما يقرأه الزائر.</p>
<div class="codecard"><span class="cc-d">آخر تحديث: <bdi>27 ديسمبر 2026</bdi></span></div>
<h2>مقالات ذات صلة</h2><div class="pcg"><a href="/x/">مقال آخر</a></div>
</article></main></body></html>"""

cases = []


def case(name, want_change):
    def deco(fn):
        cases.append((name, want_change, fn))
        return fn
    return deco


@case("the date moves", False)
def _(html):
    return html.replace("27 ديسمبر 2026", "28 ديسمبر 2026")


@case("a duplicated date is removed from the card", False)
def _(html):
    return html.replace('<div class="codecard"><span class="cc-d">آخر تحديث: <bdi>27 ديسمبر 2026</bdi></span></div>',
                        '<div class="codecard"></div>')


@case("a related card is added", False)
def _(html):
    return html.replace('<a href="/x/">مقال آخر</a>', '<a href="/x/">مقال آخر</a><a href="/y/">ثالث</a>')


@case("JSON-LD is added", False)
def _(html):
    return html.replace("</head>", '<script type="application/ld+json">{"a":1}</script></head>')


@case("a word of the article changes", True)
def _(html):
    return html.replace("النص الأصلي للمقال", "النص المعدّل للمقال")


@case("a paragraph is added", True)
def _(html):
    return html.replace("</article>", "<p>فقرة جديدة.</p></article>")


def main():
    base = content_hash(PAGE)
    ok = True
    for name, want_change, fn in cases:
        got = content_hash(fn(PAGE)) != base
        good = got == want_change
        ok = ok and good
        print("%-4s %-45s %s" % ("ok" if good else "FAIL", name,
                                 "changed" if got else "no change"))
    # One definition of "the same price" for the two guards that compare a table cell with
    # the record. On 27 Dec 2026 they disagreed on ten rows over a trailing .00 and the
    # deploy stopped for a number that had not moved.
    price_cases = [
        ("1,369 states the record's 1369.00", "1,369", "1369.00", True),
        ("61 states the record's 61.00", "61", "61.00", True),
        ("132.21 states the record's 132.21", "132.21", "132.21", True),
        ("61 does not state 65.00", "61", "65.00", False),
        ("1,369 does not state 1,396", "1,369", "1396.00", False),
    ]
    for name, cell, record, want in price_cases:
        good = same_price(cell, record) == want
        ok = ok and good
        print("%-4s %-45s %s" % ("ok" if good else "FAIL", name,
                                 "same" if want else "different"))
    shape_cases = [
        ("a whole value in a comma column keeps the comma", "1369.00", "1,369", "1,369"),
        ("a whole value in a plain column loses .00", "61.00", "61", "61"),
        ("a decimal value keeps its decimals", "684.53", "684.53", "684.53"),
        ("a new decimal in a comma column gets two", "132.2", "1,369", "132.20"),
    ]
    for name, record, like, want in shape_cases:
        got = price_cell(record, like)
        good = got == want
        ok = ok and good
        print("%-4s %-45s %s" % ("ok" if good else "FAIL", name, got))
    for script in ("check_mod.py", "check_sitemaps.py"):
        src = open(os.path.join(ROOT, "scripts", script), encoding="utf-8").read()
        if re.search(r"^def (visible_text|content_hash|_drop_related)\(", src, re.M):
            print("FAIL %s defines its own extractor instead of importing it" % script)
            ok = False
        elif "from content import" not in src:
            print("FAIL %s does not import the shared definition" % script)
            ok = False
        else:
            print("ok   %s imports the shared definition" % script)
    print("every case behaves" if ok else "the shared definition does not hold")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
