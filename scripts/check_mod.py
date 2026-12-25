#!/usr/bin/env python3
"""A page's modified date may not move unless its own text moved.

On 24 Dec 2026 the `mod:` line of an article was flipped 11 -> 24 -> 11 in two commits
without a single character of text changing. `mod` feeds `dateModified` in the JSON-LD and
is the default for the page's stamp, so a date that moves on its own is a date a crawler
and a reader are both told the wrong thing about.

This guard hashes the text a reader sees - the body after the frontmatter, with trailing
spaces and trailing blank lines normalised away - and compares it with the recorded
baseline. Then:

  text same, mod moved    -> FAIL, and it names the commits that touched the file
  text moved, mod same    -> FAIL, the other half of the same lie
  both moved              -> the change is real
  nothing moved           -> quiet

Run with --write to record the current state as the baseline. Run it after any accepted
edit, and it must be part of the deploy pipeline, not a habit.
"""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys

BASELINE = "data/mod_hashes.json"


def repo_root():
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else os.getcwd()


def split_front(text):
    """These articles carry their fields at the top and close them with a lone `---`; there
    is no opening delimiter, so the first lone `---` line is the boundary."""
    lines = text.split("\n")
    cut = None
    for i, line in enumerate(lines):
        if line.strip() == "---":
            cut = i
            break
    if cut is None:
        return {}, text
    head = "\n".join(lines[:cut])
    body = "\n".join(lines[cut + 1:])
    meta = {}
    for line in head.splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, body


def body_hash(body):
    lines = [l.rstrip() for l in body.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def git_evidence(root, rel):
    r = subprocess.run(["git", "log", "-3", "--format=%h %ad %an %s", "--date=short", "--", rel],
                       cwd=root, capture_output=True, text=True)
    return [l for l in r.stdout.splitlines() if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--write", action="store_true", help="record the current state as the baseline")
    a = ap.parse_args()
    root = os.path.abspath(a.root) if a.root else repo_root()
    base_path = os.path.join(root, BASELINE)
    try:
        base = json.load(open(base_path, encoding="utf-8"))
    except Exception:
        base = {}

    files = sorted(glob.glob(os.path.join(root, "content", "**", "*.md"), recursive=True))
    bad, new, moved = [], [], 0
    for f in files:
        rel = os.path.relpath(f, root)
        meta, body = split_front(open(f, encoding="utf-8").read())
        mod = meta.get("mod") or meta.get("date")
        if not mod:
            continue
        h = body_hash(body)
        rec = base.get(rel)
        if rec is None:
            new.append((rel, h, mod))
            continue
        same_text = rec.get("h") == h
        same_mod = rec.get("m") == mod
        if same_text and not same_mod:
            bad.append((rel, "mod moved from %s to %s but the text did not change"
                        % (rec.get("m"), mod)))
        elif not same_text and same_mod:
            bad.append((rel, "the text changed but mod stayed at %s" % mod))
        elif not same_text and not same_mod:
            moved += 1
            base[rel] = {"h": h, "m": mod}

    if a.write:
        for rel, h, mod in new:
            base[rel] = {"h": h, "m": mod}
        for f in files:
            rel = os.path.relpath(f, root)
            meta, body = split_front(open(f, encoding="utf-8").read())
            mod = meta.get("mod") or meta.get("date")
            if mod:
                base.setdefault(rel, {"h": body_hash(body), "m": mod})
        os.makedirs(os.path.dirname(base_path), exist_ok=True)
        json.dump(base, open(base_path, "w", encoding="utf-8"), indent=0, sort_keys=True)
        print("mod check: baseline written for %d page(s), %d text change(s) accepted"
              % (len(base), moved))
        return 0

    for rel, why in bad:
        print("FAIL: %s: %s" % (rel, why))
        for line in git_evidence(root, rel):
            print("   touched by: %s" % line)
    print("mod check: %d page(s) with a date, %d text change(s) accepted, %d new, %d problem(s)"
          % (len([1 for f in files]), moved, len(new), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
