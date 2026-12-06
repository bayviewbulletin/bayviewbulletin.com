#!/usr/bin/env bash
# Print the newest GoatCounter traffic report saved by the "Traffic snapshot" workflow
# (.github/workflows/traffic.yml). Ben, Dec. 6, 2026: the daily run uses this instead of
# holding the GoatCounter token itself. Needs the gh CLI; no token of our own.
# Usage: bash scripts/traffic_latest.sh
set -euo pipefail
REPO=bayviewbulletin/bayviewbulletin.com
read -r id created < <(gh run list -R "$REPO" --workflow traffic.yml --status success -L 1 \
  --json databaseId,createdAt -q '.[0] | "\(.databaseId) \(.createdAt)"')
if [ -z "${id:-}" ]; then
  echo "No successful traffic snapshot yet (is the GOATCOUNTER_TOKEN repo secret set?)" >&2
  exit 1
fi
dir=$(mktemp -d)
gh run download "$id" -R "$REPO" -n traffic -D "$dir"
echo "(snapshot taken $created UTC)"
cat "$dir/traffic.txt"
