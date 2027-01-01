#!/usr/bin/env python3
"""A page may not claim to have changed after the last commit that changed its source.

dateModified is a claim about the past, so it has to come from something that recorded the
past. Two sources on this site do: data/page_dates.json, which moves when the page's own
content hash moves, and git, which knows when a file was last touched. Everything else is a
number someone typed, and a typed number drifts silently - on 29 Dec 2026 four separate date
fields on this site were found to be fed from four different places.

So the rule is one direction only: dateModified <= the date of the last commit that touched
the page's source. A page may be older than its source (a source edit that changed nothing a
reader sees, a build that did not run yet). It may never be newer: that is a page claiming a
change nobody made.

    python3 scripts/check_date_provenance.py [--root .] [--verbose]
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys

DM = re.compile(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})"')


def git_date(root, paths):
    """The last commit date that touched any of these paths, or None."""
    existing = [p for p in paths if os.path.exists(os.path.join(root, p))]
    if not existing:
        return None
    r = subprocess.run(["git", "-C", root, "log", "-1", "--format=%cs", "--"] + existing,
                       capture_output=True, text=True)
    out = r.stdout.strip()
    if r.returncode != 0 or not out:
        return None
    return out


def sources_for(root, path, html=""):
    """The files whose content produces this page."""
    parts = path.strip("/").split("/")
    slug = parts[-1] if parts and parts[-1] else ""
    # The blog index is built from the articles themselves: its cards are the article set,
    # so publishing two articles changes that page. Without this the index was mapped to
    # data/static.json and failed on 29 Dec 2026 for a change it really had.
    if parts in (["blog"], ["en", "blog"]):
        return ["content/articles", "content/en/articles"]
    if "blog" in parts and slug:
        cands = ["content/articles/%s.md" % slug, "content/en/articles/%s.md" % slug]
        if any(os.path.exists(os.path.join(root, c)) for c in cands):
            # A price article prints a read date on every row, so a row read again is a real
            # change to the page even when no price moved. Without these two, the shoe page's
            # dateModified on 31 Dec 2026 was "newer than its source" for a change it really
            # had: the source of that change is the read record, not the article text.
            if "آخر قراءة" in html or "last read" in html.lower():
                cands = cands + ["data/price-reads.json", "data/prices.json"]
            # A guide article also renders a grid of other articles' cards. When another
            # article's title changes, this page's text changes with it - the same rule the
            # static pages already follow a few lines below. On 1 Jan 2027 four guides moved
            # with the new lego title and the guard called that a claim nobody made.
            if 'class="pc"' in html or 'class="pc-b"' in html:
                cands = cands + ["content/articles", "content/en/articles"]
            return cands
    # Static and hub pages are rows in data/static.json; the home page is data/home.html.
    # build.py is the fallback only when nothing more specific exists: it is a source for
    # every page and it changes most days, so counting it everywhere would make this guard
    # pass by construction - a check that cannot fail measures nothing.
    if page_home(parts):
        # The home page's markup is assembled in build.py from these files, so build.py is a
        # real source here, not a loophole.
        return ["data/home.html", "data/home_meta.json", "data/home_faq.json", "build.py"]
    if os.path.exists(os.path.join(root, "data", "static.json")):
        src = ["data/static.json"]
        # Two things a static page prints are built from other data: a grid of article
        # cards, and the price-verification stamp. When either moves, the page really did
        # change, so the thing that moved it belongs in its sources.
        if 'class="pc"' in html or 'class="pc-b"' in html:
            src += ["content/articles", "content/en/articles"]
        if "آخر تحقق من الأسعار" in html or "last price check" in html.lower():
            src.append("data/price-reads.json")
        return src
    return ["build.py"]


def page_home(parts):
    return parts == [""] or parts == []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    root = a.root
    if not os.path.isdir(os.path.join(root, ".git")) and not os.path.isdir(os.path.join(root, "..", ".git")):
        print("date provenance: skipped (not a git checkout)")
        return 0
    bad, checked, older = [], 0, 0
    for f in sorted(glob.glob(os.path.join(root, "docs", "**", "*.html"), recursive=True)):
        html = open(f, encoding="utf-8", errors="replace").read()
        m = DM.search(html)
        if not m:
            continue
        rel = os.path.relpath(f, os.path.join(root, "docs")).replace(os.sep, "/")
        page_path = "/" + rel.replace("index.html", "")
        d = git_date(root, sources_for(root, page_path, html))
        if not d:
            continue
        checked += 1
        if m.group(1) > d:
            bad.append((page_path, m.group(1), d))
    if bad:
        print("FAIL: %d page(s) claim a change newer than the commit that made it" % len(bad))
        for p, dm, d in bad[:20]:
            print("  %s: dateModified %s but the source last changed %s" % (p, dm, d))
        return 1
    print("date provenance ok: %d page(s), none claims a change newer than its source" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
