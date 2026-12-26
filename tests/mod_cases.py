#!/usr/bin/env python3
"""The date guard must fail in both directions, and must read the published page.

Case 1 is what happened on 24 Dec 2026: a date moved while the page stood still.
Case 2 is the mirror: a real edit that leaves the date behind.
Case 3 is what happened on 26 Dec 2026 and why the first version of this guard was wrong: the
source article changed while the built page did not. The reader saw nothing, so the date must
not move - and a guard that reads the source would fail here for no reason.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "scripts", "check_mod.py")

PAGE = """<!DOCTYPE html><html><head><title>t</title>
<script type="application/ld+json">{"@type":"BlogPosting","dateModified": "%s"}</script>
</head><body><header>shared chrome</header><main id="main">
<p>آخر تحديث %s</p>
<p>%s</p>
</main><footer>shared footer</footer></body></html>"""


def write_page(root, date, text, human_date="26 ديسمبر 2026"):
    d = os.path.join(root, "docs", "blog", "a")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
        PAGE % (date, human_date, text))


def run(root, *args):
    r = subprocess.run([sys.executable, SCRIPT, "--root", root] + list(args),
                       capture_output=True, text=True)
    return r.returncode, r.stdout


ok = True
tmp = tempfile.mkdtemp()
try:
    write_page(tmp, "2026-12-10", "النص الأصلى للصفحة.")
    rc, out = run(tmp, "--write")
    if rc != 0:
        print("FAIL setup: baseline not written"); print(out); ok = False

    rc, out = run(tmp)
    if rc != 0:
        print("FAIL case 0: an unchanged page must pass"); print(out); ok = False
    else:
        print("case 0 ok: unchanged -> pass")

    # case 1: the date moves and the human date moves with it, text unchanged
    write_page(tmp, "2026-12-24", "النص الأصلى للصفحة.", "24 ديسمبر 2026")
    rc, out = run(tmp)
    if rc != 1 or "did not change" not in out:
        print("FAIL case 1: a date that moves with no page change must fail"); print(out); ok = False
    else:
        print("case 1 ok: date moved, page still -> FAIL")

    # case 2: the page changes and the date stays
    write_page(tmp, "2026-12-10", "النص الأصلى للصفحة، معدّل.")
    rc, out = run(tmp)
    if rc != 1 or "the page text changed" not in out:
        print("FAIL case 2: an edit that leaves the date behind must fail"); print(out); ok = False
    else:
        print("case 2 ok: page moved, date still -> FAIL")

    # case 3: the source article changes, the built page does not (26 Dec 2026)
    write_page(tmp, "2026-12-10", "النص الأصلى للصفحة.")
    run(tmp, "--write")
    os.makedirs(os.path.join(tmp, "content", "articles"), exist_ok=True)
    open(os.path.join(tmp, "content", "articles", "a.md"), "w", encoding="utf-8").write(
        "title: x\nmod: 2026-12-26\n---\nنص المصدر اتغيّر لوحده.\n")
    rc, out = run(tmp)
    if rc != 0:
        print("FAIL case 3: a source-only edit must not move a date"); print(out); ok = False
    else:
        print("case 3 ok: source changed, published page unchanged -> pass")

    # case 3b: the page changes again on the day it is already stamped - the date cannot be
    # fresher than today, so this is not a lie
    run(tmp, "--write")
    write_page(tmp, "2026-12-26", "النص الأصلى للصفحة، تعديل تانى فى نفس اليوم.", "26 ديسمبر 2026")
    rc, out = run(tmp)
    if rc != 0 or "1 text change(s) accepted" not in out:
        print("FAIL case 3b: a same-day edit with today's date must pass"); print(out); ok = False
    else:
        print("case 3b ok: same-day edit, date already today -> pass")

    # case 4: both move together
    write_page(tmp, "2026-12-24", "النص الأصلى للصفحة، معدّل.", "24 ديسمبر 2026")
    rc, out = run(tmp)
    if rc != 0 or "1 text change(s) accepted" not in out:
        print("FAIL case 4: a real edit with a matching date must pass"); print(out); ok = False
    else:
        print("case 4 ok: page and date moved together -> pass")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

sys.exit(0 if ok else 1)
