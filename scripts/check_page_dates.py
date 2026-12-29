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
import datetime
import glob
import html as htmllib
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
    "نقلنا", "we saw", "we read", "read on", "read between", "we checked", "taken from",
    "fetched", "pulled from", "quoted from",
    # "Read in Noon's help pages on 10 December 2026" is the same sentence as "read on":
    # the source is named between the verb and the date. Without it the guard failed
    # /en/noon-sa/ on 28 Dec 2026 for a date that is explained on the page.
    "read in", "re-read in", "reread in",
    # "فتحنا صفحة كل طقم … في 27 ديسمبر" / "we opened the page of each of eight sets … on
    # 27 December": the verb names the act and the sentence names the store. It is a read
    # date like any other, and on 29 Dec 2026 the price pages moved to 29 while these
    # sentences still said 27 - which is the truth, not a contradiction.
    "فتحنا صفحة", "we opened the page",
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
    """The sentence that holds the date: the window cut at its nearest delimiters.

    The window is unescaped before it is cut. On 27 Dec 2026 the cut ran on the raw HTML and
    `Noon&#x27;s` ended the sentence at the entity's `;`, so the read verb that explained a
    source date fell outside the segment and three English pages were reported as stating
    their own stale date while their own date was right. Unescaping first fixes that one and
    every other entity - `&amp;`, `&quot;`, `&nbsp;` - instead of the one that showed up.
    """
    left = max(0, start - width)
    right = min(len(masked), end + width)
    ctx = htmllib.unescape(re.sub(r"<[^>]+>", " ", masked[left:right]))
    ctx = re.sub(r"\s+", " ", ctx).strip()
    # keep only the segment around the date
    hit = htmllib.unescape(re.sub(r"<[^>]+>", " ", masked[start:end])).strip()
    pos = ctx.find(hit[:20]) if hit else -1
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



def in_row_read_cell(masked, offset):
    """Is this date inside a price row's own read cell?

    Every price row states when that row was read ("28 ديسمبر 2026 — 20:19"), and on
    29 Dec 2026 those sixteen cells read as sixteen unexplained dates that contradict the
    page's dateModified. They do not contradict it: they measure the row's read, not the
    page's last change, and the column says so. A date is explained when the words around
    it say what it measures - this is that check, for the one place the words are the
    column header.
    """
    open_td = masked.rfind("<td", 0, offset)
    if open_td < 0:
        return False
    close_td = masked.find("</td>", offset)
    if close_td < 0:
        return False
    cell = re.sub(r"<[^>]+>", "", masked[open_td:close_td + 5])
    cell = re.sub(r"\s+", " ", cell).strip()
    # A stale row carries the warning after the time ("... — السعر ممكن يكون اتغيّر"), so the
    # cell is a date and a time with words either side of them. Anchoring at the end read those
    # cells as unexplained dates.
    return bool(re.search(r"\d{1,2} \S+ \d{4}\s*(?:—|,)\s*\d{1,2}:\d{2}", cell))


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


# ---------------------------------------------------------------- price rows
#
# A price row's date cell is the one place a page may carry a date that is not dateModified,
# and it was the one place nothing checked. Two things can go wrong there, and both did on
# 29 Dec 2026: a row can be old and say nothing about it, and a row can wear a date it never
# earned. So the cell is checked against the record of reads, not against the page.
STALE_WARNING = ("السعر ممكن يكون اتغيّر", "the price may have changed")
STALE_HOURS = 48
# The build decides "stale" at the instant it runs; this guard runs minutes later, so a row
# read just under 48 hours before the build would look stale here. The hour of grace keeps a
# page that was correct when it was built from turning red minutes later. A warning that is
# really missing is a whole cycle late, and the second test below catches that one with no
# clock at all: a row left behind by the rest of its own table.
STALE_GRACE_HOURS = 1

AR_ROW_STAMP = re.compile(r"(\d{1,2})\s*(" + AR_ALT + r")\s*(\d{4})\s*—\s*(\d{1,2}):(\d{2})")
EN_ROW_STAMP = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?\s+(" + EN_ALT + r")\.?\s*,?\s*(\d{4})\s*,?\s*(\d{1,2}):(\d{2})", re.I)


