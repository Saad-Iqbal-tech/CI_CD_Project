#!/usr/bin/env bash
# Turn Task Service autoscaling off (fixed at 2 pods) or on (2 to 5 pods), to
# measure the same workload before and after.
#   bash scripts/autoscaling.sh off|on
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
  off) kubectl -n taskflow delete hpa task-service --ignore-not-found
       kubectl -n taskflow scale deployment/task-service --replicas=2 ;;
  on)  kubectl apply -f kubernetes/hpa/ ;;
  *)   echo "Usage: autoscaling.sh off|on"; exit 2 ;;
esac
kubectl -n taskflow rollout status deployment/task-service --timeout=120s
