#!/usr/bin/env bash
# Deploy TaskFlow to the current Kubernetes context.
#   DOCKERHUB_NAMESPACE=yourname IMAGE_TAG=1.0.1 bash scripts/deploy.sh
# The first deployment also needs POSTGRES_USER and POSTGRES_PASSWORD. Later
# ones reuse the stored Secret: PostgreSQL only reads the password when it
# creates the database, so changing the Secret alone would lock the app out.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
: "${DOCKERHUB_NAMESPACE:?Set DOCKERHUB_NAMESPACE to your Docker Hub username}"
: "${IMAGE_TAG:?Set IMAGE_TAG to a tag that exists on Docker Hub}"
timeout="${ROLLOUT_TIMEOUT:-240s}"
k() { kubectl -n taskflow "$@"; }

explain_failure() {
  echo "--- Deployment failed. Current state: ---"
  k get pods -o wide || true
  k get events --sort-by=.lastTimestamp | tail -n 20 || true
  echo "The previous version keeps running: a new pod must be ready before an old one is removed."
}
trap explain_failure ERR

echo "Context: $(kubectl config current-context)   Images: $DOCKERHUB_NAMESPACE/taskflow-*:$IMAGE_TAG"
kubectl apply -f kubernetes/namespace.yaml

if ! k get secret taskflow-db > /dev/null 2>&1; then
  : "${POSTGRES_USER:?First deployment: set POSTGRES_USER}"
  : "${POSTGRES_PASSWORD:?First deployment: set POSTGRES_PASSWORD}"
  # Through a pipe, so the password is not visible in the process list.
  printf 'POSTGRES_USER=%s\nPOSTGRES_PASSWORD=%s\n' "$POSTGRES_USER" "$POSTGRES_PASSWORD" |
    k create secret generic taskflow-db --from-env-file=/dev/stdin
fi

k create configmap postgres-init --from-file=database/init.sql --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f kubernetes/configmap.yaml -f kubernetes/storage/ -f kubernetes/postgres/
k rollout status deployment/postgres --timeout="$timeout"

# Services first: Nginx needs the names task-service and user-service to exist.
for service in user-service task-service frontend; do
  kubectl apply -f "kubernetes/$service/service.yaml"
done
for service in user-service task-service frontend; do
  sed -e "s|DOCKERHUB_NAMESPACE/|$DOCKERHUB_NAMESPACE/|" -e "s|:IMAGE_TAG|:$IMAGE_TAG|" \
    "kubernetes/$service/deployment.yaml" | kubectl apply -f -
done
kubectl apply -f kubernetes/hpa/
for service in user-service task-service frontend; do
  k rollout status "deployment/$service" --timeout="$timeout"
done
echo "TaskFlow $IMAGE_TAG is deployed."
