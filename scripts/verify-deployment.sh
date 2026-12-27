#!/usr/bin/env bash
# Check the deployment in the current Kubernetes context.
#   bash scripts/verify-deployment.sh [BASE_URL]
# BASE_URL defaults to the Minikube node's address on port 30080.
set -euo pipefail
cd "$(dirname "$0")/.."
k() { kubectl -n taskflow "$@"; }

echo "== Pods, services, autoscaler and storage"
k get pods -o wide
k get services,hpa,pvc

echo "== Every deployment is available"
k wait --for=condition=Available deployment --all --timeout=120s

echo "== Database connectivity"
for item in task-service:8001 user-service:8002; do
  service="${item%:*}" port="${item#*:}"
  printf '%s: ' "$service"
  k exec "deployment/$service" -- python -c \
    "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:$port/ready', timeout=5).read().decode())"
done
# shellcheck disable=SC2016  # the variables belong to the database container
k exec deployment/postgres -- sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT count(*) || '"' tables'"' FROM information_schema.tables WHERE table_schema LIKE '"'taskflow_%'"'"'

echo "== Application through the frontend"
url="${1:-http://$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}'):30080}"
bash scripts/smoke-test.sh "$url"
