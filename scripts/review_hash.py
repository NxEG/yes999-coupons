#!/usr/bin/env python3
"""Print the review hash of pages as they exist in a commit, not in a working tree.

The review gate hashes the visible text of a page, not its bytes:
content_hash(article_text(html)). A hash taken from a working tree can differ from the
commit's own blob, and on 27 Dec 2026 four hashes sent to a reviewer could not be
reproduced from main - the number was right in principle and useless in practice.

This reads each path with `git show <commit>:<path>`, so what it prints is what the gate
sees for that commit, and it prints the byte size beside the hash so a mismatch shows up
immediately instead of after a review round.

Usage: python3 scripts/review_hash.py [--commit REF] path [path ...]
"""
import argparse
import hashlib
import importlib.util
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("g", os.path.join(ROOT, "scripts", "check_review_gate.py"))
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def blob(commit, path):
    r = subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (commit, path)],
                       capture_output=True)
    if r.returncode != 0:
        raise SystemExit("cannot read %s at %s: %s" % (path, commit, r.stderr.decode().strip()))
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("paths", nargs="+")
    args = ap.parse_args()
    sha = subprocess.run(["git", "-C", ROOT, "rev-parse", args.commit],
                         capture_output=True, text=True).stdout.strip()
    print("commit %s" % sha)
    for path in args.paths:
        raw = blob(sha, path)
        text = gate.article_text(raw.decode("utf-8"))
        print(path)
        print("  file_sha256    %s  (%d bytes)   <- the one a verdict is recorded against"
              % (hashlib.sha256(raw).hexdigest(), len(raw)))
        print("  content_sha256 %s               (the visible text, information only)"
              % gate.content_hash(text))
        # The key a verdict should now be recorded against: the article text plus the
        # JSON-LD, which is what the gate compares. A footer or nav edit does not move it.
        print("  claim_sha256   %s               <- record the verdict against this"
              % gate.claim_hash(raw))
    return 0


if __name__ == "__main__":
    sys.exit(main())
