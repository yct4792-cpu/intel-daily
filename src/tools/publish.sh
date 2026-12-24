#!/usr/bin/env bash
# Commit and push the rebuilt site from this clone. Usage: bash src/tools/publish.sh "<message>"
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
cd "$REPO"
git add -A
if git diff --cached --quiet; then echo "nothing changed"; exit 0; fi
git -c user.name="Intel Daily bot" -c user.email="intel-daily-bot@users.noreply.github.com" commit -q -m "${1:-Update site}"
for i in 1 2 3 4; do git push -q origin HEAD:main && { echo "pushed to yct4792-cpu/intel-daily"; exit 0; }; sleep $((i*5)); git pull -q --rebase origin main || true; done
echo "push failed"; exit 1
