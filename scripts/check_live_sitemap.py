"""After a deploy: is the live sitemap the one we just built?

On 24 Dec 2026 the live sitemap briefly served another site's file (820 KB, 6,673
URLs, all from a sibling Pages project) before correcting itself. A crawler that
fetched in that window saw a sitemap for the wrong site. One fetch right after the
deploy catches it; a second after 60 seconds tells a slow edge apart from a real
mix-up. Three attempts, then it fails the job.
"""
import os
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
SITE = "https://nxeg.github.io/yes999-coupons/"


def locs(text):
    root = ET.fromstring(text)
    return {e.text.strip() for e in root.iter(NS + "loc") if e.text}


def main():
    url, local = sys.argv[1], sys.argv[2]
    pause = int(os.environ.get("CHECK_SITEMAP_SLEEP", "60"))
    want = locs(open(local, encoding="utf-8").read())
    bad_local = sorted(u for u in want if not u.startswith(SITE))
    if bad_local:
        print("FAIL: the built sitemap carries %d URL(s) outside %s, for example %s"
              % (len(bad_local), SITE, bad_local[0]))
        return 1
    last = ""
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
            got = locs(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
            # A count is not enough: on 24 Dec 2026 our path briefly served a sibling
            # project's sitemap. A file full of another site's URLs must fail here even
            # if its size happened to match, so every URL is checked for our prefix.
            foreign = sorted(u for u in got if not u.startswith(SITE))
            if foreign:
                print("FAIL: the live sitemap carries %d URL(s) outside %s, for example %s"
                      % (len(foreign), SITE, foreign[0]))
                return 1
            if got == want:
                print("live sitemap matches the build: %d urls (attempt %d)" % (len(want), attempt))
                return 0
            last = "attempt %d: live has %d urls, build has %d; missing %d, unexpected %d" % (
                attempt, len(got), len(want), len(want - got), len(got - want))
            print(last)
        except Exception as e:
            last = "attempt %d: %s" % (attempt, e)
            print(last)
        if attempt < 3:
            time.sleep(pause)
    print("FAIL: the live sitemap is not the one this build produced. " + last)
    return 1


if __name__ == "__main__":
    sys.exit(main())
