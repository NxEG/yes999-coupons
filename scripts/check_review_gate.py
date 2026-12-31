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

The pass is keyed to what the page CLAIMS, not to its bytes. A read date is not a claim:
on 31 Dec 2026 the gate keyed on file_sha256, so re-reading five rows - not one price
moved - opened a new review round, and the writer's rational response was to defer the
reads and let the prices age. A gate that punishes fresh data gets stale data.

So claim_sha256 excludes when a number was read and includes what the number is:
the article words, the price cells, and the structured data, with every date field
stripped. A date-only change passes with a line in the log saying the earlier verdict
still stands; a price or a word still needs a new review. The hash of the visible text is printed next to it so a reviewer can
tell a wording change from a structural one; it does not open the gate. The entry names
the reviewer and the message the verdict arrived in.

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

# The English pages spell the currency out - "4,489 riyals", "13 dirhams" - and until
# 27 Dec 2026 those words were missing here, so every /en/ price page was out of scope and
# published with no review at all while its Arabic twin waited for one.
MONEY = re.compile(
    r"(?:\$|USD|SAR|EGP|AED|﷼)\s?[\d٠-٩][\d,.٠-٩]*"
    r"|[\d٠-٩][\d,.٠-٩]*\s?(?:\$|USD|SAR|EGP|AED|﷼|دولار|ريال|درهم|جنيه|ريالاً|درهماً|riyals?|dirhams?)", re.I)
PRICE_WORD = re.compile(r"سعر|بكام|price", re.I)
# A fee is not a product price. On 23 Dec 2026 this gate stopped six pages that were all
# shipping, delivery, cash-on-delivery and checkout-total pages: the store's fee is not the
# price of a named product, and a gate that blocks the daily fee work is a gate that gets
# removed instead of respected. The fee rule is the ordinary one: source and reading date
# in the same paragraph.
FEE_WORD = re.compile(r"شحن|توصيل|رسوم|دفع عند الاستلام|جمرك|"
                      r"shipping|delivery|fee|fees|\bcod\b|cash on delivery|"
                      r"threshold|duty|customs|checkout", re.I)
# "سعر الشحن" and "price of delivery" are fees that carry a price word. They are removed as
# a unit, before the fee words are removed, or the price word would survive on its own and
# turn a shipping fee into a product price.
FEE_PRICE = re.compile(r"(?:سعر|بكام|price(?:\s+of)?)\s*(?:ال)?"
                       r"(?:شحن|توصيل|رسوم|shipping|delivery|fee|fees)", re.I)
STORE = re.compile(r"نون|أمازون|امازون|نمشي|جرير|اكسترا|إكسترا|"
                   r"noon|amazon|namshi|jarir|extra", re.I)


def _base_ref():
    ref = (os.environ.get("BASE_REF") or "").strip()
    if ref and not re.fullmatch(r"0+", ref):
        return ref
    return None


def _reference_blob(rel, base):
    """The page's bytes at the base commit, or None when the base does not have it.

    Bytes, not text: a price can move inside JSON-LD offers without one visible character
    changing, and a change test that reads the visible text cannot see it. On 27 Dec 2026
    that made the gate answer "no product-price page changed" for exactly the edit it
    exists to stop.
    """
    for ref in ([base] if base else ["origin/main", "HEAD"]):
        r = subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (ref, rel)],
                           capture_output=True)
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
    # When a number was read is not part of what the page claims. The per-row read column
    # and the page's own "last updated" stamps move on every re-read without a price or a
    # word changing; keying the claim on them made fresh data cost a review round.
    html = re.sub(r"<t[dh][^>]*>\s*(?:آخر قراءة|آخر تحقق من السعر|Last read|Price last checked)"
                  r"[^<]*</t[dh]>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<bdi[^>]*>[^<]*\d{4}[^<]*</bdi>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    text = htmllib.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r'"dateModified"\s*:\s*"[0-9-]{10}"', "", text)


def qualifies(text):
    """A claim about the price of a named product at a named store. Returns (bool, why).

    Judged sentence by sentence, so a page that states a product price and, elsewhere, a
    shipping fee still counts on the product price, and a page that only states fees does
    not count at all.
    """
    hits = 0
    for sentence in re.split(r"[.!?؟\n]+", text):
        if not sentence.strip():
            continue
        # take the fees out, then ask whether what is left states a product price
        rest = FEE_PRICE.sub(" ", sentence)
        rest = FEE_WORD.sub(" ", rest)
        if PRICE_WORD.search(rest) and STORE.search(rest) and MONEY.search(rest):
            hits += 1
    if hits:
        return True, "%d product-price sentence(s)" % hits
    return False, ""


LD = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)


