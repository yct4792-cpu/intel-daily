#!/usr/bin/env bash
# Weekly company briefs, run from a clone of yct4792-cpu/intel-daily.
# Usage: bash src/tools/weekly.sh [push|-]
#   First write src/companies/incoming/<TICKER>.json for each company (src/companies/BRIEF_SCHEMA.md)
#   and update src/companies/profiles/<TICKER>.json (src/companies/PROFILE_SCHEMA.md).
#   A brief that fails the checker is left in incoming/ and reported; the others still go out.
set -uo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd); REPO=$(dirname "$SRC"); TOOLS="$SRC/tools"; IN="$SRC/companies/incoming"
PP="${1:-push}"
shopt -s nullglob
files=("$IN"/*.json)
if [ ${#files[@]} -eq 0 ]; then echo "no briefs waiting in $IN"; exit 1; fi
python3 -I "$TOOLS/validate_profile.py" "$SRC"/companies/profiles/*.json >/dev/null || echo "warning: a profile fails its checker (pages still build)"
python3 -I "$TOOLS/ingest_co.py" "$REPO" "${files[@]}"; status=$?
for f in "${files[@]}"; do
  if python3 -I "$TOOLS/validate_co.py" "$f" >/dev/null; then rm -f -- "$f"; fi
done
python3 -I "$TOOLS/build.py" "$REPO" || exit 1
python3 -I "$TOOLS/build_co.py" "$REPO" || exit 1
if [ "$PP" = "-" ]; then echo "built only, not published"; exit $status; fi
WK=$(ls -1 "$SRC/companies/data/NVDA" | sort | tail -1 | sed 's/.json//')
bash "$TOOLS/publish.sh" "Weekly company briefs $WK" || exit 1
[ $status -eq 0 ] && echo "weekly briefs published" || echo "published, but some briefs failed the checker (left in src/companies/incoming)"
exit $status
