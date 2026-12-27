#!/usr/bin/env bash
# Start a separate, temporary copy of TaskFlow and run the Selenium tests on it.
#   IMAGE_PREFIX=yourname IMAGE_TAG=1.0.1 bash scripts/run-functional-tests.sh
# Reports, logs and failure screenshots go to reports/functional/.
set -euo pipefail
cd "$(dirname "$0")/.."

export IMAGE_PREFIX="${IMAGE_PREFIX:-taskflow}" IMAGE_TAG="${IMAGE_TAG:-local}"
export FRONTEND_PORT=0  # any free port; the tests use the Docker network
export POSTGRES_PASSWORD="ci-$RANDOM$RANDOM$RANDOM"  # this database is thrown away
project="${COMPOSE_CI_PROJECT:-taskflow-ci}"
runner="$project-selenium"
reports="$PWD/reports/functional"
compose() { docker compose -p "$project" --env-file /dev/null "$@"; }

rm -rf "$reports"
mkdir -p "$reports"
cleanup() {
  compose logs --no-color > "$reports/application.log" 2>&1 || true
  compose down --volumes --remove-orphans > /dev/null 2>&1 || true
  docker image rm "$runner" > /dev/null 2>&1 || true
}
trap cleanup EXIT

docker build -t "$runner" tests/functional
compose up -d --no-build --wait --wait-timeout 180
# --user keeps the report files owned by the current user, not root.
docker run --rm --user "$(id -u):$(id -g)" --network "${project}_taskflow" \
  -e BASE_URL=http://frontend -e SCREENSHOT_DIR=/reports/screenshots \
  -v "$reports:/reports" "$runner"
