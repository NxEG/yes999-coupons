#!/usr/bin/env python3
"""Give every sitemap page a WebPage dateModified taken from its own history.

Why: check_sitemaps only asks freshness questions about pages that carry a date, so a
page without one sits outside the question. On yes999-coupons that was 42 of 195 - the
home page, the hubs, the store pages and every /en/ page.

The date is the last commit whose visible content differs from its parent's: not today,
not the newest commit's date, and not a rebuild that only moved a date stamp.

  python3 scripts/backfill_webpage.py --dry-run
  python3 scripts/backfill_webpage.py
"""
import argparse, html as htmllib, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = "https://nxeg.github.io/yes999-coupons"
DATE_FILE = os.path.join(ROOT, "data", "page_dates.json")

def sh(*a):
    return subprocess.run(a, cwd=ROOT, capture_output=True, text=True)

def visible(h):
    h = re.sub(r"<script[^>]*application/ld\+json[^>]*>.*?</script>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<head[^>]*>.*?</head>", " ", h, flags=re.S | re.I)
    for tag in ("header", "nav", "footer"):
        h = re.sub(r"<%s[^>]*>.*?</%s>" % (tag, tag), " ", h, flags=re.S | re.I)
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S | re.I)
    t = htmllib.unescape(re.sub(r"<[^>]+>", " ", h))
    return re.sub(r"\s+", " ", t).strip()

def last_content_date(rel):
    shas = [l for l in sh("git", "log", "-n", "60", "--format=%H", "--", rel).stdout.split() if l]
    if not shas:
        return None
    for sha in shas:
        cur = sh("git", "show", "%s:%s" % (sha, rel))
        if cur.returncode != 0:
            continue
        prev = sh("git", "show", "%s^:%s" % (sha, rel))
        if prev.returncode != 0:
            return sh("git", "log", "-1", "--format=%cs", sha).stdout.strip()
        if visible(cur.stdout) != visible(prev.stdout):
            return sh("git", "log", "-1", "--format=%cs", sha).stdout.strip()
    return sh("git", "log", "-1", "--format=%cs", shas[-1]).stdout.strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    sm = open(os.path.join(ROOT, "docs", "sitemap.xml"), encoding="utf-8").read()
    dates = json.load(open(DATE_FILE, encoding="utf-8"))
    todo = []
    for loc in re.findall(r"<loc>([^<]+)</loc>", sm):
        rel = loc.replace(DOMAIN + "/", "") or "index.html"
        if rel.endswith("/"):
            rel += "index.html"
        elif not rel.endswith(".html"):
            rel += ".html"
        path = os.path.join(ROOT, "docs", rel)
        if not os.path.isfile(path):
            print("NOFILE", rel); continue
        if '"dateModified"' in open(path, encoding="utf-8").read():
            continue
        key = rel[:-len("index.html")] if rel.endswith("index.html") else rel
        if not key:
            key = ""
        todo.append((loc, rel, "docs/" + rel, key))
    print("%d page(s) to date" % len(todo))
    for loc, rel, gitrel, key in todo:
        d = last_content_date(gitrel)
        if not d:
            print("SKIP %s - no history" % rel); continue
        if args.dry_run:
            print("WOULD %-40s key=%-24s %s" % (rel, key, d)); continue
        rec = dates.get(key) or {}
        rec["d"] = d
        rec.setdefault("h", None)
        dates[key] = rec
    if not args.dry_run:
        json.dump(dates, open(DATE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
        print("wrote %s" % DATE_FILE)

if __name__ == "__main__":
    main()
