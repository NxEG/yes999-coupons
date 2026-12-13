#!/usr/bin/env python3
"""After a push: wait until GitHub Pages serves the new build, and record every
status code seen in between.

Why: Pages rebuilds after every push, and during the rebuild a file can 404 for
about two minutes, longer on a large push. A fetch that lands in that window is
logged by Google as "could not fetch" and is not retried promptly. So a sitemap
is never submitted or judged until this step has passed, and never sooner than
10 minutes after the push that changed it.

usage: python3 wait_live.py <short-commit> [timeout-seconds] [extra-path-to-poll ...]

A push that only changes images or a single page leaves the sitemap and the
homepage byte-identical, so pass one of the changed paths as an extra argument
and it is hashed too.
exit 0 = live, exit 1 = never served the new build
"""
import hashlib, os, re, sys, time, urllib.error, urllib.request

BASE = 'https://nxeg.github.io/yes999-coupons'
PUSH_AT = time.time()
local = open('docs/sitemap.xml', 'rb').read()
want = hashlib.sha256(local).hexdigest()
want_n = local.count(b'<loc>')
# second sentinel: a content-only push leaves the sitemap byte-identical, so the
# homepage has to be checked too or this returns "live" without waiting at all
home_local = open('docs/index.html', 'rb').read()
want_home = hashlib.sha256(home_local).hexdigest()
commit = sys.argv[1] if len(sys.argv) > 1 else str(int(time.time()))
deadline = PUSH_AT + int(sys.argv[2] if len(sys.argv) > 2 else 600)


def get(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'yes999-publish-check'})
        with urllib.request.urlopen(req, timeout=20) as f:
            return f.status, f.read()
    except urllib.error.HTTPError as e:
        return e.code, b''
    except Exception:
        return 0, b''


extra = [(p, hashlib.sha256(open('docs' + p + 'index.html', 'rb').read()).hexdigest())
         for p in sys.argv[3:] if os.path.exists('docs' + p + 'index.html')]
codes = []
while time.time() < deadline:
    s, body = get(f'{BASE}/sitemap.xml?c={commit}')
    codes.append(s)
    hs, hbody = get(f'{BASE}/?c={commit}')
    codes.append(hs)
    extra_ok = True
    for p, wantp in extra:
        ps, pbody = get(f'{BASE}{p}?c={commit}')
        codes.append(ps)
        if ps != 200 or hashlib.sha256(pbody).hexdigest() != wantp:
            extra_ok = False
            break
    if s == 200 and hashlib.sha256(body).hexdigest() == want and hs == 200 and hashlib.sha256(hbody).hexdigest() == want_home and extra_ok:
        print(f'live after {time.time() - PUSH_AT:.0f}s, {want_n} urls, status codes seen: {sorted(set(codes))}')
        break
    time.sleep(3)
else:
    print(f'NOT live after {deadline - PUSH_AT:.0f}s, status codes seen: {sorted(set(codes))}')
    sys.exit(1)

bad = [c for c in codes if c != 200]
if bad:
    print(f'WARNING: non-200 responses during the rebuild window: {bad}')
else:
    print('no non-200 responses during the rebuild window')
safe = time.strftime('%H:%M', time.localtime(PUSH_AT + 600))
print(f'sitemap may be submitted or judged from {safe} (10 minutes after this push), never before')
