#!/usr/bin/env python3
"""The product-price gate must fail on the case it exists for, and pass coupon content.

Six cases on throwaway git repos, because "changed in this run" is a question about real
history. The coupon case matters as much as the failure cases: if the gate fires on the
daily coupon work it will be loosened, and a loosened gate protects nothing.
"""
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE = os.path.join(ROOT, "scripts", "check_review_gate.py")

PRODUCT_PRICE = """<html><head><script type="application/ld+json">{"@type": "Product", "name": "iPhone 17", "offers": {"@type": "Offer", "price": "4499", "priceCurrency": "SAR"}}</script></head><body><article>
<h1>سعر iPhone 17 في نون</h1>
<p>سعر iPhone 17 في نون 4,299 ريال، ومدة الاسترداد 14 يومًا من يوم الاستلام.</p>
</article></body></html>"""

COUPON_PAGE = """<html><body><article>
<h1>كود خصم نون</h1>
<p>كود خصم نون يوفّر 20% على السلة، ولا يغيّر سعر الشحن.</p>
</article></body></html>"""


def sh(cmd, cwd, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit("command failed: %s\n%s\n%s" % (cmd, r.stdout, r.stderr))
    return r


def make_repo(files):
    d = tempfile.mkdtemp(prefix="rg-y999-")
    sh(["git", "init", "-q", "-b", "main"], d)
    sh(["git", "config", "user.email", "t@t"], d)
    sh(["git", "config", "user.name", "t"], d)
    for rel, content in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
    sh(["git", "add", "-A"], d)
    sh(["git", "commit", "-qm", "base"], d)
    return d, sh(["git", "rev-parse", "HEAD"], d).stdout.strip()


def run_gate(d, base):
    return sh(["python3", GATE, "--base", base], d, check=False)


def approval(d, rel, sha):
    os.makedirs(os.path.join(d, "review"), exist_ok=True)
    with open(os.path.join(d, "review", "approved.json"), "w", encoding="utf-8") as f:
        json.dump({"pages": {rel: [{
            "reviewer": "independent-reviewer",
            "verdict": "pass",
            "reviewed_at": "2026-12-23",
            "evidence_message_id": "agentmsg-TEST",
            "content_sha256": sha,
        }]}}, f, ensure_ascii=False)


def current_hash(d, rel):
    # the verdict is recorded against the file's bytes, so take the file_sha256 line
    out = sh(["python3", GATE, "--hash", rel], d).stdout
    for line in out.splitlines():
        if "file_sha256" in line:
            return line.split("file_sha256", 1)[1].split()[0]
    raise SystemExit("no file_sha256 line for %s" % rel)


cases = []


def case(name, want_fail):
    def deco(fn):
        cases.append((name, want_fail, fn))
        return fn
    return deco


@case("a coupon page changes: out of scope, the daily work keeps moving", False)
def _(d, base):
    with open(os.path.join(d, "docs/blog/coupon/index.html"), "a", encoding="utf-8") as f:
        f.write("<p>الكود الجديد يوفّر 25%.</p>")
    return d, base


@case("the site footer date changes on a price page: chrome, not a new claim", False)
def _(d, base):
    # The footer prints the site's date on every page. When that line stopped being a literal
    # it changed the bytes of all 222 pages and re-opened the gate on twelve price pages that
    # nobody had edited. A footer date tells no one a new price, so it is not a new claim.
    p = os.path.join(d, "docs/blog/phone/index.html")
    html = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8").write(html.replace(
        "</body>",
        '<footer class="ft"><p class="ftn">آخر تحديث للموقع: <bdi>28 ديسمبر 2026</bdi></p></footer></body>'))
    return d, base


@case("a product-price claim changes with no review entry", True)
def _(d, base):
    with open(os.path.join(d, "docs/blog/phone/index.html"), "a", encoding="utf-8") as f:
        f.write("<p>وسعره في أمازون 4,499 ريال.</p>")
    return d, base


@case("the same change, approved with the file's own hash", False)
def _(d, base):
    with open(os.path.join(d, "docs/blog/phone/index.html"), "a", encoding="utf-8") as f:
        f.write("<p>وسعره في أمازون 4,499 ريال.</p>")
    approval(d, "docs/blog/phone/index.html", current_hash(d, "docs/blog/phone/index.html"))
    return d, base


@case("a price moves only inside JSON-LD, so no visible word changes", True)
def _(d, base):
    # This is why the verdict is recorded against the file's bytes and not the visible text:
    # the reader sees the same sentence, the structured data carries a new price, and a
    # text-only signature would let it through.
    p = os.path.join(d, "docs/blog/phone/index.html")
    approval(d, "docs/blog/phone/index.html", current_hash(d, "docs/blog/phone/index.html"))
    html = open(p, encoding="utf-8").read()
    assert '"price": "4499"' in html, "fixture lost its offers.price"
    open(p, "w", encoding="utf-8").write(html.replace('"price": "4499"', '"price": "3999"'))
    return d, base


