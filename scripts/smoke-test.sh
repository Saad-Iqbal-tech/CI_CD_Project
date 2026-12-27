#!/usr/bin/env bash
# Check a running TaskFlow from outside: page, both APIs, database, and the
# call from Task Service to User Service. Removes what it creates.
#   bash scripts/smoke-test.sh http://localhost:8080
set -euo pipefail
url="${1:?Usage: smoke-test.sh BASE_URL}"
url="${url%/}"
task="" user=""

request() { curl -sS --max-time 10 -H 'Content-Type: application/json' "$@"; }
code() { request -o /dev/null -w '%{http_code}' "$@"; }
id_of() { sed -n 's/^{"id":\([0-9]*\).*/\1/p'; }
expect() {
  if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (expected $2, got $3)"; exit 1; fi
}
cleanup() {
  [ -z "$task" ] || code -X DELETE "$url/api/tasks/$task" > /dev/null || true
  [ -z "$user" ] || code -X DELETE "$url/api/users/$user" > /dev/null || true
}
trap cleanup EXIT

expect "frontend page loads" 200 "$(code "$url/")"
expect "Task Service reads from the database" 200 "$(code "$url/api/tasks/stats")"
expect "User Service reads from the database" 200 "$(code "$url/api/users")"

user=$(request "$url/api/users" -d "{\"name\":\"Smoke test\",\"email\":\"smoke-$$-$RANDOM@example.com\"}" | id_of)
expect "user is created" yes "$([ -n "$user" ] && echo yes || echo no)"
task=$(request "$url/api/tasks" -d "{\"title\":\"Smoke test\",\"assigned_user_id\":$user}" | id_of)
expect "task is created for that user" yes "$([ -n "$task" ] && echo yes || echo no)"
expect "unknown assignee is refused" 422 "$(code "$url/api/tasks" -d '{"title":"x","assigned_user_id":2147483647}')"
expect "status changes" 200 "$(code -X PATCH "$url/api/tasks/$task/status" -d '{"status":"done"}')"
expect "task is deleted" 204 "$(code -X DELETE "$url/api/tasks/$task")"
task=""
echo "All smoke tests passed for $url"
