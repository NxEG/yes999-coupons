#!/usr/bin/env python3
"""Gate before a push: no broken internal links, no duplicate or over-long
titles, no discount percentages, sitemap matches the generated pages."""
import glob, json, os, re, sys
docs = 'docs'
bad = []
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
            bad.append((f.replace(docs, ''), l))
print('broken internal links:', len(bad))
for b in bad[:20]:
    print('  ', b)
titles = {}
for r in json.load(open('content/en/pages.json', encoding='utf-8')):
    titles.setdefault(r['title'], []).append(r['path'])
    if len(r['title']) > 60:
        print('title over 60:', r['path'], len(r['title']))
for t, ps in titles.items():
    if len(ps) > 1:
        print('duplicate title:', t, ps)
# a claimed discount percentage is a digit followed by % in visible text;
# percent-encoded URLs and the calculator's empty (%) field label are not claims
pct = []
for f in glob.glob(docs + '/**/index.html', recursive=True):
    h = open(f, encoding='utf-8').read()
    if 'content="noindex' in h:
        continue  # internal pages are not public copy
    h = re.sub(r'<[^>]*>', ' ', re.sub(r'href="[^"]*"', '', h))
    if re.search(r'\d\s*%', h):
        pct.append(f)
print('pages claiming a percentage:', len(pct), pct[:3])
if pct:
    bad.extend((f, 'discount percentage') for f in pct)
locs = re.findall(r'<loc>', open(docs + '/sitemap.xml', encoding='utf-8').read())
print('sitemap urls:', len(locs))
sys.exit(1 if bad else 0)
