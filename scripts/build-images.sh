#!/usr/bin/env bash
# Build the three images, and optionally push them to Docker Hub.
#   DOCKERHUB_NAMESPACE=yourname IMAGE_TAG=1.0.1 bash scripts/build-images.sh [--push]
# Run "docker login" before using --push.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${DOCKERHUB_NAMESPACE:?Set DOCKERHUB_NAMESPACE to your Docker Hub username}"
: "${IMAGE_TAG:?Set IMAGE_TAG, for example 1.0.1}"

for service in frontend task-service user-service; do
  docker build --build-arg APP_VERSION="$IMAGE_TAG" \
    -t "$DOCKERHUB_NAMESPACE/taskflow-$service:$IMAGE_TAG" "$service"
done
if [ "${1:-}" = "--push" ]; then
  for service in frontend task-service user-service; do
    docker push "$DOCKERHUB_NAMESPACE/taskflow-$service:$IMAGE_TAG"
  done
fi
