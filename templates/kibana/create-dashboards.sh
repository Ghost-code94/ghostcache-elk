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

curl -fsS \
  -u "$KIBANA_USERNAME:$KIBANA_PASSWORD" \
  -X POST "$KIBANA_URL/api/saved_objects/_import?overwrite=true" \
  -H "kbn-xsrf: ghostcache-observability" \
  -F "file=@${NDJSON_FILE}"

printf '\nKibana dashboards imported from %s\n' "$NDJSON_FILE"
