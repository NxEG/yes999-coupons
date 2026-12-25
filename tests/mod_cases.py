#!/usr/bin/env python3
"""The modified-date guard has to fail in both directions, or it guards nothing.

Case 1 is the one that actually happened on 24 Dec 2026: `mod` moved twice in a day while
the text stood still. Case 2 is the mirror: a real edit that leaves the date behind, which
tells a crawler the page never changed.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "scripts", "check_mod.py")

ARTICLE = """title: A page
desc: One line
date: 2026-12-10
mod: %s
---
First paragraph of the page.

Second paragraph.
"""


def run(root, *args):
    r = subprocess.run([sys.executable, SCRIPT, "--root", root] + list(args),
                       capture_output=True, text=True)
    return r.returncode, r.stdout


def write(root, mod, text="First paragraph of the page.\n\nSecond paragraph."):
    os.makedirs(os.path.join(root, "content"), exist_ok=True)
    open(os.path.join(root, "content", "a.md"), "w", encoding="utf-8").write(ARTICLE % mod + "")
    p = os.path.join(root, "content", "a.md")
    raw = open(p, encoding="utf-8").read()
    head, _, _ = raw.partition("---\n")
    open(p, "w", encoding="utf-8").write(head + "---\n" + text + "\n")


ok = True
tmp = tempfile.mkdtemp()
try:
    write(tmp, "2026-12-10")
    rc, out = run(tmp, "--write")
    if rc != 0:
        print("FAIL setup: baseline not written"); print(out); ok = False

    rc, out = run(tmp)
    if rc != 0:
        print("FAIL case 0: an unchanged page must pass"); print(out); ok = False
    else:
        print("case 0 ok: unchanged -> pass")

    write(tmp, "2026-12-24")
    rc, out = run(tmp)
    if rc != 1 or "the text did not change" not in out:
        print("FAIL case 1: a mod that moves with no text change must fail"); print(out); ok = False
    else:
        print("case 1 ok: mod moved, text still -> FAIL")

    write(tmp, "2026-12-10", text="First paragraph of the page, edited.\n\nSecond paragraph.")
    rc, out = run(tmp)
    if rc != 1 or "the text changed but mod stayed" not in out:
        print("FAIL case 2: an edit that leaves the date behind must fail"); print(out); ok = False
    else:
        print("case 2 ok: text moved, mod still -> FAIL")

    write(tmp, "2026-12-24", text="First paragraph of the page, edited.\n\nSecond paragraph.")
    rc, out = run(tmp)
    if rc != 0 or "1 text change(s) accepted" not in out:
        print("FAIL case 3: a real edit with a matching date must pass"); print(out); ok = False
    else:
        print("case 3 ok: text and mod moved together -> pass")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

sys.exit(0 if ok else 1)