@case("the text changes after the review that passed it", True)
def _(d, base):
    with open(os.path.join(d, "docs/blog/phone/index.html"), "a", encoding="utf-8") as f:
        f.write("<p>وسعره في أمازون 4,499 ريال.</p>")
    approval(d, "docs/blog/phone/index.html", current_hash(d, "docs/blog/phone/index.html"))
    with open(os.path.join(d, "docs/blog/phone/index.html"), "a", encoding="utf-8") as f:
        f.write("<p>ومدة الاسترداد 30 يومًا.</p>")
    return d, base


@case("a new product-price article appears", True)
def _(d, base):
    p = os.path.join(d, "docs/blog/new-phone/index.html")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(PRODUCT_PRICE)
    return d, base


@case("an untouched product-price article is out of scope", False)
def _(d, base):
    with open(os.path.join(d, "docs/blog/coupon/index.html"), "a", encoding="utf-8") as f:
        f.write("<p>الكود الجديد يوفّر 25%.</p>")
    return d, base


def main():
    failures = 0
    for name, want_fail, fn in cases:
        d, base = make_repo({"docs/blog/phone/index.html": PRODUCT_PRICE,
                             "docs/blog/coupon/index.html": COUPON_PAGE})
        d, base = fn(d, base)
        r = run_gate(d, base)
        ok = (r.returncode != 0) == want_fail
        failures += 0 if ok else 1
        print("%-6s %-60s exit %d (wanted %s)" % ("ok" if ok else "WRONG", name, r.returncode,
                                                  "fail" if want_fail else "pass"))
        if not ok:
            print(r.stdout, r.stderr)
        shutil.rmtree(d, ignore_errors=True)
    # A guard that reads the wrong base is not a guard. On 27 Dec 2026 the review gate ran
    # in the deploy workflow without BASE_REF, so on a push it compared the pushed commit
    # with origin/main - which already held that commit - and answered "no product-price
    # page changed" for every price table, including one published minutes earlier. The
    # guard existed, was called, and passed everything. This case reads the workflow.
    # A gate with a narrow scope is not a failing gate - it is a gate that says "fine" about
    # what it never looked at. On 27 Dec 2026 every English price page sat outside it because
    # MONEY carried the Arabic currency words and the ISO codes but not "riyals". This case
    # reads every currency form the site actually writes out of the repo and requires the gate
    # to recognise each one, so a currency nobody added to MONEY fails here instead of
    # publishing without a review.
    import glob as _glob
    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location("gate", os.path.join(ROOT, "scripts", "check_review_gate.py"))
    _gate = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_gate)
    forms = set()
    for _p in _glob.glob(os.path.join(ROOT, "docs", "**", "*.html"), recursive=True):
        _t = _gate.article_text(open(_p, encoding="utf-8").read())
        for _m in re.finditer(r"\d[\d,.]*\s*([^\s\d,.،؛]{1,12})", _t):
            _w = _m.group(1).strip("()[]<>«»\"'")
            if re.fullmatch(r"(ريال\w*|درهم\w*|دولار\w*|جنيه\w*|SAR|AED|USD|EGP|\$|"
                            r"riyals?|dirhams?|dollars?|pounds?)", _w, re.I):
                forms.add(_w)
    uncovered = [f for f in sorted(forms)
                 if not _gate.qualifies("سعر iPhone 17 في نون 4,299 %s ومدة الاسترداد 14 يومًا." % f)[0]]
    failures += 0 if not uncovered else 1
    print("%-6s %-60s %s" % ("ok" if not uncovered else "WRONG",
                             "every currency form the site writes is in the gate's scope",
                             "%d forms covered" % len(forms) if not uncovered
                             else "not recognised: %s" % uncovered))

    wf = os.path.join(ROOT, ".github", "workflows", "pages.yml")
    if os.path.exists(wf):
        text = open(wf, encoding="utf-8").read()
        for guard in ("check_review_gate.py", "check_mod.py", "check_sitemaps.py"):
            step = text.split(guard, 1)
            wired = len(step) == 2 and "BASE_REF:" in step[1].split("- name:", 1)[0]
            failures += 0 if wired else 1
            print("%-6s %-60s %s" % ("ok" if wired else "WRONG", guard + " gets BASE_REF",
                                     "wired" if wired else "no BASE_REF in its step"))
    else:
        failures += 1
        print("WRONG  pages.yml not found")

    print("%d check(s) wrong" % failures if failures else "every check behaves")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