def claim_hash(page):
    """What the page claims: the reader-visible article words plus its structured data.

    Chrome is not part of the claim. On 28 Dec 2026 the site footer started printing the
    site's own date instead of a literal, which changed the bytes of all 222 pages and
    re-opened the gate on twelve price pages nobody had touched - the same trap as a guard
    that blocks a correct date fix. A footer date tells no one a new price.

    Structured data stays inside the claim on purpose: a price can move inside offers.price
    with no visible character changing, and that must still need a review.
    """
    html = page.decode("utf-8") if isinstance(page, bytes) else page
    ld = []
    for m in LD.findall(html):
        block = m.strip()
        # datePublished and dateModified are stamps, not claims; every rebuild moves them.
        block = re.sub(r'"date(?:Published|Modified)"\s*:\s*"[^"]*"', '"date":""', block)
        ld.append(block)
    parts = [article_text(html)] + ld
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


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



def prices_on_record(html):
    """Does every price this page prints stand on a record in data/price-reads.json?

    The gate used to be the only thing standing between a price page and the reader. Since
    29 Dec 2026 it is not alone: scripts/check_prices_match_records.py compares every printed
    row with its newest recorded read and fails on one disagreement, and
    scripts/check_price_age.py fails a row that is too old or carries no read time. Two gates
    asking the same question gave one red and one green on the same page and stopped the site
    for a day, so the split is now explicit:

      first publication of a price claim, or a price with no record  -> a person reviews it
      a page that was reviewed once and whose rows all have records  -> the record is the gate

    A page with no entry at all in the manifest still needs its first review.
    """
    path = os.path.join(ROOT, "data", "price-reads.json")
    if not os.path.exists(path):
        return False, "no price record"
    newest = {}
    for r in json.load(open(path, encoding="utf-8"))["reads"]:
        if not r.get("price"):
            continue
        prev = newest.get(r["url"])
        if prev is None or (r.get("date") or "") >= (prev.get("date") or ""):
            newest[r["url"]] = r
    recorded = {}
    for url, r in newest.items():
        try:
            recorded[url] = float(str(r["price"]).replace(",", ""))
        except ValueError:
            recorded[url] = None
    priced = 0
    for row in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        cells = re.findall(r"<td>(.*?)</td>", row, re.S)
        if not cells:
            continue
        first = re.sub(r"<[^>]+>", "", cells[0]).strip()
        if not re.fullmatch(r"[\d,]+(\.\d+)?", first):
            continue
        m = re.search(r'href="(https://www\.(?:noon|namshi)\.com[^"]+)"', row)
        if not m:
            return False, "row %s has no product link" % first
        if m.group(1) not in recorded:
            return False, "row %s has no record" % first
        # Having a record is not the same as agreeing with it. On 29 Dec 2026 this check asked
        # only whether the product had a record, so a row edited to 979 while the record said
        # 929 was still counted as covered and the gate waved it through.
        want = recorded[m.group(1)]
        if want is not None and abs(float(first.replace(",", "")) - want) > 0.005:
            return False, "row %s disagrees with its record (%s)" % (first, want)
        priced += 1
    if priced < 3:
        return False, "no price table"
    return True, "%d row(s) all on record" % priced



