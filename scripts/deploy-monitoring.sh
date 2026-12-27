#!/usr/bin/env bash
# Deploy Prometheus, kube-state-metrics and Grafana.
#   GRAFANA_ADMIN_PASSWORD='choose-one' bash scripts/deploy-monitoring.sh
# The password is only needed the first time.
set -euo pipefail
cd "$(dirname "$0")/.."
k() { kubectl -n taskflow-monitoring "$@"; }

kubectl apply -f kubernetes/monitoring/namespace.yaml
if ! k get secret grafana-admin > /dev/null 2>&1; then
  : "${GRAFANA_ADMIN_PASSWORD:?First deployment: set GRAFANA_ADMIN_PASSWORD}"
  printf '%s' "$GRAFANA_ADMIN_PASSWORD" | k create secret generic grafana-admin --from-file=password=/dev/stdin
fi
k create configmap prometheus-config --from-file=monitoring/prometheus/prometheus.yml \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f kubernetes/monitoring/
k rollout restart deployment/prometheus > /dev/null  # reload its configuration
for name in prometheus kube-state-metrics grafana; do
  k rollout status "deployment/$name" --timeout=300s
done
