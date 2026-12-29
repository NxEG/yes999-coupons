#!/usr/bin/env python3
"""Put the recorded price reads into the article sources, not into the built pages.

data/price-reads.json is the record: one entry per product page per read, with the shelf
price, the before-price and the best-price-with-offers figure. content/articles/*.md is the
source, and build.py turns it into docs/.

This script used to write the numbers straight into the built HTML. That left two sources of
truth: on 27 Dec 2026 the published Namshi table was sorted by price while its source file was
not, and the published phone table carried the 27 Dec reads while its source still carried the
21 Dec ones. Any build from source would have silently restored the old numbers. It now writes
the shelf price into the row that links that product, in the source file, and build.py produces
the page from it. It touches only the price cell of that row, never the before-price or the
offers figure, which the record keeps for a human to read.

A row is found by the product link it carries, in either store: until 29 Dec 2026 the
matcher only looked for noon.com, so the three Namshi rows were never applied and the page
kept printing the 27 Dec numbers under a 28 Dec stamp. The reviewer caught it; this is the
fix.

--dry-run prints what would change and writes nothing.
--check exits 1 if any row disagrees with the record; writes nothing.
"""

import argparse
import glob
import json
import os
import re
import sys

from content import price_cell, same_price

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD = os.path.join(ROOT, "data", "price-reads.json")


def latest_reads():
    with open(RECORD, encoding="utf-8") as f:
        reads = json.load(f)["reads"]
    newest = {}
    for r in reads:
        if r.get("status") != 200 or not r.get("price"):
            continue
        prev = newest.get(r["url"])
        if prev is None or r["date"] >= prev["date"]:
            newest[r["url"]] = r
    return newest


def rows(html):
    return re.findall(r"<tr>.*?</tr>", html, re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if any row disagrees with the record; writes nothing")
    args = ap.parse_args()

    reads = latest_reads()
    changed_total = 0
    # both languages: the English pages carry the same table and drift the same way
    for path in sorted(glob.glob(os.path.join(ROOT, "content", "articles", "*.md"))
                       + glob.glob(os.path.join(ROOT, "content", "en", "articles", "*.md"))):
        rel = os.path.relpath(path, ROOT)
        src = open(path, encoding="utf-8").read()
        out_lines, changed = [], 0
        for line in src.splitlines(True):
            if line.startswith("|"):
                url = re.search(r"\]\((https://www\.(?:noon|namshi)\.com/[^)]+)\)", line)
                cell = re.match(r"\| *([\d,.]+) *\|", line)
                if url and cell and url.group(1) in reads:
                    want = reads[url.group(1)]["price"]
                    if not same_price(cell.group(1), want):
                        want = price_cell(want, cell.group(1))
                        line = line.replace("| %s |" % cell.group(1), "| %s |" % want, 1)
                        changed += 1
                        print("%s  %s -> %s" % (rel, cell.group(1), want))
            out_lines.append(line)
        if changed:
            changed_total += changed
            if not (args.dry_run or args.check):
                open(path, "w", encoding="utf-8").write("".join(out_lines))
    if args.check:
        print("%d row(s) disagree with data/price-reads.json" % changed_total)
        return 1 if changed_total else 0
    print("%d row(s) %s" % (changed_total, "would change" if args.dry_run else "changed"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
