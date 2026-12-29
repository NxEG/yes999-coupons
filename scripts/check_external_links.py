"""Ask each external domain we link to once, and record what it answers.

One HEAD per domain, not per link: on 26 Dec 2026 the built site carried hundreds of
external hrefs spread over a few dozen domains, and hammering a store with hundreds of
requests from a CI runner is how a site gets blocked. The list is capped and spaced, and
a domain that fails is reported rather than retried.

Exit 1 only when more than half the domains fail, because a single 403 from a store that
does not like bots is a fact to record, not a broken build.
"""
import collections
import glob
import os
import re
import sys
import time
import urllib.request
import urllib.error

ROOT = "docs"
SITE = "https://nxeg.github.io/yes999-coupons"
MAX_DOMAINS = int(os.environ.get("MAX_DOMAINS", "50"))
PAUSE = 2.0
UA = "Mozilla/5.0 (compatible; YES999 link check)"


def external_urls():
    urls = set()
    for p in glob.glob(ROOT + "/**/*.html", recursive=True):
        try:
            html = open(p, encoding="utf-8").read()
        except Exception:
            continue
        for u in re.findall(r'href="(https?://[^"#]+)', html):
            if not u.startswith(SITE):
                urls.add(u)
    return urls


def head(url):
    """HEAD first; if that fails, one GET. Store pages often refuse HEAD outright, and a
    refused method is not a dead link."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except urllib.error.HTTPError as e:
        if e.code < 400:
            return e.code
        first = e.code
    except Exception:
        first = None
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:
        return first or type(e).__name__


def verdict_for(code):
    """gone, blocked or ok - three answers, not two.

    A store that refuses datacentre traffic with 403 is not a dead link: on 29 Dec 2026 a
    Lancet source answered 403 to every request from here and opened normally in a browser.
    Only 404 and 410 say the page is gone; everything else that is not a 2xx says we could
    not see it.
    """
    if isinstance(code, int) and code < 400:
        return "ok"
    if code in (404, 410):
        return "gone"
    return "blocked"


def main():
    urls = external_urls()
    by_domain = collections.defaultdict(list)
    for u in urls:
        by_domain[re.sub(r"^https?://([^/]+).*$", r"\1", u)].append(u)
    domains = sorted(by_domain)[:MAX_DOMAINS]
    gone = blocked = 0
    for i, d in enumerate(domains):
        code = head(by_domain[d][0])
        verdict = verdict_for(code)
        print("%-32s %-14s %-8s %s" % (d, code, verdict, by_domain[d][0]))
        if verdict == "gone":
            gone += 1
        elif verdict == "blocked":
            blocked += 1
        if i < len(domains) - 1:
            time.sleep(PAUSE)
    print("external domains checked: %d · gone: %d · blocked: %d · links seen: %d"
          % (len(domains), gone, blocked, len(urls)))
    if blocked:
        print("blocked is not gone: a 403/429/5xx or a timeout means we could not see the "
              "domain, so it says nothing about the link. Check those in a browser.")
    return 1 if domains and gone > len(domains) / 2 else 0


if __name__ == "__main__":
    sys.exit(main())
