#!/usr/bin/env python3
"""Is the live site the file main has? Byte comparison, and how far behind if not.

Publishing moved into a workflow (deploy pages) so the review gate could stand in front of
it. That fixed one failure shape and created another: if the gate blocks, or the deploy step
falls over, the site keeps serving an older version and nothing says so. A 200 from the site
proves nothing about which version answered.

  exit 0  the served page is main
  exit 1  the served page is an older commit (printed: which one, and how many commits behind)

The one-commit lag is a warning, not a failure: a deploy takes a minute, and a check that
runs while it lands should not cry wolf. Anything beyond that means a deploy did not happen.
"""
import os
import re
import subprocess
import sys
import time
import urllib.request

# what this site publishes, and from where
SITE_URL = "https://nxeg.github.io/yes999-coupons/"
SITE_PATH = "docs/index.html"
HISTORY = 40          # how far back to look for the commit the live page came from


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True)


def root():
    r = sh("git", "rev-parse", "--show-toplevel")
    return r.stdout.strip() or os.getcwd()


def norm(html):
    return re.sub(r"\s+", " ", html).strip()


def get(url, tries=2):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "check-deploy/1.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:      # noqa: BLE001 - the message is the point
            last = e
            time.sleep(2)
    raise SystemExit("could not fetch %s: %s" % (url, last))


def main():
    top = root()
    live = norm(get("%s?v=%d" % (SITE_URL, int(time.time()))))
    head = norm(open(os.path.join(top, SITE_PATH), encoding="utf-8").read())
    if live == head:
        print("OK: the live page is main (%d bytes)" % len(head))
        return 0

    shas = [l.strip() for l in sh("git", "-C", top, "log", "-n", str(HISTORY),
                                  "--format=%H", "--", SITE_PATH).stdout.splitlines() if l.strip()]
    for lag, sha in enumerate(shas):
        blob = sh("git", "-C", top, "show", "%s:%s" % (sha, SITE_PATH))
        if blob.returncode != 0:
            continue
        if norm(blob.stdout) == live:
            subject = sh("git", "-C", top, "log", "-1", "--format=%s", sha).stdout.strip()
            if lag <= 1:
                print("WARN: the live page is %d commit(s) behind main (%s %s) - a deploy may "
                      "be landing right now" % (lag, sha[:7], subject))
                return 0
            print("FAIL: the live page is %d commits behind main; the last version that reached "
                  "the site is %s (%s)" % (lag, sha[:7], subject))
            print("      main is %s; if the deploy workflow failed, the site is frozen there"
                  % sh("git", "-C", top, "rev-parse", "--short", "HEAD").stdout.strip())
            return 1
    print("FAIL: the live page matches none of the last %d commits of %s - it was not built "
          "from this history at all" % (HISTORY, SITE_PATH))
    return 1


if __name__ == "__main__":
    sys.exit(main())
