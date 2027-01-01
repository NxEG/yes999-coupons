#!/usr/bin/env python3
"""check_page_dates.py — a page may not state a date that contradicts its own dateModified.

Why this exists: on 27 December 2026 three separate pages shipped a stale date on a page whose
content had moved (an SSL table, an Arabic price table, and one English table header). Each time
the fix touched one place and left another. The eye does not scale; counting does.

Rule: every date token in a page (header, body, table headers, meta description, og/twitter,
alt/aria text) must equal the page's `dateModified`, unless it is explained:

  * it sits inside the coupon card (`class="cc-d"`), whose date is the YES999 code's date;
  * it is the JSON-LD `datePublished` value;
  * its sentence is a source-read / first-read sentence ("read on", "we saw on", "قرأناها في",
    "قراءة أولى", "تاريخ النشر", ...). Those say when a source or an earlier read happened, not
    when this page's content last changed;
  * it is listed by hand in an --allow-file, with a reason.

Anything else fails the build.

Usage:
    python3 check_page_dates.py docs/blog/x/index.html docs/en/blog/x/index.html
    python3 check_page_dates.py --dir docs --price-only
    python3 check_page_dates.py --dir docs --price-only --allow-file review/date_allow.txt

Exit codes: 0 all pages agree, 1 at least one violation, 2 usage error.

--allow-file format, one per line, `#` starts a comment:

    docs/blog/x/index.html | 2026-12-20 | earlier read kept on purpose: comparison table
"""

import argparse
import glob
import json
import os
import re
import sys

# ---------------------------------------------------------------- months

AR_MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "أغسطس": 8, "اغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10,
    "نوفمبر": 11, "ديسمبر": 12,
}
EN_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}

AR_ALT = "|".join(sorted(AR_MONTHS, key=len, reverse=True))
EN_ALT = "|".join(sorted(EN_MONTHS, key=len, reverse=True))

