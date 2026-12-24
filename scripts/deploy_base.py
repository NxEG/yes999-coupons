"""Resolve the commit the guards should compare against.

The right base is the commit the site is actually serving: the head of the last
deploy that succeeded. github.event.before is the previous tip of the branch,
which may be a commit that failed its own gate and never deployed - comparing
against it makes the next good commit look like it changed dozens of pages.

Safety: a base is only used when it is an ancestor of the commit being checked
and no older than 24 hours. Otherwise the caller gets github.event.before and a
warning, because a wrong base produces a huge false diff - the same kind of
failure this is here to remove.
"""
import json
import os
import subprocess
import sys
import urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "")
SHA = os.environ.get("GITHUB_SHA", "")
EVENT_BEFORE = (os.environ.get("EVENT_BEFORE") or "").strip()
TOKEN = os.environ.get("GITHUB_TOKEN", "")
MAX_AGE_HOURS = 24
ZERO = "0" * 40


def api(path):
    req = urllib.request.Request("https://api.github.com" + path)
    req.add_header("Accept", "application/vnd.github+json")
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def warn(msg):
    print("warning: " + msg)


def fallback(reason):
    warn(reason)
    base = EVENT_BEFORE if EVENT_BEFORE and EVENT_BEFORE != ZERO else ""
    print("base: %s (fallback to github.event.before)" % (base or "origin/main"))
    return base


def main():
    if not REPO or not SHA:
        return fallback("GITHUB_REPOSITORY or GITHUB_SHA missing")
    try:
        runs = api("/repos/%s/actions/workflows/pages.yml/runs?branch=main&status=success&per_page=1" % REPO)
    except Exception as e:
        return fallback("could not read the workflow runs: %s" % e)
    items = runs.get("workflow_runs") or []
    if not items:
        return fallback("no successful deploy run on main")
    run = items[0]
    head = run.get("head_sha", "")
    if not head:
        return fallback("the last successful deploy run has no head_sha")
    try:
        subprocess.run(["git", "merge-base", "--is-ancestor", head, SHA], check=True,
                       capture_output=True)
    except subprocess.CalledProcessError:
        return fallback("%s is not an ancestor of %s" % (head[:7], SHA[:7]))
    created = run.get("created_at", "")
    try:
        from datetime import datetime, timezone
        age = datetime.now(timezone.utc) - datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if age.total_seconds() > MAX_AGE_HOURS * 3600:
            return fallback("the last successful deploy is %.1f hours old" % (age.total_seconds() / 3600))
    except Exception:
        return fallback("could not read the deploy run time")
    print("base: %s (last successful deploy, run %s, %s)" % (head, run.get("run_number"), created))
    return head


if __name__ == "__main__":
    base = main()
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write("base=%s\n" % base)
    sys.exit(0)
