#!/usr/bin/env python3
"""A page's modified date may not move unless the page the reader gets changed.

The first version of this guard hashed the source article (`content/**/*.md`). On 26 Dec 2026
that failed a deploy for no reader-visible reason: the built page had been corrected the day
before and the source caught up that morning, so the text a crawler fetches was byte-identical
while the `.md` changed. A check that measures a copy other than the one being published is not
evidence - the same rule this repo already applies to the live checks.

So it hashes the published artefact: the text inside `<main>` of each built page under `docs/`,
with the date lines removed (otherwise moving the date would change the hash and prove nothing)
and with scripts and styles stripped. It pairs that hash with the page's `dateModified`.

  text same, date moved    -> FAIL, and it names the commits that touched the page
  text moved, date same    -> FAIL, the other half of the same lie
  both moved               -> the change is real
  nothing moved            -> quiet

Run with --write to record the current state as the baseline.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

BASELINE = "data/page_text_hashes.json"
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


def repo_root():
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else os.getcwd()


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


def page_date(html):
    m = re.search(r'"dateModified"\s*:\s*"(\d{4}-\d\d-\d\d)"', html)
    if m:
        return m.group(1)
    m = re.search(r'<time[^>]*datetime="(\d{4}-\d\d-\d\d)"', html)
    return m.group(1) if m else None


def git_evidence(root, rel):
    r = subprocess.run(["git", "log", "-3", "--format=%h %ad %an %s", "--date=short", "--", rel],
                       cwd=root, capture_output=True, text=True)
    return [l for l in r.stdout.splitlines() if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--write", action="store_true", help="record the current state as the baseline")
    a = ap.parse_args()
    root = os.path.abspath(a.root) if a.root else repo_root()
    base_path = os.path.join(root, BASELINE)
    try:
        base = json.load(open(base_path, encoding="utf-8"))
    except Exception:
        base = {}

    newest_commit_day = subprocess.run(
        ["git", "log", "-1", "--format=%ad", "--date=short"], cwd=root,
        capture_output=True, text=True).stdout.strip() or "9999-99-99"
    pages = sorted(glob.glob(os.path.join(root, "docs", "**", "index.html"), recursive=True))
    pages += sorted(glob.glob(os.path.join(root, "docs", "*.html")))
    bad, new, moved, dated = [], [], 0, 0
    for f in pages:
        rel = os.path.relpath(f, root)
        html = open(f, encoding="utf-8").read()
        date = page_date(html)
        if not date:
            continue
        dated += 1
        h = hashlib.sha256(visible_text(html).encode("utf-8")).hexdigest()
        rec = base.get(rel)
        if rec is None:
            new.append((rel, h, date))
            continue
        same_text = rec.get("h") == h
        same_date = rec.get("d") == date
        if same_text and not same_date:
            bad.append((rel, "dateModified moved from %s to %s but the page the reader gets did "
                             "not change" % (rec.get("d"), date)))
        elif not same_text and same_date:
            # A date cannot be fresher than today, so a page edited again on the same day it
            # was already stamped is not lying. Only a date older than the change is.
            if date >= newest_commit_day:
                moved += 1
                base[rel] = {"h": h, "d": date}
            else:
                bad.append((rel, "the page text changed but dateModified stayed at %s" % date))
        elif not same_text and not same_date:
            moved += 1
            base[rel] = {"h": h, "d": date}

    if a.write:
        # A rewritten baseline is the easiest place for a real change to hide: every page
        # moves, so nothing looks wrong. Name the pages that move against the baseline being
        # replaced, one per line, so a page whose content really changed stands out from the
        # pages that only moved because the definition did. 26 Dec 2026: of 209 pages, 208
        # moved only because the related shelf left the hash, and one - docs/index.html -
        # had a real edit behind it.
        before = dict(base)
        rewritten = []
        for f in pages:
            rel = os.path.relpath(f, root)
            html = open(f, encoding="utf-8").read()
            date = page_date(html)
            if date:
                base[rel] = {"h": hashlib.sha256(visible_text(html).encode("utf-8")).hexdigest(),
                             "d": date}
                if rel in before and before[rel].get("h") != base[rel]["h"]:
                    rewritten.append(rel)
        os.makedirs(os.path.dirname(base_path), exist_ok=True)
        json.dump(base, open(base_path, "w", encoding="utf-8"), indent=0, sort_keys=True)
        print("mod check: baseline written for %d page(s), %d text change(s) accepted"
              % (len(base), moved))
        print("pages whose hash moves against the baseline being replaced: %d" % len(rewritten))
        for rel in rewritten:
            print("  moved:", rel)
        return 0

    for rel, why in bad:
        print("FAIL: %s: %s" % (rel, why))
        for line in git_evidence(root, rel):
            print("   touched by: %s" % line)
    print("mod check: %d page(s) with a date, %d text change(s) accepted, %d new, %d problem(s)"
          % (dated, moved, len(new), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
