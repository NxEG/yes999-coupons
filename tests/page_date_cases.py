#!/usr/bin/env python3
"""The page-date guard must pass a source date and still fail a page's own stale date.

Two directions, because this guard is the only thing between a page and a date it makes up
about itself, and on 27 Dec 2026 it stopped a deploy on three pages whose own date was
correct: the possessive `Noon&#x27;s` cut the sentence at the entity's semicolon, the read
verb fell outside the segment, and a source-read date was read as a page date. A guard that
cries wolf gets loosened by hand, so the cases that must still fail are here beside the ones
that must now pass.
"""
import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

spec = importlib.util.spec_from_file_location(
    "cpd", os.path.join(ROOT, "scripts", "check_page_dates.py"))
cpd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cpd)

PAGE = """<html><head><script type="application/ld+json">{"@type": "BlogPosting",
"dateModified": "%s", "datePublished": "%s"}</script></head><body><article>
<h1>A guide</h1>
<p>%s</p>
</article></body></html>"""

# name, dateModified, body text, violations expected (exact)
CASES = [
    # The three pages this guard blocked on 27 Dec 2026. Their own date is the header date;
    # every other date in the paragraph is when a source was read.
    ("entity does not end the sentence",
     "2026-12-20",
     "Namshi&#x27;s and Noon&#x27;s help pages were read on 18 December 2026, "
     "and Noon&#x27;s tracking page on 17 December 2026.",
     0),
    ("a source's own update date rides on the same sentence",
     "2026-12-16",
     "Sources are Noon&#x27;s Return Policy for Saudi Arabia, last updated 5 November 2026, "
     "and Namshi&#x27;s return article, both read on 16 December 2026.",
     0),
    ("a read range is a source date",
     "2026-12-19",
     "All figures below come from Namshi and Noon help pages read between 16 and 18 December 2026.",
     0),
    # The direction that must not change: a page stating a date that is not its own, with
    # nothing in the sentence saying where that date came from.
    ("an entity does not excuse a bare date",
     "2026-12-20",
     "Namshi&#x27;s table shows 20 December 2026 and the older table shows 17 December 2026.",
     1),
    ("a bare range is still a page date",
     "2026-12-19",
     "The figures sit between 16 and 18 December 2026.",
     1),
    ("the page's own header date must equal dateModified",
     "2026-12-16",
     "Last updated 5 November 2026.",
     1),
    # The sentence the guard failed on 28 Dec 2026: the source is named between the verb and
    # the date, so "read in" is the same claim as "read on". A bare date with no verb must
    # still fail - that is the case below it in this list.
    ("the source named between the verb and the date",
     "2026-12-28",
     "Read in Noon&#x27;s help pages on 10 December 2026: the terms show before you pay.",
     0),
]


def run(dm, body):
    d = tempfile.mkdtemp(prefix="cpd-y999-")
    path = os.path.join(d, "page.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(PAGE % (dm, dm, body))
    result = cpd.check_page(path, [])
    return result["violations"]


def main():
    failures = 0
    for name, dm, body, want in CASES:
        got = run(dm, body)
        ok = len(got) == want
        print("%-6s %-58s %d violation(s), wanted %d"
              % ("ok" if ok else "WRONG", name, len(got), want))
        for v in got:
            print("        %s at line %d: %s" % (v["found"], v["line"], v["context"][:100]))
        failures += 0 if ok else 1
    print("%d case(s) wrong" % failures if failures else "every case behaves")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
