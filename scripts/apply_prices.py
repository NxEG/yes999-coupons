#!/usr/bin/env python3
"""Put the recorded price reads into the price pages.

data/price-reads.json is the record: one entry per product page per read, with the shelf
price, the before-price and the best-price-with-offers figure. Until now nothing read it -
the reads were logged, the page kept whatever number a person typed, and the two drifted
apart in silence. On 27 Dec 2026 the article still carried 21 Dec prices while the record
held eight fresh reads.

This writes the shelf price from the record into the row that links that product, in every
page that links it. It touches only the first cell of that row (the price) and never the
before-price or the offers figure, which the record keeps for a human to read.

--dry-run prints what would change and writes nothing.
"""
import argparse
import glob
import json
import os
import re
import sys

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
    for path in sorted(glob.glob(os.path.join(ROOT, "docs", "**", "*.html"), recursive=True)):
        html = open(path, encoding="utf-8").read()
        rel = os.path.relpath(path, ROOT)
        out = html
        changed = 0
        for tr in rows(html):
            url = re.search(r'href="(https://www\.noon\.com/[^"]+)"', tr)
            if not url or url.group(1) not in reads:
                continue
            want = reads[url.group(1)]["price"]
            cell = re.search(r"<td>([\d,.]+)</td>", tr)
            if not cell:
                continue
            # keep the page's own number style: a row written with a thousands separator
            # keeps one, so a price update stays a price change and is not a reformat
            if "," in cell.group(1):
                want = "{:,.2f}".format(float(want))
            if cell.group(1) == want:
                continue
            new_tr = tr.replace("<td>%s</td>" % cell.group(1), "<td>%s</td>" % want, 1)
            out = out.replace(tr, new_tr, 1)
            changed += 1
            print("%s  %s -> %s" % (rel, cell.group(1), want))
        if changed:
            changed_total += changed
            if not (args.dry_run or args.check):
                open(path, "w", encoding="utf-8").write(out)
    if args.check:
        print("%d row(s) disagree with data/price-reads.json" % changed_total)
        return 1 if changed_total else 0
    print("%d row(s) %s" % (changed_total, "would change" if args.dry_run else "changed"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