def row_stamp(row):
    """The read stamp this row's own cell states, as a naive datetime."""
    text = re.sub(r"<[^>]+>", " ", row)
    m = AR_ROW_STAMP.search(text)
    if m:
        day, mon, year, hh, mm = m.groups()
        return datetime.datetime(int(year), AR_MONTHS[mon], int(day), int(hh), int(mm))
    m = EN_ROW_STAMP.search(text)
    if m:
        day, mon, year, hh, mm = m.groups()
        return datetime.datetime(int(year), EN_MONTHS[mon.lower()], int(day), int(hh), int(mm))
    return None


def site_offset(reads):
    """The clock the record's stamps are written in.

    Every read_at carries the site's offset ("+02:00"), and the build judges a row's age against
    that clock. On 29 Dec 2026 this guard used the machine's clock instead: CI runs in UTC, so a
    row the build had correctly warned about looked 46 hours old to the guard, which then failed
    the deploy for a warning that should not have been there. The record knows the offset; the
    guard takes it from the record rather than assuming where it runs.
    """
    for r in reversed(reads):
        stamp = r.get("read_at") or ""
        if len(stamp) > 19:
            try:
                return datetime.datetime.fromisoformat(stamp).utcoffset()
            except ValueError:
                continue
    return datetime.timedelta(hours=2)


def now_for(reads, forced=None):
    """The site's local time, naive, so it compares with a row stamp."""
    if forced:
        return datetime.datetime.fromisoformat(forced)
    return (datetime.datetime.now(datetime.timezone.utc)
            .astimezone(datetime.timezone(site_offset(reads)))
            .replace(tzinfo=None))


def newest_reads(record):
    """url -> newest read_at as a naive datetime, from the record of reads."""
    out = {}
    for r in record:
        stamp = r.get("read_at") or (r.get("date") or "") + "T00:00:00"
        d = datetime.datetime.fromisoformat(stamp)
        if d.tzinfo is not None:
            d = d.replace(tzinfo=None)
        if r["url"] not in out or d > out[r["url"]]:
            out[r["url"]] = d
    return out


def check_price_rows(html, reads, now):
    """Every dated price row states a date it earned, and says when it is old."""
    problems = []
    rows = []
    for row in re.findall(r"<tr\b.*?</tr>", html, re.S):
        m = re.search(r'href="(https://www\.(?:noon|namshi)\.com[^"]+)"', row)
        if not m:
            continue
        stamp = row_stamp(row)
        if stamp is None:
            continue
        rows.append((m.group(1), stamp, row))
    if not rows:
        return 0, problems
    newest = max(stamp for _, stamp, _ in rows)
    for url, stamp, row in rows:
        short = url.rsplit("/", 2)[-2][:24]
        warned = any(w in row for w in STALE_WARNING)
        # A row with no price has no price that can go stale. The cell says "— غير متاح", and
        # what a reader needs from it is when we last looked, not a warning that a number may
        # have moved. Its date is still checked against the record like every other row.
        first_cell = re.search(r"<td[^>]*>(.*?)</td>", row, re.S)
        no_price = bool(first_cell) and first_cell.group(1).strip().startswith("—")
        age_h = (now - stamp).total_seconds() / 3600.0
        behind_h = (newest - stamp).total_seconds() / 3600.0
        truth = reads.get(url)
        if truth is None:
            problems.append(("row %s states %s but the record has no read for that page"
                             % (short, stamp.date()), row))
        elif truth.date() != stamp.date():
            problems.append(("row %s states %s but its newest read in the record is %s"
                             % (short, stamp.date(), truth.date()), row))
        if no_price:
            continue
        if age_h > STALE_HOURS + STALE_GRACE_HOURS and not warned:
            problems.append(("row %s was read %.0f hour(s) ago and does not say the price may "
                             "have changed" % (short, age_h), row))
        elif behind_h > STALE_HOURS and not warned:
            problems.append(("row %s is %.0f hour(s) behind the newest row in the same table and "
                             "does not say so" % (short, behind_h), row))
        if age_h <= STALE_HOURS and behind_h <= STALE_HOURS and warned:
            problems.append(("row %s carries the stale-price warning but was read %.0f hour(s) "
                             "ago" % (short, age_h), row))
    return len(rows), problems


