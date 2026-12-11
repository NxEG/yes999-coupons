#!/bin/sh
# One publish, one push.
# The site is served from docs/ on main: no gh-pages branch, no force-push, so
# the branch always holds a complete tree and Pages swaps it in one build.
# usage: GIT_ASKPASS=/path/to/askpass ./publish.sh "commit message"
set -e
[ -n "$GIT_ASKPASS" ] || { echo "set GIT_ASKPASS to a script that prints the deploy token"; exit 2; }
python3 build.py
python3 qa_links.py
git add -A
git diff --cached --quiet && { echo "nothing to publish"; exit 0; }
git -c user.name=ahmedashour3020 -c user.email=ahmedashour3020@users.noreply.github.com commit -q -m "$1"
git push origin main
# standard for every push that changes content, not only for publishes
python3 wait_live.py "$(git rev-parse --short HEAD)" 600
