#!/usr/bin/env bash
# Call the API twice a second until Ctrl+C, showing which pod and version
# answered. Run it while deleting a pod or rolling out an update.
#   bash scripts/watch-availability.sh BASE_URL
set -uo pipefail
url="${1:?Usage: watch-availability.sh BASE_URL}"
total=0 failed=0
finish() { echo; echo "Requests: $total   Failed: $failed"; exit 0; }
trap finish INT TERM
while true; do
  headers=$(curl -s --max-time 5 -o /dev/null -D - -w 'code %{http_code}\n' "${url%/}/api/tasks/stats" | tr -d '\r')
  value() { awk -v name="$1" 'tolower($1) == name {print $2}' <<< "$headers"; }
  status=$(value code)
  total=$((total + 1))
  [ "$status" = 200 ] || failed=$((failed + 1))
  echo "$(date +%H:%M:%S)  $status  version=$(value x-app-version:)  pod=$(value x-served-by:)"
  sleep 0.5
done
