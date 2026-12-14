#!/usr/bin/env bash
# FestCity: обновление уже развёрнутого приложения (ПР14).
# Запуск от root после git pull / rsync нового кода:
#   bash deploy/deploy.sh
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/festcity}"
APP_USER="${APP_USER:-festcity}"
ENV_FILE="${ENV_FILE:-/etc/festcity/festcity.env}"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ $EUID -ne 0 ]]; then
    echo "Запустите скрипт от root" >&2
    exit 1
fi

if [[ "$SRC_DIR" != "$APP_DIR" ]]; then
    rsync -a --delete \
        --exclude venv --exclude .venv --exclude .git \
        --exclude __pycache__ --exclude '*.pyc' \
        --exclude .pytest_cache --exclude db.sqlite3 \
        --exclude reports --exclude media --exclude staticfiles \
        "$SRC_DIR/" "$APP_DIR/"
    chown -R "$APP_USER:www-data" "$APP_DIR"
fi

run_as_app() {
    local command="$1"
    runuser -u "$APP_USER" -- env HOME="/home/$APP_USER" bash -c \
        "set -a; . '$ENV_FILE'; set +a; cd '$APP_DIR'; $command"
}

run_as_app "./venv/bin/pip install --quiet -r requirements-prod.txt"
run_as_app "./venv/bin/python manage.py migrate --noinput"
run_as_app "./venv/bin/python manage.py collectstatic --noinput"
run_as_app "./venv/bin/python manage.py check --deploy"

systemctl restart festcity
nginx -t
systemctl reload nginx
sleep 2
curl -skS --max-time 10 https://localhost/healthz/ || true
