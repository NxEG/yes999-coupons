#!/usr/bin/env python3
"""After a push: wait until GitHub Pages serves the new build, and record any
non-200 window in between. Exit 1 if the site never serves the new build.

Pages rebuilds after every push. This does not make the rebuild faster; it makes
a publish that landed in a bad state loud instead of silent."""
import re, sys, time, urllib.request

BASE = 'https://nxeg.github.io/yes999-coupons'
local = re.findall(r'<loc>', open('docs/sitemap.xml', encoding='utf-8').read())
want = len(local)
commit = sys.argv[1] if len(sys.argv) > 1 else str(int(time.time()))
deadline = time.time() + int(sys.argv[2] if len(sys.argv) > 2 else 300)


def status(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'yes999-publish-check'})
        with urllib.request.urlopen(req, timeout=20) as f:
            return f.status, f.read()
    except urllib.error.HTTPError as e:
        return e.code, b''
    except Exception:
        return 0, b''


codes = []
start = time.time()
while time.time() < deadline:
    s, body = status(f'{BASE}/sitemap.xml?c={commit}')
    codes.append(s)
    if s == 200 and body.count(b'<loc>') == want:
        print(f'live after {time.time() - start:.0f}s, {want} urls, codes seen: {sorted(set(codes))}')
        break
    time.sleep(3)
else:
    print(f'NOT live after {deadline - start:.0f}s, codes seen: {sorted(set(codes))}')
    sys.exit(1)

bad = [c for c in codes if c not in (200,)]
if bad:
    print(f'WARNING: non-200 responses during the window: {bad}')
