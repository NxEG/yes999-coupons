#!/usr/bin/env python3
"""A price in the prose must be the shelf price in the table, or arithmetic on it.

Three pages shipped two prices for the same item in one day. On 31 Dec 2026 the noon small
appliance prose carried eight numbers no read record ever held (65, 133, 134, 135, 176, 409,
699, 1,268); the kids clothing prose carried 164 where the table said 156; the lego prose put
four sets in a band that holds two and named a Ferrari price that does not exist. In each case
the table had been updated and the prose had not, and the page printed both.

So the rule: every number in an article's prose that reads as a price must be one of
  - a price in that article's own table,
  - a difference or a sum of two of those prices,
  - a price plus a fee the article names (13, 15, 19, 34) or the cash-on-delivery ceiling,
  - a band edge, whether declared in build.py PRICE_BANDS or written in the prose as
    "بين X وY" / "تحت X" / "above X",
and it must NOT be a before-price from the read record: the reader pays the shelf price, and a
struck-through figure in the prose is the same defect as a wrong one.

Numbers that are not prices - a capacity ("50 ml"), a piece count ("104 pieces"), a difference
stated as one ("100 riyals lower") - are classified out here, not reported as noise.

    python3 scripts/check_body_prices.py [--root .] [--verbose]
"""
import argparse
import glob
import itertools
import json
import os
import re
import sys

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
PRICE_CTX = [
    re.compile(r"بـ\s*(\d[\d,]*(?:\.\d+)?)"),
    re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:ريال|درهم)"),
    re.compile(r"\bat\s+(\d[\d,]*(?:\.\d+)?)"),
    re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:riyals?|dirhams?)"),
]
BAND_PHRASE = [
    re.compile(r"(?:بين|تحت|فوق|أقل من|أكثر من|between|under|above|over)\s+(\d[\d,]*(?:\.\d+)?)", re.I),
    re.compile(r"(?:بين|between)\s+\d[\d,.]*\s*(?:و|and)\s*(\d[\d,]*(?:\.\d+)?)", re.I),
]
# A number followed by one of these is a capacity or a count, not a price.
NOT_A_PRICE_AFTER = re.compile(
    r"^\s*(ml|مل|ملل|GB|جيجا|TB|قطعة|قطع|pieces?|piece|واط|وات|watt|watts|W\b|L\b|لتر|litres?|liters?|"
    r"بوصة|inch|سم|cm|كجم|كيلو|غرام|gram|ريالاً أقل|درهماً أقل|riyals? lower|dirhams? lower|lower|less|أقل|أرخص)", re.I)
# "أقل بـ100 ريال" states a difference, not a price.
DIFFERENCE_BEFORE = re.compile(r"(?:أقل|أرخص|أعلى|أغلى|lower|less|higher|more)\s*(?:بـ)?\s*$", re.I)
FEES = (13, 15, 19, 34, 6500)


def f(tok):
    return float(tok.replace(",", ""))


def declared_bands(root):
    path = os.path.join(root, "build.py")
    if not os.path.exists(path):
        return {}
    src = open(path, encoding="utf-8").read()
    m = re.search(r"PRICE_BANDS = \{(.*?)\n\}", src, re.S)
    if not m:
        return {}
    out = {}
    for slug, body in re.findall(r"'([a-z0-9-]+)': \[(.*?)\],", m.group(1), re.S):
        out[slug] = [float(x) for x in re.findall(r"\((\d+),", body)]
    return out


def records(root):
    path = os.path.join(root, "data", "price-reads.json")
    if not os.path.exists(path):
        return {}
    latest = {}
    for r in json.load(open(path, encoding="utf-8"))["reads"]:
        art = r.get("article")
        if not art:
            continue
        latest.setdefault(art, {})[r["url"]] = r
    return latest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    root = a.root
    bands = declared_bands(root)
    recs = records(root)
    bad = 0
    checked = 0
    skipped = []
    for path in sorted(glob.glob(os.path.join(root, "content", "articles", "*.md"))) + \
                sorted(glob.glob(os.path.join(root, "content", "en", "articles", "*.md"))):
        slug = os.path.basename(path)[:-3]
        if slug not in bands:
            # Only an article with declared price bands is a price article. Everything else is
            # counted and named at the end: a page this guard never reads must not look like a
            # page it read and cleared.
            skipped.append(os.path.relpath(path, root))
            continue
        raw = open(path, encoding="utf-8").read().translate(AR_DIGITS)
        prices = [f(c) for c in re.findall(r"^\|\s*(\d[\d,]*(?:\.\d+)?)\s*\|", raw, re.M)]
        if len(prices) < 2:
            # Not a price article: nothing to compare against, so nothing is claimed here.
            # Said out loud rather than passed over - "no failure" on a page this guard never
            # read is not the same as a page it read and cleared.
            skipped.append(os.path.relpath(path, root))
            continue
        checked += 1
        body = "\n".join(ln for ln in raw.split("\n") if not ln.lstrip().startswith("|"))
        allowed = set(prices) | {float(x) for x in bands[slug]} | {float(x) for x in FEES}
        for x, y in itertools.permutations(prices, 2):
            allowed |= {abs(x - y), x + y}
        for p in prices:
            for fee in FEES[:4]:
                allowed.add(p + fee)
        for rx in BAND_PHRASE:
            for m in rx.finditer(body):
                allowed.add(f(m.group(1)))
        before_prices = {f(str(r["was"])) for r in recs.get(slug, {}).values()
                         if r.get("was") not in (None, "")}
        before_prices -= set(prices)
        seen = set()
        for rx in PRICE_CTX:
            for m in rx.finditer(body):
                tok = m.group(1)
                if tok in seen:
                    continue
                seen.add(tok)
                after = body[m.end():m.end() + 18]
                if NOT_A_PRICE_AFTER.match(after):
                    continue
                if DIFFERENCE_BEFORE.search(body[max(0, m.start() - 20):m.start()]):
                    continue
                v = f(tok)
                if v < 20:
                    continue
                if any(abs(v - x) < 0.01 for x in before_prices):
                    bad += 1
                    print("FAIL: %s: %s is a before-price from the record, not a shelf price"
                          % (os.path.relpath(path, root), tok))
                    continue
                if any(abs(v - x) < 0.01 for x in allowed):
                    continue
                bad += 1
                print("FAIL: %s: %s in the prose is not a price in the table or arithmetic on one"
                      % (os.path.relpath(path, root), tok))
    if bad:
        print("%d prose price(s) do not stand on the table" % bad)
        return 1
    print("body prices ok: %d price article(s), every prose price stands on its table" % checked)
    if skipped:
        print("not checked (no price table, so no price claim to compare): %d article file(s)" % len(skipped))
        if a.verbose:
            for s2 in skipped:
                print("  skipped %s" % s2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
