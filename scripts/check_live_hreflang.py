#!/usr/bin/env python3
"""Check the ar/en pairs on the live site, not in the repo.

A pair is a relation between two pages, and the repo can be right while the live site is
wrong: on 28 Dec 2026 the Arabic article was live at 09:38 and its English mirror was not
due until 11:00. The repo said 86/86 both ways; the site had 86 Arabic pages and 85 English.

So this runs after a deploy and asks the site itself, for every page in the live sitemap:
  - if the page advertises an alternate in the other language, that URL must return 200
    and must point back (a broken or one-way pair is a FAIL);
  - if it advertises none, the page is counted as unpaired and listed (a declared gap is
    not the same as a broken link, and the two need different fixes).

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


def alts(html):
    return dict(re.findall(r'<link rel="alternate" hreflang="([a-z-]+)" href="([^"]+)"', html))


def check(url, other):
    """-> (kind, detail): kind is ok / broken / unpaired."""
    status, html = get(url)
    if status != 200:
        return ("broken", "live page returned %s" % status)
    a = alts(html)
    if other not in a:
        return ("unpaired", "no hreflang=%s alternate" % other)
    target = a[other]
    st, thtml = get(target)
    if st != 200:
        return ("broken", "alternate %s returned %s" % (target, st))
    back = alts(thtml).get("ar" if other == "en" else "en")
    if not back or back.rstrip("/") != url.rstrip("/"):
        return ("broken", "alternate does not point back (it says %s)" % back)
    return ("ok", "")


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
    if not urls:
        print("FAIL: live sitemap had no <loc> entries, so nothing was measured")
        return 1
    en = [u for u in urls if "/en/" in u]
    ar = [u for u in urls if "/en/" not in u]
    if a.limit:
        ar, en = ar[: a.limit], en[: a.limit]
    jobs = [(u, "en") for u in ar] + [(u, "ar") for u in en]
    broken, unpaired = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for (u, _), (kind, detail) in zip(jobs, ex.map(lambda j: check(*j), jobs)):
            if kind == "broken":
                broken.append((u, detail))
            elif kind == "unpaired":
                unpaired.append((u, detail))
    print("measured %d arabic + %d english live pages from the sitemap" % (len(ar), len(en)))
    if unpaired:
        print("unpaired (%d): no alternate advertised, single-language page" % len(unpaired))
        for u, _ in unpaired:
            print("  " + u)
    if broken:
        print("FAIL: %d broken or one-way pair(s)" % len(broken))
        for u, why in broken[:15]:
            print("  %s: %s" % (u, why))
        return 1
    print("no broken pairs: every advertised alternate resolves and points back")
    return 0


if __name__ == "__main__":
    sys.exit(main())
