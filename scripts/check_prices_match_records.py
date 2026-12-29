#!/usr/bin/env python3
"""Every price printed on a price page must match its record, and the record must be fresh.

On 27 Dec 2026 five prices were corrected in the article text while data/price-reads.json
still held the old ones. The page then carried a number with no source behind it, which is
worse than a wrong number: nobody could tell where it came from. A reviewer found the five
by hand. This is the machine version, and it checks three things per published row:

  1. the price printed equals the price in the record for that product link;
  2. the record has a read_at, because a record with no time supports no claim;
  3. every row's price has a record, and the record is the newest read for that product.
     (How old a row may be is scripts/check_price_age.py's question, not this one.)

    python3 scripts/check_prices_match_records.py [--root .]
"""
import argparse, json, os, re, sys, glob, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from content import price_value  # noqa: E402

MONTHS = {"يناير":1,"فبراير":2,"مارس":3,"أبريل":4,"مايو":5,"يونيو":6,"يوليو":7,"أغسطس":8,
          "سبتمبر":9,"أكتوبر":10,"نوفمبر":11,"ديسمبر":12}
DATE_IN_TEXT = re.compile(r'(\d{1,2})\s+(يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر)\s+(\d{4})')


def page_date(html):
    m = re.search(r'"dateModified"\s*:\s*"(\d{4})-(\d{2})-(\d{2})"', html)
    if m:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = DATE_IN_TEXT.search(html)
    if m:
        return datetime.date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    return None


def rows(html):
    out = []
    for chunk in html.split('<tr>')[1:]:
        row = chunk.split('</tr>')[0]
        cells = re.findall(r'<td>(.*?)</td>', row, re.S)
        if len(cells) < 2:
            continue
        price = price_value(re.sub(r'<[^>]+>', '', cells[0]))
        link = re.search(r'href="(https://www\.(?:noon|namshi)\.com[^"]+)"', row)
        if price is None or not link:
            continue
        out.append((price, link.group(1)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    a = ap.parse_args()
    root = a.root
    reads = json.load(open(os.path.join(root, 'data/price-reads.json'), encoding='utf-8'))['reads']
    by_url = {}
    for r in reads:
        by_url.setdefault(r['url'], []).append(r)
    pages = sorted(glob.glob(os.path.join(root, 'docs/blog/*prices/index.html')))
    pages += sorted(glob.glob(os.path.join(root, 'docs/en/blog/*prices/index.html')))
    bad, checked = [], 0
    for f in pages:
        html = open(f, encoding='utf-8').read()
        rs = rows(html)
        if not rs:
            continue
        slug = f.split('/')[-2]
        # The page's dateModified is when its content last changed, and a price read is not
        # the only thing that changes it: on 29 Dec 2026 the pages gained a per-row read column
        # and moved to 29 while the newest read was still 28. Holding the page date to the read
        # date then failed every price page for a reason that was not a defect. Freshness is
        # now measured where it belongs, per row, in scripts/check_price_age.py.
        for price, url in rs:
            recs = by_url.get(url)
            if not recs:
                bad.append((f, 'published row %.2f has no record at all (%s)' % (price, url)))
                continue
            rec = max(recs, key=lambda r: r.get('read_at') or '')
            if not rec.get('read_at'):
                bad.append((f, 'record for %s has no read_at' % url))
                continue
            rp = price_value(str(rec.get('price', '')))
            if rp is None or abs(rp - price) > 0.005:
                bad.append((f, 'published %.2f but the record says %s (%s)'
                            % (price, rec.get('price'), url)))
                continue
            checked += 1
    if bad:
        print('FAIL: %d published price(s) do not stand on their record' % len(bad))
        for f, why in bad[:20]:
            print('  %s: %s' % (os.path.relpath(f, root), why))
        return 1
    print('prices match their records: %d row(s) across %d page(s)' % (checked, len(pages)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
