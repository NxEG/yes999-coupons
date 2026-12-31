#!/usr/bin/env python3
"""The record on disk must be the record the repo will publish.

Why this exists
On 31 Dec 2026 `refresh_prices.py --record` printed "recorded 5 read(s)" and
returned 0. It had written data/price-reads.json in the working tree, and nothing
was committed: the repo's copy still ended on 30 December, the pages were rebuilt
from the old record, and the day's five reads existed on one machine only. Every
guard that ran passed, because every guard reads the file in front of it. None of
them asked whether that file was the one the site would be built from.

A guard inside the file cannot see the boundary between the file and the repo.
This one sits on that boundary.

What it asserts
Before a deploy, `git status --porcelain` must report nothing under the watched
paths. Any uncommitted change there means the bytes about to be published are not
the bytes anyone reviewed - and a review hash taken from a working tree is not the
hash the gate will see for the commit.

It deliberately does not compare dates or counts. A record can be internally
perfect and still be uncommitted; that is exactly the failure it is here for.

Usage
    python3 scripts/check_worktree_clean.py
    python3 scripts/check_worktree_clean.py --path data --path docs
    python3 scripts/check_worktree_clean.py --self-test

Exit codes: 0 clean, 1 dirty, 2 usage or git error.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCHED = ("data", "docs")


def git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True)


def dirty_paths(root, watched):
    """Every changed or untracked path under the watched trees, as git reports it."""
    r = git(root, "status", "--porcelain", "--untracked-files=all", "--", *watched)
    if r.returncode != 0:
        raise RuntimeError("git status failed: %s" % (r.stderr.strip() or r.stdout.strip()))
    out = []
    for line in r.stdout.splitlines():
        if not line.strip():
            continue
        # porcelain v1: two status columns, a space, then the path
        out.append((line[:2], line[3:].strip()))
    return out


def self_test():
    """Both directions. A guard that only ever passes is not a guard."""
    tmp = tempfile.mkdtemp(prefix="wtclean-")
    ok = True
    try:
        r = git(tmp, "init", "-q")
        if r.returncode != 0:
            print("self-test: cannot init a repo: %s" % r.stderr.strip())
            return 2
        git(tmp, "config", "user.email", "t@example.invalid")
        git(tmp, "config", "user.name", "t")
        os.makedirs(os.path.join(tmp, "data"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "docs", "blog"), exist_ok=True)
        rec = os.path.join(tmp, "data", "price-reads.json")
        page = os.path.join(tmp, "docs", "blog", "index.html")
        with open(rec, "w") as f:
            f.write('{"reads": []}\n')
        with open(page, "w") as f:
            f.write("<html></html>\n")
        git(tmp, "add", "-A")
        git(tmp, "commit", "-qm", "base")

        # 1. clean tree -> clean
        got = dirty_paths(tmp, WATCHED)
        if got:
            print("self-test FAIL: a clean tree reported %r" % (got,))
            ok = False
        else:
            print("self-test ok: clean tree -> clean")

        # 2. edit the record, do not commit -> dirty  (the 31 Dec case)
        with open(rec, "w") as f:
            f.write('{"reads": [{"date": "2026-12-31"}]}\n')
        got = dirty_paths(tmp, WATCHED)
        if not any(p.endswith("price-reads.json") for _, p in got):
            print("self-test FAIL: an uncommitted record was not reported (%r)" % (got,))
            ok = False
        else:
            print("self-test ok: uncommitted record -> dirty")

        # 3. commit it -> clean again
        git(tmp, "add", "-A")
        git(tmp, "commit", "-qm", "record")
        got = dirty_paths(tmp, WATCHED)
        if got:
            print("self-test FAIL: after committing, still dirty: %r" % (got,))
            ok = False
        else:
            print("self-test ok: committed record -> clean")

        # 4. a new untracked page under docs -> dirty
        with open(os.path.join(tmp, "docs", "blog", "new.html"), "w") as f:
            f.write("<html></html>\n")
        got = dirty_paths(tmp, WATCHED)
        if not any(p.endswith("new.html") for _, p in got):
            print("self-test FAIL: an untracked page was not reported (%r)" % (got,))
            ok = False
        else:
            print("self-test ok: untracked page -> dirty")

        # 5. a change outside the watched trees is not this guard's business
        os.remove(os.path.join(tmp, "docs", "blog", "new.html"))
        with open(os.path.join(tmp, "README.md"), "w") as f:
            f.write("x\n")
        got = dirty_paths(tmp, WATCHED)
        if got:
            print("self-test FAIL: a change outside data/ and docs/ was reported: %r" % (got,))
            ok = False
        else:
            print("self-test ok: change outside the watched trees -> clean")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fail when data/ or docs/ has uncommitted changes before a deploy.")
    ap.add_argument("--path", action="append", default=None,
                    help="path to watch, repeatable (default: data and docs)")
    ap.add_argument("--root", default=ROOT, help="repo root (default: the repo this script lives in)")
    ap.add_argument("--self-test", action="store_true", help="run the two-direction test and exit")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    watched = tuple(args.path or WATCHED)
    try:
        got = dirty_paths(args.root, watched)
    except RuntimeError as e:
        print("FAIL: %s" % e)
        return 2

    if not got:
        print("worktree ok: nothing uncommitted under %s" % ", ".join(watched))
        return 0

    print("FAIL: the tree holds changes that are not in the repo, under %s" % ", ".join(watched))
    for status, path in got:
        print("  %s %s" % (status, path))
    print("  A deploy from this tree publishes bytes no one reviewed, and the repo's copy")
    print("  of the record stays behind. Commit them, or revert them, before deploying.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