def price_fingerprint(page):
    """The prices this page states, found by where they live - not by reading the prose.

    The gate used to decide "did the claim change" by hashing the whole article text, so it saw
    a price change by accident: change 929 to 979 and the text differs, but change it in a way
    the text extraction flattens - a space, a different thousands separator, a number inside a
    sentence - and the same edit could pass. On 29 Dec 2026 a test that changed 929 to 979 was
    reported as "no claim changed", which is the guard not knowing what it measures.

    A price on this site lives in exactly two places, and both are known:
      - the first cell of a table row that links a product page (the shelf price a reader sees);
      - offers.price inside the JSON-LD.
    This returns {(product or '@jsonld', value)} so a change in either place is a change in the
    claim, and a change anywhere else is not.
    """
    html = page.decode("utf-8") if isinstance(page, bytes) else page
    out = set()
    for row in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        cells = re.findall(r"<td>(.*?)</td>", row, re.S)
        if not cells:
            continue
        first = re.sub(r"<[^>]+>", "", cells[0]).strip()
        if not re.fullmatch(r"[\d,]+(\.\d+)?", first):
            continue
        link = re.search(r'href="(https://www\.(?:noon|namshi)\.com[^"]+)"', row)
        key = link.group(1) if link else "@row:%s" % first
        out.add((key, re.sub(r"[,\s]", "", first)))
    for block in LD.findall(html):
        for m in re.finditer(r'"price"\s*:\s*"?([0-9.]+)"?', block):
            out.add(("@jsonld", m.group(1)))
    return out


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
            raw = hashlib.sha256(open(p, "rb").read()).hexdigest()
            print("%s  %s%s" % (content_hash(text), rel_path(p), "  [%s]" % why if ok else ""))
            print("   file_sha256 %s  (%d bytes)" % (raw, os.path.getsize(p)))
        return 0

    base = args.base or _base_ref()
    print("comparing against %s" % (base or "origin/main"))
    manifest = load_manifest()
    # A verdict is only a verdict if someone other than the writer gave it, and no hash can
    # tell you who wrote a line in this repo: on 31 Dec 2026 a test that moved a price and
    # appended a matching entry passed this gate, because the manifest sits in the same repo
    # the writer can push to. Prevention is `review/` under CODEOWNERS so only the person who
    # asked for the review can merge an entry. This is the detection beside it: every entry
    # added since the base is printed, so a self-written pass is at least loud.
    prev_manifest = _reference_blob("review/approved.json", base)
    if prev_manifest:
        try:
            before = json.loads(prev_manifest.decode("utf-8")).get("pages", {})
        except ValueError:
            before = {}
        added = []
        for rel, entries in manifest.items():
            old_keys = {(e.get("claim_sha256"), e.get("file_sha256")) for e in before.get(rel, [])}
            for e in entries:
                if (e.get("claim_sha256"), e.get("file_sha256")) not in old_keys:
                    added.append((rel, e.get("reviewer", "?"), e.get("reviewed_at", "?")))
        for rel, who, when in added:
            print("NEW VERDICT %s by %s at %s" % (rel, who, when))
    needs, seen = [], 0
    for p in pages():
        rel = rel_path(p)
        text = article_text(open(p, encoding="utf-8").read())
        ok, why = qualifies(text)
        if not ok:
            continue
        raw = open(p, "rb").read()
        prev = _reference_blob(rel, base)
        # Unchanged means the claim is unchanged, not the bytes: a site-wide footer date
        # rewrites every page without changing what any of them says about a price.
        # The claim changed when a price moved where prices live, or when the words around it
        # did. Both are checked, and the price check is the one that cannot be fooled by
        # formatting.
        prices_now, prices_prev = price_fingerprint(raw), (price_fingerprint(prev) if prev is not None else set())
        if prev is not None and claim_hash(prev) == claim_hash(raw) and prices_now == prices_prev:
            continue
        if prev is not None and prices_now != prices_prev:
            moved = sorted(prices_now ^ prices_prev)
            print("PRICE %s: %s" % (rel, ", ".join("%s %s" % (k.split('/')[-2] if k.startswith('http') else k, v)
                                                   for k, v in moved[:6])))
        seen += 1
        h = content_hash(text)
        raw_h = hashlib.sha256(raw).hexdigest()
        # A reviewer who hashes the file itself gets a different digest from one who hashes
        # the text the gate reads, and on 27 Dec 2026 that cost a review round: the sizes
        # matched to the byte while the hashes could not. Either digest proves the same
        # bytes, so a verdict recorded against either one counts.
        # The verdict must be against the file's bytes, never against the visible text:
        # a price can move inside JSON-LD offers or og:description without one visible
        # character changing, so a text-only signature would wave a hidden price change
        # through. The text hash is printed so a reviewer can see whether the change was
        # wording or structure; it is not a key that opens this gate.
        # A pass is recorded against what the page CLAIMS, not against the bytes around it:
        # the footer prints a site date, so a chrome edit rewrote all twelve price pages and
        # threw away twelve signatures that were still true (28 Dec 2026). claim_hash covers
        # the article text and the JSON-LD, so a price moving inside offers.price still
        # changes it. The old file/content keys keep working, so no verdict is lost.
        claim_h = claim_hash(raw)
        same_bytes = [e for e in manifest.get(rel, [])
                      if (e.get("file_sha256") or e.get("content_sha256")) == raw_h
                      or e.get("claim_sha256") == claim_h]
        entry = next((e for e in same_bytes
                      if e.get("verdict") == "pass"
                      and e.get("reviewer") and e.get("evidence_message_id")), None)
        if not entry and manifest.get(rel):
            covered, why_covered = prices_on_record(raw.decode("utf-8"))
            if covered:
                # The record proves the numbers; it does not prove that anyone read them.
                # Until 30 Dec 2026 this branch passed the page, so a signature and the
                # record were two keys to one door and the weaker one decided. The record is
                # now evidence beside the signature, and the signature is the requirement.
                print("FAIL: %s changed and %s, but no signature covers this claim"
                      % (rel, why_covered))
                needs.append((rel, content_hash(text), raw_h, why_covered, "the rows are on record"))
                continue
        if entry:
            print("PASS %s - reviewed %s by %s" % (rel, entry.get("reviewed_at", "?"),
                                                   entry["reviewer"]))
        else:
            # Say what is actually wrong with the entry that matches these bytes. A message
            # reading "no review passed this text" when a review does exist and is missing a
            # field sends the reader looking for a review they already have.
            missing = ""
            passed = [e for e in same_bytes if e.get("verdict") == "pass"]
            if passed:
                gaps = [f for f in ("reviewer", "evidence_message_id") if not passed[0].get(f)]
                missing = ("a review entry matches these bytes but is missing %s"
                           % " and ".join("`%s`" % g for g in gaps))
            elif same_bytes:
                missing = ("an entry matches these bytes but its verdict is %r, not 'pass'"
                           % same_bytes[0].get("verdict"))
            needs.append((rel, h, raw_h, why, missing))

    if needs:
        for rel, h, raw_h, why, missing in needs:
            print("FAIL: %s changed and carries %s, but no independent review passed this claim"
                  % (rel, why))
            if missing:
                print("      %s" % missing)
            print("      content_sha256 (the visible text the gate reads): %s" % h)
            print("      file_sha256    (the raw bytes on disk):             %s" % raw_h)
        print("%d product-price page(s) need review before this can publish" % len(needs))
        sys.exit(1)
    # The gate opens on what the page CLAIMS (article text plus JSON-LD), so a footer or nav
    # edit that leaves the claim alone passes. Saying "no product-price page changed" over a
    # file that did change is the wrong words over a right answer.
    print("%d product-price page(s) changed, all reviewed" % seen if seen
          else "no product-price claim changed")


if __name__ == "__main__":
    main()
