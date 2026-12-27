#!/usr/bin/env bash
# Remove TaskFlow resources, and nothing else. Does nothing without an option.
#   --app         the "taskflow" namespace and its PersistentVolume object
#   --monitoring  Prometheus, Grafana and their stored data
#   --docker      temporary test containers, plus DOCKERHUB_NAMESPACE/taskflow-*
#                 images on this machine (not on Docker Hub)
# Database files stay in the Minikube node at /data/taskflow-postgres. Delete
# them yourself if you want an empty database or a new database password:
#   minikube ssh -- sudo rm -rf /data/taskflow-postgres
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || { sed -n '2,10s/^# \{0,1\}//p' "$0"; exit 2; }
for option in "$@"; do
  case "$option" in
    --app)
      kubectl delete namespace taskflow --ignore-not-found --timeout=180s
      kubectl delete persistentvolume taskflow-postgres-pv --ignore-not-found --timeout=60s ;;
    --monitoring)
      kubectl delete namespace taskflow-monitoring --ignore-not-found --timeout=180s
      for name in taskflow-prometheus taskflow-kube-state-metrics; do
        kubectl delete clusterrolebinding,clusterrole "$name" --ignore-not-found
      done ;;
    --docker)
      : "${DOCKERHUB_NAMESPACE:?Set DOCKERHUB_NAMESPACE}"
      POSTGRES_PASSWORD=unused docker compose -p "${COMPOSE_CI_PROJECT:-taskflow-ci}" down --volumes --remove-orphans
      for service in frontend task-service user-service; do
        docker image ls --format '{{.Repository}}:{{.Tag}}' "$DOCKERHUB_NAMESPACE/taskflow-$service" |
          xargs -r docker image rm || true
      done ;;
    *) echo "Unknown option: $option"; exit 2 ;;
  esac
done
