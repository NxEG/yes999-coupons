#!/usr/bin/env python3
"""A number with a currency in the prose is a claim about what a store charges.

The fee numbers were the last unpoliced figures on the site: '19 riyals cash on delivery'
appeared in twenty articles and nothing tied any of them to a page that says so. A table price
stands on data/price-reads.json; a charge stands on data/price_claims.json, where each entry
carries the store's own URL and the day it was read.

This fails the build when a prose number with a currency has no entry, and it names the file,
the line and the words around the number. It does not guess: a number it cannot stand on a
record is a failure, not a warning.

Allowed without an entry:
  - a price in that article's own table (the read record is its source),
  - a declared band edge from build.py PRICE_BANDS, or a band edge written in the prose,
  - a difference or a sum of two prices in that article's table,
  - a price from the table plus a registered fee.

    python3 scripts/check_price_claims.py [--root .]
"""
import argparse
import glob
import itertools
import json
import os
import re
import sys

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
CUR = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:ريال|درهم|جنيه|SAR|AED|EGP|USD|ريالاً|درهماً)", re.I)
CUR2 = re.compile(r"(?:ريال|درهم|جنيه|SAR|AED|EGP|USD)\s*(\d[\d,]*(?:\.\d+)?)", re.I)
BAND = re.compile(r"(?:بين|تحت|فوق|أقل من|أكثر من|between|under|above|over)\s+(\d[\d,]*(?:\.\d+)?)", re.I)


def f(t):
    return float(t.replace(",", ""))


def bands(root):
    p = os.path.join(root, "build.py")
    if not os.path.exists(p):
        return {}
    src = open(p, encoding="utf-8").read()
    m = re.search(r"PRICE_BANDS = \{(.*?)\n\}", src, re.S)
    out = {}
    if m:
        for slug, body in re.findall(r"'([a-z0-9-]+)': \[(.*?)\],", m.group(1), re.S):
            out[slug] = [float(x) for x in re.findall(r"\((\d+),", body)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = a.root
    cp = os.path.join(root, "data", "price_claims.json")
    claims = []
    if os.path.exists(cp):
        claims = json.load(open(cp, encoding="utf-8"))["claims"]
    registered = {f(str(c["value"])) for c in claims}
    fees = [f(str(c["value"])) for c in claims]
    band_map = bands(root)
    bad = 0
    checked = 0
    for path in sorted(glob.glob(os.path.join(root, "content", "**", "*.md"), recursive=True)):
        slug = os.path.basename(path)[:-3]
        raw = open(path, encoding="utf-8").read().translate(AR_DIGITS)
        lines = raw.split("\n")
        prices = [f(c) for c in re.findall(r"^\|\s*(\d[\d,]*(?:\.\d+)?)\s*\|", raw, re.M)]
        allowed = set(registered) | {float(x) for x in band_map.get(slug, [])}
        for x, y in itertools.permutations(prices, 2):
            allowed |= {abs(x - y), x + y}
        for p in prices:
            allowed.add(p)
            for fee in fees:
                allowed.add(p + fee)
        body_lines = [(i + 1, ln) for i, ln in enumerate(lines) if not ln.lstrip().startswith("|")]
        for m in BAND.finditer("\n".join(ln for _, ln in body_lines)):
            allowed.add(f(m.group(1)))
        checked += 1
        for lineno, ln in body_lines:
            for rx in (CUR, CUR2):
                for m in rx.finditer(ln):
                    v = f(m.group(1))
                    if any(abs(v - x) < 0.01 for x in allowed):
                        continue
                    bad += 1
                    print("FAIL: %s:%d  %s  has no source" % (os.path.relpath(path, root), lineno, m.group(0).strip()))
                    print("      ...%s..." % ln.strip()[:110])
    if bad:
        print("%d currency claim(s) in the prose stand on no record" % bad)
        print("Add each to data/price_claims.json with the store's URL and the day it was read, or remove the number.")
        return 1
    print("price claims ok: %d article file(s), %d registered claim(s), every prose figure stands on a record"
          % (checked, len(claims)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
