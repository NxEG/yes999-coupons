#!/usr/bin/env python3
"""A column header and the cells under it must describe the same kind of thing.

On 29 December 2026 four price pages shipped with two columns swapped: the header said
"صفحة الطقم" (the set's page) and the cell under it held 0.351, while the header said
"سعر القطعة — حسابنا" (price per piece) and the cell under it held the word "افتح" (open).
The numbers were right, the table was wrong, and it read as a table - which is the worst kind
of wrong, because nothing looks broken.

So this checks the shape of every column against its own header:

  - a header naming a page, a link, or a product page holds links in every row;
  - a header naming a price holds a number (or the em dash that means "not applicable");
  - a header naming a read date holds a date (or the em dash).

It runs on the built pages, because that is what a reader gets. A cell that is empty where the
column promises something is a failure too: an empty cell under "صفحة المنتج" is a product with
no link, which is the same defect wearing a different coat.

    python3 scripts/check_table_headers.py [--root .] [--quiet]
"""
import argparse
import glob
import os
import re
import sys

# Narrow on purpose. "ما تقوله الصفحة" (what the page says) is a prose column that merely
# mentions a page, and a guard that reads it as a link column fails twenty cells that are fine.
LINK_HEAD = re.compile(r"^(صفحة|رابط)\b|\b(page|link)$", re.I)
PRICE_HEAD = re.compile(r"سعر|\bprice\b", re.I)
DATE_HEAD = re.compile(r"قراءة|\blast read\b", re.I)
NUMBER = re.compile(r"^[\d,.]+$")
DASH = ("—", "-", "–")
# "— غير متاح" is a price column saying the product is not available, which is an answer, not a
# missing value. The dash has to lead the cell for that to be true.
UNAVAILABLE = ("غير متاح", "not available")


def classify(header):
    text = re.sub(r"<[^>]+>", "", header).strip()
    if LINK_HEAD.search(text):
        return "link"
    if PRICE_HEAD.search(text):
        return "price"
    if DATE_HEAD.search(text):
        return "date"
    return None


def tables(html):
    for m in re.finditer(r"<table>(.*?)</table>", html, re.S):
        rows = re.findall(r"<tr>(.*?)</tr>", m.group(1), re.S)
        if len(rows) < 2:
            continue
        heads = re.findall(r"<th>(.*?)</th>", rows[0])
        if not heads:
            continue
        body = [re.findall(r"<td>(.*?)</td>", r, re.S) for r in rows[1:]]
        yield heads, body


def check(path):
    html = open(path, encoding="utf-8", errors="replace").read()
    bad = []
    for heads, body in tables(html):
        kinds = [classify(h) for h in heads]
        for row in body:
            for i, (head, kind) in enumerate(zip(heads, kinds)):
                if kind is None or i >= len(row):
                    continue
                cell = row[i]
                text = re.sub(r"<[^>]+>", "", cell).strip()
                dash_first = text.startswith("—") or text.startswith("–") or any(u in text.lower() for u in UNAVAILABLE)
                if kind == "link":
                    if "<a " not in cell:
                        bad.append((re.sub(r"<[^>]+>", "", head).strip(), text or "(empty)", "a link"))
                elif kind == "price":
                    if not NUMBER.match(text) and not dash_first and text not in DASH:
                        bad.append((re.sub(r"<[^>]+>", "", head).strip(), text or "(empty)", "a number"))
                elif kind == "date":
                    if not re.search(r"\d{4}", text) and not dash_first and text not in DASH:
                        bad.append((re.sub(r"<[^>]+>", "", head).strip(), text or "(empty)", "a date"))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    pages = sorted(glob.glob(os.path.join(a.root, "**", "*.html"), recursive=True))
    pages = [p for p in pages if "/_build/" not in p and "/node_modules/" not in p]
    # /map/ is the internal page list: its "Page" column holds slugs and status notes, not
    # links. Declared here rather than silently skipped, so the exclusion is visible.
    skipped = [p for p in pages if os.sep + "map" + os.sep in p]
    pages = [p for p in pages if p not in skipped]
    if not pages:
        print("no pages to check")
        return 2
    bad = []
    for p in pages:
        for head, cell, want in check(p):
            bad.append((os.path.relpath(p, a.root), head, cell, want))
    if bad:
        print("FAIL: %d cell(s) do not match the column they sit in" % len(bad))
        for p, head, cell, want in bad[:20]:
            print("  %s: column %r holds %r where it promises %s" % (p, head, cell, want))
        return 1
    if not a.quiet:
        print("table headers: %d page(s), every cell matches its column (%d skipped by name: "
              "the internal /map/ page list)" % (len(pages), len(skipped)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
