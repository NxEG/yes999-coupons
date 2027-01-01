#!/usr/bin/env python3
"""Dispatch the deploy when the live site is not main.

check_deploy.py answers the question - byte comparison of the served page against the
history - but it runs on the same scheduler that has been late by a median of 7.5 hours
over the fortnight to 1 Jan 2027. So a deploy that never happened could sit unreported for
most of a day. This guard asks the same question and then repairs it: a non-zero answer
from check_deploy.py means the site is serving an older commit, so the guard dispatches
"deploy pages" instead of only printing.

Idempotent: a queued or running deploy means the repair is already on its way.

    python3 scripts/deploy_guard.py --selftest    # offline, no network beyond the check itself
    python3 scripts/deploy_guard.py --check
    python3 scripts/deploy_guard.py --dispatch    # needs GITHUB_TOKEN
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "NxEG/yes999-coupons")
API = os.environ.get("GUARD_API_BASE", "https://api.github.com")
WORKFLOW = "pages.yml"
REF = os.environ.get("GITHUB_REF_NAME", "main")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUSY = {"queued", "in_progress", "waiting", "requested", "pending"}


def drift() -> tuple[int, str]:
    """Run the byte comparison. 0 = the live page is main, 1 = it is not."""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_deploy.py")],
                       capture_output=True, text=True, cwd=ROOT)
    return r.returncode, (r.stdout + r.stderr).strip()


def decide(code: int, runs: list[dict]) -> tuple[str, str]:
    if any(r.get("status") in BUSY for r in runs):
        return "skip", "a deploy is already queued or running"
    if code != 0:
        return "dispatch", "the live site is not main (check_deploy exit %d)" % code
    return "skip", "the live site is main"


def http_json(url: str, token: str, method: str = "GET", body: dict | None = None):
    req = urllib.request.Request(url, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, data=data, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw.strip() else {}


def recent_runs(token: str) -> list[dict]:
    url = f"{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?per_page=5"
    return http_json(url, token).get("workflow_runs", [])


def dispatch(token: str) -> None:
    http_json(f"{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/dispatches", token,
              method="POST", body={"ref": REF})


def selftest() -> int:
    cases = [
        ("live is main", 0, [], "skip"),
        ("live is two commits behind", 1, [], "dispatch"),
        ("drift but a deploy is in progress", 1, [{"status": "in_progress"}], "skip"),
        ("drift but a deploy is queued", 1, [{"status": "queued"}], "skip"),
        ("clean and a deploy finished", 0, [{"status": "completed"}], "skip"),
        ("drift and the last deploy finished", 1, [{"status": "completed"}], "dispatch"),
    ]
    bad = 0
    for name, code, runs, want in cases:
        got, why = decide(code, runs)
        ok = got == want
        bad += 0 if ok else 1
        print(("ok   " if ok else "FAIL ") + f"{name}: {got} ({why})")
    print(f"{len(cases) - bad}/{len(cases)} cases pass")
    return 1 if bad else 0


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "--check"
    if mode == "--selftest":
        return selftest()
    if mode == "--check":
        code, out = drift()
        action, why = decide(code, [])
        print(out)
        print(f"-> {action} ({why})")
        return 0
    if mode != "--dispatch":
        print("usage: --selftest | --check | --dispatch")
        return 2
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is not set")
        return 2
    code, out = drift()
    action, why = decide(code, recent_runs(token))
    print(out)
    print(f"-> {action} ({why})")
    if action == "dispatch":
        dispatch(token)
        print(f"dispatched {WORKFLOW} on {REF}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
