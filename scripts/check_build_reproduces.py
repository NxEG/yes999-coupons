#!/usr/bin/env python3
"""A build from the source must reproduce the published bytes, or fail.

Why this exists: on 27 Dec 2026 scripts/apply_prices.py wrote new prices straight into
docs/blog/noon-phone-prices/index.html and docs/blog/namshi-shoe-prices/index.html instead
of into content/articles/*.md. The site was right and the source was stale, so the next
build by anyone silently reverted the prices. Nothing caught it: every other guard reads
the built page, and the built page was the thing that was wrong.

The check is deliberately blunt. Copy the source tree, build it, and compare the result to
the docs/ that is about to be committed. Any difference is a page whose published bytes do
not come from the source, and that page will revert on the next build.

    python3 scripts/check_build_reproduces.py           # exit 1 and name the pages
"""
import os, json, shutil, subprocess, sys, tempfile, filecmp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {".git", "docs", "__pycache__", "queue"}


def copy_source(dst):
    for name in os.listdir(ROOT):
        if name in SKIP:
            continue
        src = os.path.join(ROOT, name)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dst, name), symlinks=True)
        else:
            shutil.copy2(src, os.path.join(dst, name))


def page_files(root):
    out = set()
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            out.add(os.path.relpath(os.path.join(dirpath, fn), root))
    return out


def main():
    tmp = tempfile.mkdtemp(prefix="buildcheck-")
    try:
        src = os.path.join(tmp, "src")
        os.makedirs(src)
        copy_source(src)
        # Replay the clock the committed build used (data/build_now.json, written by
        # build.py). The 48-hour price warning is computed from the wall clock, so without
        # this a rebuild hours later produces different bytes for the same source and this
        # check fails a tree that is correct - which is what happened on 1 Jan 2027.
        env = dict(os.environ)
        stamp = os.path.join(ROOT, "data", "build_now.json")
        if os.path.exists(stamp):
            try:
                env["BUILD_NOW"] = json.load(open(stamp, encoding="utf-8"))["now"]
            except (ValueError, KeyError):
                print("WARN: data/build_now.json is not readable; building with the wall clock")
        r = subprocess.run([sys.executable, "build.py"], cwd=src, capture_output=True,
                           text=True, env=env)
        if r.returncode != 0:
            print("FAIL: the build itself failed in the clean copy")
            print((r.stdout or "")[-800:])
            print((r.stderr or "")[-800:])
            return 1
        built = os.path.join(src, "docs")
        live = os.path.join(ROOT, "docs")
        b, l = page_files(built), page_files(live)
        only_built, only_live = sorted(b - l), sorted(l - b)
        differ = []
        for rel in sorted(b & l):
            if not filecmp.cmp(os.path.join(built, rel), os.path.join(live, rel), shallow=False):
                differ.append(rel)
        if not (only_built or only_live or differ):
            print("build reproduces the published bytes: %d file(s)" % len(l))
            return 0
        print("FAIL: a build from the source does not reproduce the published bytes.")
        print("      These pages would revert on the next build:")
        for rel in differ:
            print("  differs   %s" % rel)
        for rel in only_built:
            print("  unbuilt   %s" % rel)
        for rel in only_live:
            print("  unbuilt   %s" % rel)
        print("      Fix the source (content/ or data/) or rebuild; do not hand-edit docs/.")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
