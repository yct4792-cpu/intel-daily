#!/usr/bin/env bash
# Intel daily update, run from a clone of yct4792-cpu/intel-daily (no other folder needed).
# Usage: bash src/tools/update.sh <edition.json> <charts_dir> [push|-]
#   edition.json : the new brief, filled as in src/skill/SKILL.md
#   charts_dir   : folder holding chart-30d.png, chart-1y.png, chart-targets.png
#   last argument: "push" (default) commits and pushes; "-" rebuilds only.
set -euo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd); REPO=$(dirname "$SRC"); TOOLS="$SRC/tools"
ED="$1"; CH="$2"; PP="${3:-push}"
python3 -I "$TOOLS/ingest.py" "$REPO" "$ED" "$CH"
ID=$(python3 -I -c "import json,sys;print(json.load(open(sys.argv[1]))['id'])" "$ED")
[ "$(realpath "$ED")" = "$(realpath "$SRC/editions/$ID.json" 2>/dev/null || true)" ] || cp "$ED" "$SRC/editions/$ID.json"
python3 -I "$TOOLS/build.py" "$REPO"
python3 -I "$TOOLS/build_co.py" "$REPO"
if [ "$PP" = "-" ]; then echo "built only, not published"; exit 0; fi
bash "$TOOLS/publish.sh" "Intel brief $ID"
