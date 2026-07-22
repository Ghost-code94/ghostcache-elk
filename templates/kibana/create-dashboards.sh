#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
KIBANA_URL="${KIBANA_URL:-http://kibana:5601}"
KIBANA_USERNAME="${KIBANA_USERNAME:-elastic}"
KIBANA_PASSWORD="${KIBANA_PASSWORD:?Set KIBANA_PASSWORD}"
NDJSON_FILE="${KIBANA_NDJSON_FILE:-$SCRIPT_DIR/ghostcache-dashboards.ndjson}"

attempt=0
while [ "$attempt" -lt 60 ]; do
  if curl -fsS -u "$KIBANA_USERNAME:$KIBANA_PASSWORD" "$KIBANA_URL/api/status" >/dev/null; then
    break
  fi
  attempt=$((attempt + 1))
  sleep 2
done

deprecated_saved_objects="
dashboard:ghostcache-cache-session-manager-dashboard
dashboard:ghostcache-manager-grpc-logs-dashboard
dashboard:ghostcache-manager-redis-dashboard
dashboard:ghostcache-mindmap-codex-logs-dashboard
visualization:ghostcache-manager-events-over-time
visualization:ghostcache-manager-events-by-service
visualization:ghostcache-manager-events-by-level
visualization:ghostcache-manager-loggers
visualization:ghostcache-redis-unavailable-events
visualization:ghostcache-manager-grpc-events-over-time
visualization:ghostcache-manager-grpc-total-events
visualization:ghostcache-manager-grpc-status-codes
visualization:ghostcache-manager-grpc-methods
visualization:ghostcache-manager-grpc-slowest-methods
visualization:ghostcache-manager-grpc-result-types
visualization:ghostcache-manager-grpc-result-values
visualization:ghostcache-manager-redis-events-over-time
visualization:ghostcache-manager-redis-unavailable-total
visualization:ghostcache-manager-redis-events-by-service
visualization:ghostcache-manager-redis-readiness
visualization:ghostcache-manager-redis-log-levels
visualization:ghostcache-extended-events-over-time
visualization:ghostcache-extended-error-total
visualization:ghostcache-extended-events-by-service
visualization:ghostcache-extended-events-by-level
visualization:ghostcache-mindmap-grpc-methods
visualization:ghostcache-mindmap-grpc-statuses
visualization:ghostcache-aac-worker-events
visualization:ghostcache-ai-foundation-paths
"

for saved_object in $deprecated_saved_objects; do
  object_type=${saved_object%%:*}
  object_id=${saved_object#*:}
  status=$(curl -sS -o /dev/null -w '%{http_code}' \
    -u "$KIBANA_USERNAME:$KIBANA_PASSWORD" \
    -X DELETE "$KIBANA_URL/api/saved_objects/$object_type/$object_id" \
    -H "kbn-xsrf: ghostcache-observability")
  case "$status" in
    200|404) ;;
    *)
      printf 'Failed to remove deprecated Kibana object %s (HTTP %s)\n' "$saved_object" "$status" >&2
      exit 1
      ;;
  esac
done

curl -fsS \
  -u "$KIBANA_USERNAME:$KIBANA_PASSWORD" \
  -X POST "$KIBANA_URL/api/saved_objects/_import?overwrite=true" \
  -H "kbn-xsrf: ghostcache-observability" \
  -F "file=@${NDJSON_FILE}"

printf '\nKibana dashboards imported from %s\n' "$NDJSON_FILE"
