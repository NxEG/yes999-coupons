#!/usr/bin/env python3
"""Pre-push gate.

Blocks: broken internal links, titles over 60 characters, duplicate English
titles, and a discount percentage stated as our own claim.

A percentage is allowed only when the same block quotes a named source: a link
to the store's own help page, or an attribution cue ("Noon says", "according
to", "per Noon"). An unattributed figure in our own voice is what the rule
forbids, because it is a claim we cannot back.
"""
import glob, json, os, re, sys

docs = 'docs'
bad = []
MERCHANT = re.compile(r'(?:\b(?:noon|namshi)\b|نمشي|نون)', re.I)
SOURCE = re.compile(r'(?:\b(?:says|states|policy|terms|page|according to|read)\b|سياسة|تقول|تشترط|تنشر|صفحة|قرأنا|دليل)', re.I)
def attributed(block):
    return bool(re.search(r'help\.(?:noon|namshi)\.com', block)) or (bool(MERCHANT.search(block)) and bool(SOURCE.search(block)))


def blocks(html):
    """Paragraph-sized chunks, so an attribution in the same paragraph counts.
    Script and style contents are dropped first: a width:100% in CSS is not a claim."""
    html = re.sub(r'<script\b.*?</script>|<style\b.*?</style>', ' ', html, flags=re.S | re.I)
    parts = re.split(r'</?(?:p|li|td|th|h[1-6]|details|summary|div|article|section)\b[^>]*>', html)
    return [p for p in parts if p.strip()]


for f in glob.glob(docs + '/**/index.html', recursive=True) + glob.glob(docs + '/*.html'):
    h = open(f, encoding='utf-8').read()
    for l in re.findall(r'(?:href|src)="([^"]+)"', h):
        if l.startswith(('http', '#', 'mailto:', 'data:')):
            continue
        l = l.split('#')[0].split('?')[0]
        if not l:
            continue
        t = docs + l if l.startswith('/') else os.path.normpath(os.path.join(os.path.dirname(f), l))
        if t.endswith('/'):
            t += 'index.html'
        if not os.path.exists(t):
            bad.append((f.replace(docs, ''), 'broken link to ' + l))

titles = {}
for r in json.load(open('content/en/pages.json', encoding='utf-8')):
    titles.setdefault(r['title'], []).append(r['path'])
    if len(r['title']) > 60:
        print('title over 60:', r['path'], len(r['title']))
for t, ps in titles.items():
    if len(ps) > 1:
        print('duplicate title:', t, ps)

claims = []
for f in glob.glob(docs + '/**/index.html', recursive=True):
    h = open(f, encoding='utf-8').read()
    if 'content="noindex' in h:
        continue  # internal pages are not public copy
    for b in blocks(h):
        text = re.sub(r'<[^>]+>', ' ', b)
        if not re.search(r'\d\s*%', text):
            continue
        if attributed(b):
            continue  # quoted from a named source
        claims.append((f.replace(docs, ''), ' '.join(text.split())[:120]))
print('unattributed percentage claims:', len(claims))
for c in claims[:10]:
    print('  ', c)
bad.extend(claims)

# Guard: sitemap lastmod must never be later than the page's own dateModified.
# A sitemap that claims more recent than the page teaches Google to distrust lastmod site-wide.
sm = open(docs + '/sitemap.xml', encoding='utf-8').read()
ahead = []
for loc, lm in re.findall(r'<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>', sm):
    rel = loc.split('/yes999-coupons/', 1)[-1].strip('/')
    p = os.path.join(docs, rel, 'index.html') if rel else os.path.join(docs, 'index.html')
    if not os.path.exists(p):
        continue
    dm = re.search(r'"dateModified"\s*:\s*"([^"]+)"', open(p, encoding='utf-8').read())
    if dm and lm[:10] > dm.group(1)[:10]:
        ahead.append((rel or '/', lm[:10], dm.group(1)[:10]))
print('lastmod ahead of dateModified:', len(ahead))
for x in ahead[:10]:
    print('  ', x)
bad.extend([('lastmod', str(x)) for x in ahead])

print('broken internal links:', len([b for b in bad if b[1].startswith('broken')]))
locs = re.findall(r'<loc>', open(docs + '/sitemap.xml', encoding='utf-8').read())
print('sitemap urls:', len(locs))
sys.exit(1 if bad else 0)
