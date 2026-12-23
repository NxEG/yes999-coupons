#!/usr/bin/env python3
"""A specific product price does not publish until an independent reviewer passed it.

This is the SeoCraft review gate with a narrower trigger, because the two sites publish
different things. On SeoCraft a price page or a package comparison is the article; on
YES999 the article is usually a coupon code, and the store's prices move every day on
their own. Gating every price change there would stop the daily pipeline waiting for a
reviewer, so coupon content is out of scope by decision (23 Dec 2026).

What is in scope is the exception: an article that claims the price of a named product at
a named store - "سعر iPhone 17 في نون" - because that is a number checked once and then
left alone, not a code that changes with the store. It qualifies when the visible text
carries a price word, a store name and a currency amount.

The pass is keyed to a hash of the visible text, so any later edit needs a new review, and
the entry names the reviewer and the message the verdict arrived in.

What it cannot see: whether the reviewer really gave that verdict. The guard proves an
entry exists for exactly this text; the person publishing writes the entry only after the
verdict arrives through the person who asked for it.
"""
import argparse
import glob
import hashlib
import html as htmllib
import json
import os
import re
import subprocess
import sys


def _root():
    """The repo this run is about: the git top level of the working directory."""
    env = os.environ.get("REVIEW_GATE_ROOT")
    if env:
        return os.path.abspath(env)
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip()
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


ROOT = _root()
MANIFEST = os.path.join(ROOT, "review", "approved.json")

MONEY = re.compile(
    r"(?:\$|USD|SAR|EGP|﷼)\s?[\d٠-٩][\d,.٠-٩]*"
    r"|[\d٠-٩][\d,.٠-٩]*\s?(?:\$|USD|SAR|EGP|﷼|دولار|ريال|جنيه)", re.I)
PRICE_WORD = re.compile(r"سعر|بكام|price", re.I)
STORE = re.compile(r"نون|أمازون|امازون|نمشي|جرير|اكسترا|إكسترا|"
                   r"noon|amazon|namshi|jarir|extra", re.I)


def _base_ref():
    ref = (os.environ.get("BASE_REF") or "").strip()
    if ref and not re.fullmatch(r"0+", ref):
        return ref
    return None


def _reference_blob(rel, base):
    for ref in ([base] if base else ["origin/main", "HEAD"]):
        r = subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (ref, rel)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
    return None


def article_text(html):
    """The words a reader sees, with the chrome and the dates taken out."""
    html = re.sub(r"<script[^>]*application/ld\+json[^>]*>.*?</script>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<head[^>]*>.*?</head>", " ", html, flags=re.S | re.I)
    for tag in ("header", "nav", "footer"):
        html = re.sub(r"<%s[^>]*>.*?</%s>" % (tag, tag), " ", html, flags=re.S | re.I)
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    text = htmllib.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r'"dateModified"\s*:\s*"[0-9-]{10}"', "", text)


def qualifies(text):
    """A claim about the price of a named product at a named store. Returns (bool, why)."""
    money = MONEY.findall(text)
    if money and PRICE_WORD.search(text) and STORE.search(text):
        return True, "%d price(s) with a product-price claim" % len(money)
    return False, ""


def content_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_manifest():
    if not os.path.exists(MANIFEST):
        return {}
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f).get("pages", {})


def pages():
    return sorted(glob.glob(os.path.join(ROOT, "docs", "**", "*.html"), recursive=True))


def rel_path(p):
    return os.path.relpath(p, ROOT).replace(os.sep, "/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="compare against this commit instead of BASE_REF/origin/main")
    ap.add_argument("--hash", nargs="*", metavar="PAGE",
                    help="print the content hash of these pages (or every qualifying page) and exit")
    args = ap.parse_args()

    if args.hash is not None:
        targets = [os.path.join(ROOT, p) for p in args.hash] or pages()
        for p in targets:
            if not os.path.exists(p):
                print("missing:", p)
                continue
            text = article_text(open(p, encoding="utf-8").read())
            ok, why = qualifies(text)
            print("%s  %s%s" % (content_hash(text), rel_path(p), "  [%s]" % why if ok else ""))
        return 0

    base = args.base or _base_ref()
    print("comparing against %s" % (base or "origin/main"))
    manifest = load_manifest()
    needs, seen = [], 0
    for p in pages():
        rel = rel_path(p)
        text = article_text(open(p, encoding="utf-8").read())
        ok, why = qualifies(text)
        if not ok:
            continue
        prev = _reference_blob(rel, base)
        if prev is not None and article_text(prev) == text:
            continue
        seen += 1
        h = content_hash(text)
        entry = next((e for e in manifest.get(rel, [])
                      if e.get("content_sha256") == h and e.get("verdict") == "pass"
                      and e.get("reviewer") and e.get("evidence_message_id")), None)
        if entry:
            print("PASS %s - reviewed %s by %s" % (rel, entry.get("reviewed_at", "?"),
                                                   entry["reviewer"]))
        else:
            needs.append((rel, h, why))

    if needs:
        for rel, h, why in needs:
            print("FAIL: %s changed and carries %s, but no independent review passed this text"
                  % (rel, why))
            print("      record the verdict in review/approved.json with content_sha256 %s" % h)
        print("%d product-price page(s) need review before this can publish" % len(needs))
        sys.exit(1)
    print("%d product-price page(s) changed, all reviewed" % seen if seen
          else "no product-price page changed")


if __name__ == "__main__":
    main()
