#!/usr/bin/env python3
"""One definition of a page's own content, shared by every guard that asks "did it change?".

On 27 Dec 2026 check_mod.py and check_sitemaps.py answered the same question with two different
definitions: removing a duplicated date from the code card read as "no change" to one and
"body changed" to the other, so one commit could not pass both. Two definitions of the same
word in one repo is the defect; this module is the only one.

What counts as content: the text inside <main>, with scripts and styles removed, the
related-article cards removed (they show OTHER pages), and dates removed (a date moving is not
the page moving). What does not count: JSON-LD, markup, whitespace.
"""
import hashlib
import re


DATE_IN_TEXT = [
    re.compile(r"آخر تحديث\s*:?\s*\d{1,2}\s+\S+\s+20\d\d"),
    re.compile(r"آخر تحديث\s*:?\s*20\d\d-\d\d-\d\d"),
    re.compile(r"last updated\s*:?\s*\d{1,2}\s+\w+\s+20\d\d", re.I),
    re.compile(r"last updated\s*:?\s*20\d\d-\d\d-\d\d", re.I),
    re.compile(r"\b20\d\d-\d\d-\d\d\b"),
    # day-first slashed dates, Latin and Arabic-Indic digits. No page prints this shape
    # today (checked across docs/ on 26 Dec 2026: zero files), so adding the pattern changes
    # no hash and leaves the baseline untouched. It is here so that the first page that does
    # print it cannot move its own hash every day: qannas-books shipped that exact bug on
    # 26 Dec 2026 and stamped 9,220 pages in one run.
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"),
    re.compile(r"[\u0660-\u0669]{1,2}/[\u0660-\u0669]{1,2}/[\u0660-\u0669]{4}"),
]


RELATED_HEAD = re.compile(r"<h2[^>]*>\s*(?:مقالات ذات صلة|Related guides)\s*</h2>", re.I)


def _drop_related(body):
    """Remove the related-articles block: it shows OTHER articles, not this page.

    A page's own record did not change when a neighbour article was published, but its
    related cards did, and on 26 Dec 2026 qannas-books stamped 9,220 pages in one run for
    exactly that reason: the hash was taken over the page, and a new book changes the
    shelves on thousands of other books. The block starts at its <h2> and runs to the end
    of the <div class="pcg"> that follows it; that div is matched by depth, not by the
    first </div>, because the cards inside it are divs too.
    """
    m = RELATED_HEAD.search(body)
    if not m:
        return body
    head = body[:m.start()]
    rest = body[m.start():]
    open_div = rest.find('<div class="pcg"')
    if open_div < 0:
        # The English shelf is a <ul> of links, not the Arabic .pcg grid, so it never matched
        # and stayed inside the hash: publishing one new English article looked like a text
        # change on every English neighbour. Same defect the sitemap guard had.
        ul = rest.find("<ul")
        if ul < 0:
            return head
        end = rest.find("</ul>", ul)
        return head + (rest[end + 5:] if end >= 0 else "")
    depth = 0
    i = open_div
    while i < len(rest):
        nxt_open = rest.find('<div', i)
        nxt_close = rest.find('</div>', i)
        if nxt_close < 0:
            break
        if 0 <= nxt_open < nxt_close:
            depth += 1
            i = nxt_open + 4
            continue
        depth -= 1
        i = nxt_close + 6
        if depth == 0:
            return head + rest[i:]
    return head


def visible_text(html):
    m = re.search(r"<main[^>]*>(.*?)</main>", html, re.S)
    body = m.group(1) if m else re.search(r"<body[^>]*>(.*?)</body>", html, re.S)
    body = body.group(1) if hasattr(body, "group") else (body or html)
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.S)
    body = _drop_related(body)
    text = re.sub(r"<[^>]+>", " ", body)
    for pat in DATE_IN_TEXT:
        text = pat.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def content_text(html):
    return visible_text(html)


def content_hash(html):
    return hashlib.sha256(content_text(html).encode("utf-8")).hexdigest()
