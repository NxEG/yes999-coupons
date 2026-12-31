#!/usr/bin/env python3
"""A verdict and the page it approves do not travel in the same commit.

Why this exists
On 31 Dec 2026 a test moved a price on a price page and appended a matching entry to
review/approved.json. The gate passed it. It had to: the manifest lives in the same repo
the writer pushes to, so no hash can tell a reviewer's entry from the writer's. Prevention
needs branch protection on review/, and this repo does not use it - the agents push to
main directly every day, and "require a PR" would stop all of them to catch one case.

So the rule is about shape, not identity: a single commit may not touch review/ and docs/
together. That turns a forgery from one quiet step into two visible ones, and it puts the
verdict in its own commit where a reviewer can see it in the log.

What it asserts
For every commit in the range, the changed paths are read. A commit that touches both
review/ and docs/ fails. A commit that touches either alone passes. Commits outside those
trees are not this guard's business.

It also prints, for every commit that touches review/, what the entry changes: which page,
which reviewer, which verdict, which claim hash. That is the report the person who asked
for the review needs; they should not have to open the diff to find it.

Usage
    python3 scripts/check_review_separate.py                      # HEAD against its parent
    python3 scripts/check_review_separate.py --base origin/main   # the whole range
    python3 scripts/check_review_separate.py --also data          # widen the second tree
    python3 scripts/check_review_separate.py --self-test

Exit codes: 0 clean, 1 a commit touched both trees, 2 usage or git error.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIRST = "review"
SECOND = ("docs",)


def git(root, *args, text=True):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=text)


def commits(root, base, head):
    rng = "%s..%s" % (base, head) if base else head
    r = git(root, "rev-list", "--no-merges", rng)
    if r.returncode != 0:
        raise RuntimeError("git rev-list failed: %s" % (r.stderr.strip() or r.stdout.strip()))
    return [c for c in r.stdout.split() if c]


def changed_paths(root, commit):
    r = git(root, "show", "--name-only", "--pretty=format:", commit)
    if r.returncode != 0:
        raise RuntimeError("git show failed for %s: %s" % (commit, r.stderr.strip()))
    return [p.strip() for p in r.stdout.splitlines() if p.strip()]


def under(path, trees):
    return any(path == t or path.startswith(t + "/") for t in trees)


def review_changes(root, commit):
    """What a review/ commit does to the verdicts, named one entry at a time."""
    out = []
    for line in changed_paths(root, commit):
        if not under(line, (FIRST,)):
            continue
        before = git(root, "show", "%s^:%s" % (commit, line))
        after = git(root, "show", "%s:%s" % (commit, line))
        try:
            a = json.loads(before.stdout).get("pages", {}) if before.returncode == 0 else {}
        except ValueError:
            a = {}
        try:
            b = json.loads(after.stdout).get("pages", {}) if after.returncode == 0 else {}
        except ValueError:
            b = {}
        for page in sorted(set(a) | set(b)):
            old = {(e.get("claim_sha256"), e.get("file_sha256")) for e in a.get(page, [])}
            for e in b.get(page, []):
                if (e.get("claim_sha256"), e.get("file_sha256")) not in old:
                    out.append(("added", page, e.get("reviewer", "?"), e.get("verdict", "?"),
                                (e.get("claim_sha256") or e.get("file_sha256") or "")[:16]))
            new = {(e.get("claim_sha256"), e.get("file_sha256")) for e in b.get(page, [])}
            for e in a.get(page, []):
                if (e.get("claim_sha256"), e.get("file_sha256")) not in new:
                    out.append(("removed", page, e.get("reviewer", "?"), e.get("verdict", "?"),
                                (e.get("claim_sha256") or e.get("file_sha256") or "")[:16]))
    return out


def self_test():
    """Both directions, plus the pair that must fail."""
    tmp = tempfile.mkdtemp(prefix="revsep-")
    ok = True
    try:
        git(tmp, "init", "-q")
        git(tmp, "config", "user.email", "t@example.invalid")
        git(tmp, "config", "user.name", "t")
        for d in ("review", "docs/blog", "data"):
            os.makedirs(os.path.join(tmp, d), exist_ok=True)
        with open(os.path.join(tmp, "review", "approved.json"), "w") as f:
            f.write('{"pages": {}}\n')
        with open(os.path.join(tmp, "docs", "blog", "a.html"), "w") as f:
            f.write("<html>a</html>\n")
        with open(os.path.join(tmp, "data", "price-reads.json"), "w") as f:
            f.write('{"reads": []}\n')
        git(tmp, "add", "-A")
        git(tmp, "commit", "-qm", "base")
        base = git(tmp, "rev-parse", "HEAD").stdout.strip()

        def step(name, files, want_fail):
            for path, body in files.items():
                full = os.path.join(tmp, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w") as f:
                    f.write(body)
            git(tmp, "add", "-A")
            git(tmp, "commit", "-qm", name)
            head = git(tmp, "rev-parse", "HEAD").stdout.strip()
            bad = []
            for c in commits(tmp, base, head):
                p = changed_paths(tmp, c)
                if any(under(x, (FIRST,)) for x in p) and any(under(x, SECOND) for x in p):
                    bad.append(c)
            got = bool(bad)
            mark = "ok" if got == want_fail else "FAIL"
            if got != want_fail:
                ok = False
            print("self-test %s: %s -> %s" % (mark, name, "both trees (fail)" if got else "one tree (pass)"))

        step("docs only", {"docs/blog/b.html": "<html>b</html>\n"}, False)
        step("review only", {"review/approved.json": '{"pages": {"x": []}}\n'}, False)
        step("review + docs together", {"docs/blog/c.html": "<html>c</html>\n",
                                        "review/approved.json": '{"pages": {"y": []}}\n'}, True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Fail when one commit touches review/ and docs/ together.")
    ap.add_argument("--base", help="range start (default: the parent of HEAD)")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--also", action="append", default=None,
                    help="extra tree that must not travel with review/ (e.g. data)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    second = tuple(SECOND) + tuple(args.also or ())
    base = args.base
    if not base:
        p = git(args.root, "rev-parse", "%s^" % args.head)
        base = p.stdout.strip() if p.returncode == 0 else None

    try:
        revs = commits(args.root, base, args.head)
    except RuntimeError as e:
        print("FAIL: %s" % e)
        return 2

    bad = []
    for c in revs:
        paths = changed_paths(args.root, c)
        first = [x for x in paths if under(x, (FIRST,))]
        rest = [x for x in paths if under(x, second)]
        if first and rest:
            bad.append((c, first, rest))
        for what, page, who, verdict, h in review_changes(args.root, c):
            print("REVIEW %s %s: %s by %s (%s) %s" % (c[:10], what, page, who, verdict, h))

    if bad:
        for c, first, rest in bad:
            print("FAIL: %s touches %s and %s in one commit"
                  % (c[:10], ", ".join(first[:3]), ", ".join(rest[:3])))
        print("  A verdict and the page it approves are two steps. Split the commit: the")
        print("  verdict first, the page second, so the entry is visible in the log on its own.")
        return 1

    print("review separation ok: %d commit(s) checked, none touched both trees" % len(revs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