# day + month + year, month + year, numeric and ISO. Order matters: longest first.
PATTERNS = [
    ("ar-dmy", re.compile(r"(\d{1,2})\s*(" + AR_ALT + r")\s*(\d{4})")),
    ("ar-my", re.compile(r"(" + AR_ALT + r")\s*(\d{4})")),
    ("en-dmy", re.compile(r"(\d{1,2})(?:st|nd|rd|th)?\s+(" + EN_ALT + r")\.?\s*,?\s*(\d{4})", re.I)),
    ("en-my", re.compile(r"(" + EN_ALT + r")\.?\s+(\d{4})", re.I)),
    ("dmy", re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")),
    ("iso", re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")),
]

# a sentence that explains why a date is not dateModified
# A bare earlier date is explained when the same sentence also states a later
# re-read ("opened every piece on 27 December, and read the jacket again on 31
# December"). The failure this guard exists for is a page that states one date
# while its rows record another, not a page that names both.
REREAD_MARKERS = ["أعدنا", "أعدنا قراءة", "أعيدت قراءتها", "أعيدت", "re-read", "reread", "read again", "read it again", "again"]

ALLOW_PHRASES = [
    # an earlier read of this same page, named as such
    "قراءة أولى", "قراءة سابقة", "first read", "earlier read", "previous read",
    # a publication date that is not the page's modification date
    "تاريخ النشر", "datepublished", "published on",
]

# A date attached to a first-person reading verb is when we read a source, not when this page
# last changed: "قرأناها في 7 ديسمبر", "which is what we saw on 1 December", "(اطُّلعت 24 ديسمبر)".
# A passive page claim ("الأسعار مقروءة يوم 20 ديسمبر") is NOT covered: that is the page saying
# when its own numbers were read, and it must equal dateModified.
READ_VERBS = (
    "رأيناه", "رأيناها", "رأينا", "قرأناه", "قرأناها", "قرأنا", "اطّلعنا", "اطُّلعت", "اطلعت",
    "نقلنا", "we saw", "we read", "read on", "we checked", "taken from",
    "fetched", "pulled from", "quoted from",
)

# Passive "taken from a source" only counts when the same sentence names the source, so
# "الأسعار مأخوذة من صفحة Namecheap في 24 ديسمبر" is explained while a bare page claim
# ("الأسعار مقروءة يوم 20 ديسمبر") is not.
PASSIVE_VERBS = ("مأخوذة", "مأخوذ", "منقولة", "منقول", "نُقل")
SOURCE_MARKERS = ("صفحة", "المصدر", "مصادر", "موقع", "توثيق", "help", "page", ".com", "http", "www.")

DEFAULT_DM_KEYS = ('"dateModified"')


def mask_scripts(html):
    """Blank out template regions, keeping every offset and newline in place.

    script/style carry the JSON-LD (handled separately through datePublished), and
    footer/nav are the shared template: their dates belong to the site, not to this page's
    content, so they never move dateModified.
    """
    out = list(html)
    for m in re.finditer(r"<(script|style|footer|nav)\b[^>]*>.*?</\1>", html, re.S | re.I):
        for i in range(m.start(), m.end()):
            if out[i] != "\n":
                out[i] = " "
    return "".join(out)


def date_modified(html):
    m = re.search(r'"dateModified"\s*:\s*"(\d{4})-(\d{2})-(\d{2})', html)
    if m:
        return "%s-%s-%s" % m.groups(), m.start()
    m = re.search(r'<time[^>]*itemprop="dateModified"[^>]*datetime="(\d{4})-(\d{2})-(\d{2})', html)
    if m:
        return "%s-%s-%s" % m.groups(), m.start()
    return None, None


def date_published_offsets(html):
    spans = []
    for m in re.finditer(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})"', html):
        spans.append((m.start(1), m.end(1)))
    return spans


def in_coupon_card(masked, offset):
    """Is the offset inside an element carrying class cc-d?"""
    before = masked[:offset]
    m = None
    for m in re.finditer(r'<span[^>]*class="[^"]*\bcc-d\b[^"]*"[^>]*>', before):
        pass
    if not m:
        return False
    return "</span>" not in before[m.end():]


DELIMS = ".!?\u061f\u060c;:\u061b\u00b7|\u2022\n"


def sentence_around(masked, start, end, width=180):
    """The sentence that holds the date: the window cut at its nearest delimiters."""
    left = max(0, start - width)
    right = min(len(masked), end + width)
    ctx = re.sub(r"<[^>]+>", " ", masked[left:right])
    ctx = re.sub(r"\s+", " ", ctx).strip()
    # keep only the segment around the date
    hit = re.sub(r"<[^>]+>", " ", masked[start:end])
    pos = ctx.find(hit.strip()[:20]) if hit.strip() else -1
    if pos < 0:
        return ctx
    lo = max((ctx.rfind(d, 0, pos) for d in DELIMS), default=-1)
    hi = min((i for i in (ctx.find(d, pos) for d in DELIMS) if i != -1), default=len(ctx))
    seg = ctx[lo + 1:hi].strip()
    return seg or ctx


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def tokens_in(masked):
    """Every date token, longest-match-first, no nesting."""
    found = []
    taken = []
    for kind, rx in PATTERNS:
        for m in rx.finditer(masked):
            s, e = m.span()
            if any(s >= ts and e <= te for ts, te in taken):
                continue
            taken.append((s, e))
            g = m.groups()
            if kind == "ar-dmy":
                found.append((s, e, "%04d-%02d-%02d" % (int(g[2]), AR_MONTHS[g[1]], int(g[0])), m.group(0), True))
            elif kind == "ar-my":
                found.append((s, e, "%04d-%02d" % (int(g[1]), AR_MONTHS[g[0]]), m.group(0), False))
            elif kind == "en-dmy":
                found.append((s, e, "%04d-%02d-%02d" % (int(g[2]), EN_MONTHS[g[1].lower()], int(g[0])), m.group(0), True))
            elif kind == "en-my":
                found.append((s, e, "%04d-%02d" % (int(g[1]), EN_MONTHS[g[0].lower()]), m.group(0), False))
            elif kind == "dmy":
                found.append((s, e, "%04d-%02d-%02d" % (int(g[2]), int(g[1]), int(g[0])), m.group(0), True))
            elif kind == "iso":
                found.append((s, e, "%04d-%02d-%02d" % (int(g[0]), int(g[1]), int(g[2])), m.group(0), True))
    found.sort()
    return found


def load_allow(path):
    allow = {}
    if not path:
        return allow
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 3:
                sys.exit("allow-file line needs `page | date | reason`: %r" % raw.strip())
            allow.setdefault(os.path.normpath(parts[0]), []).append((parts[1], parts[2]))
    return allow


def is_price_page(html):
    money = re.findall(r"\d[\d,\.]*\s*(?:ريال|درهم|دولار|SAR|AED|USD|EGP|ر\.س)", html)
    return len(money) >= 3


# Build tokens are written lowercase ("«readdate»", "«checked»"). A quoted UI label
# from the source page ("«Installation»") is not a placeholder, so the pattern is
# lowercase-only; a capitalised template token would slip past this and is accepted
# as a known limit.
# Only tokens the build actually substitutes. A quoted word from the source page
# ("«express»", "«Installation»") is content, not a placeholder, and the guard must not
# ask the writer to change the page to satisfy it. An unknown lowercase token still
# prints a CAVEAT so a new template variable is visible without failing the build.
PLACEHOLDER_TOKENS = {
    "readdate", "readtime", "checked", "checkedat", "band", "price", "priceml", "date",
    "title", "description", "author", "published", "modified", "url", "slug", "excerpt",
    "image", "category", "count", "total", "rows", "table", "code", "coupon", "seller",
    "rating", "currency", "locale", "lang", "site", "brand", "model", "id",
}
PLACEHOLDER = re.compile(r"«([a-z][a-z0-9_]*)»")

# A date that says when a SOURCE was read or updated is not a claim about this page's own
# data, so the page cannot contradict it: "read between 16 and 18 December 2026",
# "we read it on 3 January". An "updated/published" date needs the sentence to name a
# source, otherwise it is the page's own modification date and dateModified judges it.
SOURCE_READ_CTX = re.compile(
    r"(read|checked|fetched|opened|opened the|قرأنا|قرأناه|قرأتها|قرأناها|اطّلعنا|اطلعنا|راجعنا|شفنا|فتحنا)", re.I)
SOURCE_UPDATE_CTX = re.compile(r"(updated|last updated|published|as of|آخر تحديث|محدَّث|محدث|نُشر|بتاريخ)", re.I)


def placeholders(html):
    """Unrendered build placeholders («readdate», «checked», «band») that reached the page."""
    masked = mask_scripts(html)
    out = []
    unknown = []
    for m in PLACEHOLDER.finditer(masked):
        tok = m.group(1)
        if tok in PLACEHOLDER_TOKENS:
            out.append((line_of(masked, m.start()), m.group(0)))
        else:
            unknown.append((line_of(masked, m.start()), m.group(0)))
    # JSON-LD and meta attributes live inside masked regions; check the raw text too
    for m in PLACEHOLDER.finditer(html):
        tok = m.group(1)
        if tok in PLACEHOLDER_TOKENS and not any(l == line_of(html, m.start()) and t == m.group(0) for l, t in out):
            out.append((line_of(html, m.start()), m.group(0)))
    placeholders.unknown = sorted(set(unknown))
    return sorted(set(out))


READ_DATE_HEADERS = ("آخر قراءة", "Last read", "last checked", "آخر فحص")


def in_read_date_cell(masked, offset, html):
    """A date inside the table's own per-row read column belongs to that row's read, not to the
    page: the header says so and the record behind the row carries the same timestamp."""
    row_start = masked.rfind("<tr", 0, offset)
    if row_start == -1:
        return False
    header = html[:row_start]
    h = header.rfind("<thead")
    thead = html[h:row_start] if h != -1 else header[-4000:]
    heads = re.findall(r"<th[^>]*>(.*?)</th>", thead, re.S)
    if not heads:
        return False
    idx = None
    for i, cell in enumerate(heads):
        txt = re.sub(r"<[^>]+>", " ", cell)
        if any(k.lower() in txt.lower() for k in READ_DATE_HEADERS):
            idx = i
            break
    if idx is None:
        return False
    return masked.count("<td", row_start, offset) - 1 == idx



# --- per-page read dates -------------------------------------------------
# A price page's table says when each row's number was read. An intro date is
# not compared to dateModified alone any more: it is compared to the page's own
# read dates. Rule (added 2026-12-30, after 6 of 8 reported violations turned
# out to be a correct sentence on a page whose rows were all read that day):
#   1. if every row's read date equals the date in the sentence -> allowed;
#   2. otherwise the sentence must say it is a FIRST read and point at the
#      per-row read-date column -> allowed;
#   3. otherwise -> violation.
FIRST_READ_MARKERS = ("كقراءة أولى", "قراءة أولى", "as a first read", "first read")
PER_ROW_MARKERS = ("كل صف", "تاريخ آخر قراءة", "آخر قراءة له", "every row", "last read")


def row_read_dates(html):
    """Every date the page's own table records in the last cell of a row."""
    out = set()
    for row in re.findall(r"<tr\b.*?</tr>", html, re.S | re.I)[1:]:
        cells = re.findall(r"<td\b.*?</td>", row, re.S | re.I)
        if not cells:
            continue
        last = re.sub(r"<[^>]+>", " ", cells[-1])
        for m in re.finditer(r"(\d{1,2})\s+([^\s\d]+)\s+(\d{4})", last):
            mo = AR_MONTHS.get(m.group(2)) or EN_MONTHS.get(m.group(2).lower())
            if mo:
                out.add("%04d-%02d-%02d" % (int(m.group(3)), mo, int(m.group(1))))
        for m in re.finditer(r"(\d{4})-(\d{2})-(\d{2})", last):
            out.add(m.group(0))
    return out


def check_page(path, allow_for_page, verbose=False):
    html = open(path, encoding="utf-8", errors="replace").read()
    dm, dm_off = date_modified(html)
    if not dm:
        return {"path": path, "skipped": "no dateModified", "violations": [], "allowed": 0, "tokens": 0}

    masked = mask_scripts(html)
    pub_spans = date_published_offsets(html)
    row_dates = row_read_dates(html)
    ph = placeholders(html)
    tokens = tokens_in(masked)
    violations = []
    allowed = []
    caveats = []

    for start, end, value, raw, has_day in tokens:
        if any(s <= start and end <= e for s, e in pub_spans):
            allowed.append((line_of(masked, start), raw, "datePublished"))
            continue
        if in_read_date_cell(masked, start, html):
            allowed.append((line_of(masked, start), raw, "per-row read date (column header says so)"))
            continue
        if in_coupon_card(masked, start):
            allowed.append((line_of(masked, start), raw, "coupon card (cc-d)"))
            continue
        if has_day:
            matches = (value == dm)
        else:
            matches = (value == dm[:7])
        if matches:
            continue
        ctx = sentence_around(masked, start, end, width=300)
        low = ctx.lower()
        # Invariant on every path: a date on a price page may not be later than
        # the earliest read date its own rows record (dateModified excepted).
        if has_day and row_dates and value > min(row_dates) and value != dm:
            violations.append({
                "line": line_of(masked, start),
                "found": raw,
                "normalised": value,
                "context": ctx[:200] + "  [later than the earliest row read date %s]" % min(row_dates),
            })
            continue
        # the page's own read dates, not a single page-wide date
        if has_day and row_dates:
            if row_dates == {value}:
                allowed.append((line_of(masked, start), raw,
                                "matches every row's own read date (%s)" % value))
                continue
            if any(k in low for k in FIRST_READ_MARKERS) and any(k in low for k in PER_ROW_MARKERS):
                # A "first read" date cannot postdate a later read of the same row.
                if value > min(row_dates):
                    violations.append({
                        "line": line_of(masked, start),
                        "found": raw,
                        "normalised": value,
                        "context": ctx[:220] + "  [first-read date is LATER than a row read date]",
                    })
                    continue
                allowed.append((line_of(masked, start), raw,
                                "first read + points at the per-row read-date column"))
                caveats.append((line_of(masked, start), raw,
                                "first-read date %s is not corroborated by any row; "
                                "earliest row read is %s" % (value, min(row_dates))))
                continue
        # "تاريخ النشر: 26 ديسمبر" / "Published 26 December": a publication date, not this page's
        # modification date, even though it sits in the page.
        left = re.sub(r"<[^>]+>", " ", masked[max(0, start - 140):start])
        left = re.sub(r"\s+", " ", left).strip().lower()
        if any(k in left for k in ("تاريخ النشر", "published", "نُشر", "posted on", "datepublished")):
            allowed.append((line_of(masked, start), raw, "publication date label"))
            continue
        phrase = next((p for p in ALLOW_PHRASES if p.lower() in low), None)
        if phrase:
            allowed.append((line_of(masked, start), raw, "earlier read / publication phrase: %s" % phrase))
            continue
        verb = next((v for v in READ_VERBS if v.lower() in low), None)
        if verb:
            allowed.append((line_of(masked, start), raw, "source-read verb: %s" % verb))
            continue
        passive = next((v for v in PASSIVE_VERBS if v.lower() in low), None)
        marker = next((m for m in SOURCE_MARKERS if m.lower() in low), None)
        if passive and marker:
            allowed.append((line_of(masked, start), raw, "passive source-read: %s + %s" % (passive, marker)))
            continue
        manual = next((r for d, r in allow_for_page if d == value or raw == d), None)
        if manual:
            allowed.append((line_of(masked, start), raw, "allow-file: %s" % manual))
            continue
        # A date that says when a SOURCE was read or updated is not a claim about this
        # page's own data, so the page cannot contradict it. The verb has to sit in the
        # same sentence, before the date: a read verb ninety characters earlier is a
        # different sentence and does not excuse this one.
        sent_lo = max(0, start - 220)
        cut = max([x.end() for x in re.finditer(r"[.!?؟]+|\\.(?![0-9])", masked[sent_lo:start])] or [0])
        sent_pre = masked[sent_lo + cut:start]
        # "read between 16 and 18 December 2026" is a range of reads, not one date the
        # rows could contradict.
        if re.search(r"(between|بين)\s*[\d\u0660-\u0669]{1,2}\s*(and|و)\s*$", sent_pre, re.I):
            allowed.append((line_of(masked, start), raw, "a range of read days (between X and Y)"))
            continue
        # "... and Noon's tracking page on 17 December 2026": the date belongs to a named
        # source page, and the read verb is in the sentence's other clause.
        if re.search(r"(page|Page|policy|Policy|article|Article|guide|Guide|صفحة|سياسة)\s+(on|from)\s*$", sent_pre):
            allowed.append((line_of(masked, start), raw, "date attached to a named source page"))
            continue
        # "last updated 5 November 2026" is the source page's own date, so the sentence has
        # to name that source by URL or as "the source". Without one it is this page's own
        # update date and dateModified judges it.
        named_source = re.search(
            r"(https?://|\.com\b|\.net\b|www\.|المصدر|the source|source page"
            r"|[A-Z][A-Za-z0-9]+(?:'s|\u2019s)?\s+(?:[A-Z][A-Za-z0-9]*\s+){0,2}(?:page|Page|policy|Policy|article|Article|guide|Guide)"
            r"|صفحة\s+[\u0621-\u064A]+|سياسة\s+[\u0621-\u064A]+)", sent_pre, re.I)
        if SOURCE_UPDATE_CTX.search(sent_pre) and named_source:
            allowed.append((line_of(masked, start), raw, "the source page's own update date"))
            continue
        win_lo, win_hi = max(0, start - 300), min(len(masked), end + 300)
        win = re.sub(r"\s+", " ", masked[win_lo:win_hi]).lower()
        if has_day and any(k in win for k in REREAD_MARKERS) and any(
            v > value and win_lo <= s2 and e2 <= win_hi
            for s2, e2, v, _r, _h in tokens
            if (s2, e2) != (start, end)
        ):
            allowed.append((line_of(masked, start), raw,
                            "earlier date + a later re-read named in the same sentence"))
            continue
        violations.append({
            "line": line_of(masked, start),
            "found": raw,
            "normalised": value,
            "context": ctx[:220],
        })

    for line, tok in ph:
        violations.append({
            "line": line,
            "found": tok,
            "normalised": tok,
            "context": "unrendered build placeholder",
        })
    for line, tok in getattr(placeholders, "unknown", []):
        caveats.append((line, tok, "quoted lowercase token that is not a known build placeholder - read it, it is probably content"))

    return {
        "path": path,
        "dateModified": dm,
        "tokens": len(tokens),
        "allowed": len(allowed),
        "allowed_detail": allowed,
        "caveats": caveats,
        "violations": violations,
    }


def expand(targets, directory, price_only):
    files = []
    for t in targets:
        files.extend(sorted(glob.glob(t)))
    if directory:
        for root, _dirs, names in os.walk(directory):
            for n in names:
                if n.endswith(".html"):
                    files.append(os.path.join(root, n))
    seen, out = set(), []
    for f in files:
        f = os.path.normpath(f)
        if f in seen:
            continue
        seen.add(f)
        if price_only:
            try:
                if not is_price_page(open(f, encoding="utf-8", errors="replace").read()):
                    continue
            except OSError:
                continue
        out.append(f)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fail when a page states a date that contradicts its dateModified.")
    ap.add_argument("pages", nargs="*", help="html files or globs")
    ap.add_argument("--dir", help="walk this directory for *.html")
    ap.add_argument("--price-only", action="store_true", help="only pages that show prices")
    ap.add_argument("--allow-file", help="page | date | reason, one per line")
    ap.add_argument("--verbose", "-v", action="store_true", help="print every allowed date and why")
    args = ap.parse_args(argv)

    files = expand(args.pages, args.dir, args.price_only)
    if not files:
        print("no pages to check", file=sys.stderr)
        return 2

    allow = load_allow(args.allow_file)
    total_tokens = total_viol = checked = skipped = 0
    for path in files:
        res = check_page(path, allow.get(os.path.normpath(path), []), args.verbose)
        if res.get("skipped"):
            skipped += 1
            if args.verbose:
                print("SKIP %s (%s)" % (path, res["skipped"]))
            continue
        checked += 1
        total_tokens += res["tokens"]
        if args.verbose:
            for line, raw, why in res["allowed_detail"]:
                print("  ok   %s:%d  %s  (%s)" % (path, line, raw, why))
        for v in res["violations"]:
            total_viol += 1
            print("FAIL %s:%d  found %r  dateModified=%s  not allowed: no cc-d, not datePublished, "
                  "no source-read phrase, not in the allow-file\n     context: %s"
                  % (path, v["line"], v["found"], res["dateModified"], v["context"]))
        for c in res.get("caveats", []):
            print("CAVEAT %s:%d  %r  %s" % (path, c[0], c[1], c[2]))
        if not res["violations"]:
            print("PASS %s  dateModified=%s  %d dates, %d explained"
                  % (path, res["dateModified"], res["tokens"], res["allowed"]))

    print("\n%d page(s) checked, %d skipped, %d date tokens, %d violation(s)"
          % (checked, skipped, total_tokens, total_viol))
    return 1 if total_viol else 0


if __name__ == "__main__":
    sys.exit(main())