def is_price_page(html):
    money = re.findall(r"\d[\d,\.]*\s*(?:ريال|درهم|دولار|SAR|AED|USD|EGP|ر\.س)", html)
    return len(money) >= 3


def check_page(path, allow_for_page, verbose=False):
    html = open(path, encoding="utf-8", errors="replace").read()
    dm, dm_off = date_modified(html)
    if not dm:
        return {"path": path, "skipped": "no dateModified", "violations": [], "allowed": 0, "tokens": 0}

    masked = mask_scripts(html)
    pub_spans = date_published_offsets(html)
    tokens = tokens_in(masked)
    violations = []
    allowed = []

    for start, end, value, raw, has_day in tokens:
        if any(s <= start and end <= e for s, e in pub_spans):
            allowed.append((line_of(masked, start), raw, "datePublished"))
            continue
        if in_coupon_card(masked, start):
            allowed.append((line_of(masked, start), raw, "coupon card (cc-d)"))
            continue
        if in_row_read_cell(masked, start):
            allowed.append((line_of(masked, start), raw, "price row read time"))
            continue
        if has_day:
            matches = (value == dm)
        else:
            matches = (value == dm[:7])
        if matches:
            continue
        ctx = sentence_around(masked, start, end)
        low = ctx.lower()
        # "تاريخ النشر: 26 ديسمبر" / "Published 26 December": a publication date, not this page's
        # modification date, even though it sits in the page.
        left = re.sub(r"<[^>]+>", " ", masked[max(0, start - 140):start])
        left = re.sub(r"\s+", " ", left).strip().lower()
        # «آخر تحقّق من الأكواد» names its own source: the price reads. It is a different fact
        # from the page's date and says so; check_visible_dates.py checks the value against
        # data/price-reads.json.
        if any(k in left for k in ("آخر تحقّق من الأكواد", "codes last checked")):
            allowed.append((line_of(masked, start), raw, "code-verification label (price reads)"))
            continue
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
        violations.append({
            "line": line_of(masked, start),
            "found": raw,
            "normalised": value,
            "context": ctx[:220],
        })

    return {
        "path": path,
        "dateModified": dm,
        "tokens": len(tokens),
        "allowed": len(allowed),
        "allowed_detail": allowed,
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
    ap.add_argument("--record", default=os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "data", "price-reads.json"),
        help="the price reads record the row dates are checked against")
    ap.add_argument("--now", help="local time 'YYYY-MM-DDTHH:MM' to judge price-row age at")
    args = ap.parse_args(argv)

    # No arguments means the whole site, not nothing. Until 29 Dec 2026 an empty call printed
    # "no pages to check" and exited 0, so a deploy that passed no files reported a pass it
    # had not earned; in CI the workflow passes the changed files, which means a page nobody
    # touched was never checked at all. A guard whose default is "check nothing" is a guard
    # that reports success for doing nothing.
    all_pages = expand([], "docs", False)
    partial = bool(args.pages or args.dir)
    files = expand(args.pages, args.dir, args.price_only) or all_pages
    if not files:
        print("no pages to check", file=sys.stderr)
        return 2

    allow = load_allow(args.allow_file)
    raw_reads = []
    if os.path.exists(args.record):
        with open(args.record, encoding="utf-8") as f:
            raw_reads = json.load(f)["reads"]
    reads = newest_reads(raw_reads)
    now = now_for(raw_reads, args.now)
    total_tokens = total_viol = checked = skipped = rows_seen = 0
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
        html = open(path, encoding="utf-8", errors="replace").read()
        seen, problems = check_price_rows(html, reads, now)
        rows_seen += seen
        for why, row in problems:
            total_viol += 1
            print("FAIL %s  %s" % (path, why))
        if not res["violations"] and not problems:
            print("PASS %s  dateModified=%s  %d dates, %d explained, %d price row(s)"
                  % (path, res["dateModified"], res["tokens"], res["allowed"], seen))

    print("\n%d page(s) checked of %d on the site, %d skipped, %d date tokens, "
          "%d price row(s), %d violation(s)"
          % (checked, len(all_pages), skipped, total_tokens, rows_seen, total_viol))
    return 1 if total_viol else 0


if __name__ == "__main__":
    sys.exit(main())
