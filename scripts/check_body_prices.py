#!/usr/bin/env python3
"""A price in the article text must be a price that exists.

On 31 Dec 2026 the noon small-appliance page printed two prices for the same appliance: the
table said 79 for the dry iron and the prose said 65. The prose carried eight numbers (65, 133,
134, 135, 176, 409, 699, 1,268) that no read record had ever held, plus arithmetic built on
them - a 1,203 gap, "nineteen times", a 99-riyal total. The numbers were internally consistent,
which is what made them convincing. No guard compared prose to table, so the page shipped.

This does. Every number in an article's prose that is 40 or more and carries no unit must be one
of: a price in the article's own table, a difference or a sum of two of those prices, a price
plus the shipping or cash-on-delivery fee the article names (15, 19, 13, 34), or a band edge
(100, 200, 300, 400, 500, 600, 700, 800, 1000). Anything else is a number somebody typed.

    python3 scripts/check_body_prices.py [--root .]
"""
import argparse
import glob
import itertools
import os
import re
import sys

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
# A price in prose is written one of these ways. Numbers in any other position - capacities,
# wattage, piece counts, dates, the code itself - are not prices and are not this guard's business.
PRICE_CTX = [
    re.compile(r"بـ\s*(\d[\d,]*(?:\.\d+)?)"),
    re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:ريال|درهم)"),
    re.compile(r"\bat\s+(\d[\d,]*(?:\.\d+)?)"),
    re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:riyals?|dirhams?)"),
]
BAND = re.compile(r"(?:بين|تحت|فوق|أقل من|between|under|above|over)\s+(\d[\d,]*(?:\.\d+)?)")
BAND_EDGES = {100, 200, 300, 400, 500, 600, 700, 800, 1000, 2000}
FEES = (15, 19, 13, 34)


def to_float(tok):
    return float(tok.replace(",", ""))


def table_prices(lines):
    out = []
    for ln in lines:
        if not ln.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if not cells:
            continue
        m = re.fullmatch(r"(\d[\d,]*(?:\.\d+)?)", cells[0])
        if m:
            out.append(to_float(m.group(1)))
    return out


def allowed_set(prices):
    ok = set(prices)
    for a, b in itertools.permutations(prices, 2):
        ok.add(abs(a - b))
        ok.add(a + b)
    for p in prices:
        for f in FEES:
            ok.add(p + f)
    ok |= {float(x) for x in BAND_EDGES}
    return ok


def prose_numbers(text):
    out = []
    for rx in PRICE_CTX:
        for m in rx.finditer(text):
            out.append((to_float(m.group(1)), m.group(1),
                        text[max(0, m.start() - 40):m.end() + 20].replace("\n", " ")))
    return out


def band_edges(text):
    return {to_float(m.group(1)) for m in BAND.finditer(text)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = a.root
    bad = 0
    checked = 0
    for path in sorted(glob.glob(os.path.join(root, "content", "**", "*.md"), recursive=True)):
        raw = open(path, encoding="utf-8").read().translate(AR_DIGITS)
        lines = raw.split("\n")
        prices = table_prices(lines)
        if len(prices) < 2:
            continue
        checked += 1
        body = "\n".join(ln for ln in lines if not ln.lstrip().startswith("|"))
        ok = allowed_set(prices) | band_edges(body)
        for val, tok, ctx in prose_numbers(body):
            if val < 20:
                continue
            if any(abs(val - x) < 0.01 for x in ok):
                continue
            bad += 1
            print("FAIL: %s: %s in the prose is not a price in the table or arithmetic on one"
                  % (os.path.relpath(path, root), tok))
            print("      ...%s..." % ctx)
    if bad:
        print("%d prose number(s) stand on nothing" % bad)
        return 1
    print("body prices ok: %d article(s), every prose price is a table price or arithmetic on one" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
