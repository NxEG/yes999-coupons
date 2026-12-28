#!/usr/bin/env python3
"""Check the hreflang pairs on the live site, not in the repo.

A pair is a relationship between two pages, and the repo can be right while the live site
is wrong: on 28 Dec 2026 the Arabic article was published at 09:38 and its English mirror
was not due until 11:00, so for eighty minutes every Arabic page pointed at a URL that did
not exist. The repo said 86/86 both ways; the site could not.

So this runs after a deploy and asks the site itself:
  - does every /blog/<slug>/ advertise an en alternate, and does that URL return 200?
  - does every /en/blog/<slug>/ advertise an ar alternate, and does that URL return 200?
  - does the target point back?

    python3 scripts/check_live_hreflang.py [--base https://.../] [--limit N]
"""
import argparse, concurrent.futures, re, sys, urllib.request

SITE = "https://nxeg.github.io/yes999-coupons/"
UA = {"User-Agent": "yes999-hreflang-check/1.0"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, str(e)


def alt(html, lang):
    m = re.search(r'<link rel="alternate" hreflang="%s" href="([^"]+)"' % lang, html)
    return m.group(1) if m else None


def check(url, other):
    status, html = get(url)
    if status != 200:
        return (url, "live page returned %s" % status)
    target = alt(html, other)
    if not target:
        return (url, "no hreflang=%s alternate" % other)
    st, thtml = get(target)
    if st != 200:
        return (url, "alternate %s returned %s" % (target, st))
    back = alt(thtml, "ar" if other == "en" else "en")
    if not back or back.rstrip("/") != url.rstrip("/"):
        return (url, "alternate does not point back (it says %s)" % back)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=SITE)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    st, sm = get(a.base + "sitemap.xml?c=hreflang")
    if st != 200:
        print("FAIL: live sitemap returned %s" % st)
        return 1
    urls = re.findall(r"<loc>([^<]+)</loc>", sm)
    ar = [u for u in urls if re.search(r"/blog/[a-z0-9-]+/$", u)]
    en = [u for u in urls if "/en/blog/" in u]
    if a.limit:
        ar, en = ar[: a.limit], en[: a.limit]
    jobs = [(u, "en") for u in ar] + [(u, "ar") for u in en]
    bad = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(lambda j: check(*j), jobs):
            if res:
                bad.append(res)
    if bad:
        print("FAIL: %d live page(s) do not have a working pair" % len(bad))
        for u, why in bad[:15]:
            print("  %s: %s" % (u, why))
        return 1
    print("live hreflang ok: %d arabic + %d english pages, every pair resolves both ways"
          % (len(ar), len(en)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
