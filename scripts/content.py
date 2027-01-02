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
    # The date may sit inside a <bdi> tag: the home page and the hubs print
    # «آخر تحديث: <bdi class="ct-date">29 ديسمبر 2026</bdi>», and without this the tag
    # split the label from the date, so the hash moved every day the widget's date moved
    # and the page's dateModified followed it with no content change behind it
    # (found on 29 Dec 2026: the home page's date moved 28 -> 29 with nothing else on it).
    re.compile(r"آخر تحديث\s*:?\s*(?:<bdi[^>]*>)?\s*\d{1,2}\s+\S+\s+20\d\d"),
    re.compile(r"آخر تحديث\s*:?\s*(?:<bdi[^>]*>)?\s*20\d\d-\d\d-\d\d"),
    re.compile(r"last updated\s*:?\s*(?:<bdi[^>]*>)?\s*\d{1,2}\s+\w+\s+20\d\d", re.I),
    re.compile(r"last updated\s*:?\s*(?:<bdi[^>]*>)?\s*20\d\d-\d\d-\d\d", re.I),
    re.compile(r"\b20\d\d-\d\d-\d\d\b"),
    # day-first slashed dates, Latin and Arabic-Indic digits. No page prints this shape
    # today (checked across docs/ on 26 Dec 2026: zero files), so adding the pattern changes
    # no hash and leaves the baseline untouched. It is here so that the first page that does
    # print it cannot move its own hash every day: qannas-books shipped that exact bug on
    # 26 Dec 2026 and stamped 9,220 pages in one run.
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"),
    re.compile(r"[\u0660-\u0669]{1,2}/[\u0660-\u0669]{1,2}/[\u0660-\u0669]{4}"),
    # The code card's verification date, both languages, and any date inside a <bdi>: the
    # source-side hash runs on HTML, where «آخر تحقّق من الأكواد: <bdi>27 ديسمبر 2026</bdi>»
    # is split by a tag, so a label pattern alone cannot see the date.
    re.compile(r"آخر تحقّق من الأكواد\s*:?\s*(?:<bdi[^>]*>)?\s*\d{1,2}\s+\S+\s+20\d\d"),
    re.compile(r"codes last checked\s*:?\s*(?:<bdi[^>]*>)?\s*\d{1,2}\s+\w+\s+20\d\d", re.I),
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


# The "code today" widget prints a date beside the code. It carries no label, so the date
# patterns below never saw it, and moving it read as a content change: on 28 Dec 2026 fixing
# the widget to print the page's date instead of the build day made check_sitemaps report
# "body changed but dateModified stayed" on ten pages. It is a date, so it leaves the text
# before anything else looks at it.
CODE_DATE = re.compile(r'<bdi class="ct-date"[^>]*>[^<]*</bdi>')

# The 48-hour age warning in a price row ("السعر ممكن يكون اتغيّر") is computed from the clock,
# not written by anyone: on 1 Jan 2027 the rows read on 30 December crossed the threshold at
# 10:57 and four pages changed their bytes with no edit behind them, which check_sitemaps read
# as "body changed but dateModified stayed". The warning tells the reader when the price was
# last checked, which the row's own date already says; it is not part of what the page claims.
# The review gate's claim hash never included it, so one definition of the page's content is
# what moves here.
AGE_WARNING = re.compile(r"\s*—\s*(?:السعر ممكن يكون اتغيّر|the price may have changed)")


# The title and the meta description are what a search result shows, so they are part of what
# the page claims, not chrome. Until 2 Jan 2027 this hash read only the visible body, so a
# corrected description was a change the freshness guard could not see: the page's date moved
# (build.py stamps from title + description + body) and check_sitemaps called it "date moved,
# body did not". That made a correct meta fix impossible to publish, which is worse than a
# guard with no opinion.
HEAD_META = re.compile(r'<title[^>]*>(.*?)</title>|<meta\s+name="description"\s+content="([^"]*)"', re.S | re.I)


def head_text(html):
    parts = []
    for m in HEAD_META.finditer(html):
        parts.append(m.group(1) or m.group(2) or "")
    return " ".join(parts)


def visible_text(html):
    m = re.search(r"<main[^>]*>(.*?)</main>", html, re.S)
    body = m.group(1) if m else re.search(r"<body[^>]*>(.*?)</body>", html, re.S)
    body = body.group(1) if hasattr(body, "group") else (body or html)
    body = CODE_DATE.sub(" ", body)
    body = AGE_WARNING.sub(" ", body)
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.S)
    body = _drop_related(body)
    text = re.sub(r"<[^>]+>", " ", body)
    for pat in DATE_IN_TEXT:
        text = pat.sub(" ", text)
    return re.sub(r"\s+", " ", head_text(html) + " " + text).strip()


def content_text(html):
    return visible_text(html)


def content_hash(html):
    return hashlib.sha256(content_text(html).encode("utf-8")).hexdigest()


def price_value(text):
    """The number a price cell states, or None.

    A table writes `1,369` where the record writes `1369.00`, and both state one price. On
    27 Dec 2026 apply_prices.py compared those two strings, reported ten rows that disagreed
    with the record, and blocked a deploy over a trailing `.00` - while
    check_prices_match_records.py compared the values on the same rows and found nothing.
    Two guards answering the same question with two definitions is the defect this module
    exists for.
    """
    s = re.sub(r"[^0-9.]", "", text or "")
    if not s or s.count(".") > 1:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def same_price(a, b):
    """Do these two cells state the same price? Formatting is not a price difference."""
    va, vb = price_value(a), price_value(b)
    return va is not None and vb is not None and va == vb


def price_cell(record_price, like):
    """Write the record's price in the shape the cell already uses.

    Whole values lose the trailing zeros and keep the thousands separator the column has,
    so applying a fresh read never changes how the table reads, only the number.
    """
    v = price_value(record_price)
    if v is None:
        return record_price
    comma = "," in (like or "")
    whole = v == int(v)
    if comma:
        return "{:,.0f}".format(v) if whole else "{:,.2f}".format(v)
    return "%d" % int(v) if whole else "%.2f" % v
