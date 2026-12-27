#!/usr/bin/env bash
# Run Locust and record cluster measurements at the same time.
#   bash scripts/load-test.sh normal|increased LABEL BASE_URL
# Optional: USERS, SPAWN_RATE, DURATION (for example DURATION=5m)
# Writes load-testing/results/LABEL/.
set -euo pipefail
cd "$(dirname "$0")/.."
profile="${1:-}" label="${2:-}" url="${3:-}"
case "$profile" in
  normal)    users="${USERS:-10}"  rate="${SPAWN_RATE:-2}"  ;;
  increased) users="${USERS:-100}" rate="${SPAWN_RATE:-10}" ;;
  *) echo "Usage: load-test.sh normal|increased LABEL BASE_URL"; exit 2 ;;
esac
: "${label:?Give a label, for example with-hpa}" "${url:?Give the address, for example http://192.168.49.2:30080}"
out="load-testing/results/$label"
[ ! -e "$out" ] || { echo "$out already exists. Choose another label."; exit 1; }
mkdir -p "$out"

sample() {
  echo "time,cpu_millicores,memory_mib,ready_replicas,desired_replicas"
  while true; do
    top=$(kubectl -n taskflow top pods -l app=task-service --no-headers 2>/dev/null |
      awk '{sub("m","",$2); sub("Mi","",$3); c+=$2; m+=$3} END {if (NR) print c","m; else print ","}')
    replicas=$(kubectl -n taskflow get deployment task-service \
      -o jsonpath='{.status.readyReplicas},{.spec.replicas}' 2>/dev/null || echo ",")
    echo "$(date +%H:%M:%S),${top:-,},$replicas"
    sleep 5
  done
}
sample > "$out/cluster.csv" &
sampler=$!
trap 'kill "$sampler" 2>/dev/null || true' EXIT

echo "Profile $profile: $users users for ${DURATION:-3m} against $url"
# Exit code 1 only means some requests failed; those are in the results.
LOAD_PROFILE="$profile" locust -f load-testing/locustfile.py --headless --only-summary \
  --host "$url" --users "$users" --spawn-rate "$rate" --run-time "${DURATION:-3m}" --stop-timeout 10 \
  --csv "$out/locust" --html "$out/report.html" || [ $? -eq 1 ]
python3 load-testing/compare_results.py "$out"
