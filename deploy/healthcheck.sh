#!/usr/bin/env bash
# FestCity: проверка доступности сайта и базы (ПР14).
set -euo pipefail

URL="${HEALTH_URL:-https://localhost/healthz/}"
BODY_FILE="$(mktemp)"
trap 'rm -f "$BODY_FILE"' EXIT

HTTP_CODE="$(curl -skS -o "$BODY_FILE" -w '%{http_code}' \
    --max-time 10 "$URL" 2>/dev/null || true)"
BODY="$(cat "$BODY_FILE" 2>/dev/null || true)"
STAMP="$(date -Is)"

if [[ "$HTTP_CODE" == "200" ]]; then
    logger -t festcity-health "OK $HTTP_CODE $URL $BODY"
    echo "$STAMP OK $HTTP_CODE $URL $BODY"
else
    logger -t festcity-health "FAIL $HTTP_CODE $URL $BODY"
    echo "$STAMP FAIL $HTTP_CODE $URL $BODY" >&2
    exit 1
fi
