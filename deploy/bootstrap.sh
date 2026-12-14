#!/usr/bin/env bash
# FestCity: подготовка Ubuntu Server и первый деплой (ПР14).
#
# Запуск на чистом сервере от root:
#   DOMAIN=festcity.example.ru bash deploy/bootstrap.sh
#
# Скрипт идемпотентен: повторный запуск обновляет код и перезапускает
# сервисы, не удаляя базу и секреты из /etc/festcity/festcity.env.
set -euo pipefail

APP_NAME="festcity"
APP_DIR="${APP_DIR:-/opt/festcity}"
APP_USER="${APP_USER:-festcity}"
APP_GROUP="${APP_GROUP:-www-data}"
ENV_DIR="${ENV_DIR:-/etc/festcity}"
ENV_FILE="$ENV_DIR/festcity.env"
ADMIN_FILE="$ENV_DIR/admin_password"
LOG_DIR="${LOG_DIR:-/var/log/festcity}"
MEDIA_DIR="${MEDIA_DIR:-/var/lib/festcity/media}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/festcity}"
DOMAIN="${DOMAIN:-localhost}"
DB_NAME="${DB_NAME:-festcity}"
DB_USER="${DB_USER:-festcity}"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ $EUID -ne 0 ]]; then
    echo "Запустите скрипт от root: sudo bash deploy/bootstrap.sh" >&2
    exit 1
fi

log() {
    printf '\n\033[1;34m==> %s\033[0m\n' "$*"
}

run_as_app() {
    local command="$1"
    runuser -u "$APP_USER" -- env HOME="/home/$APP_USER" bash -c \
        "set -a; . '$ENV_FILE'; set +a; cd '$APP_DIR'; $command"
}

log "1/12: установка пакетов"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq \
    python3 python3-venv python3-pip \
    nginx postgresql postgresql-contrib \
    ufw fail2ban unattended-upgrades \
    rsync curl openssl ca-certificates \
    libpq-dev build-essential

log "2/12: пользователь сервиса и каталоги"
if ! id "$APP_USER" >/dev/null 2>&1; then
    useradd --system --create-home --home-dir "/home/$APP_USER" \
        --shell /bin/bash "$APP_USER"
fi
install -d -m 0750 -o "$APP_USER" -g "$APP_GROUP" "$APP_DIR"
install -d -m 0750 -o root -g "$APP_USER" "$ENV_DIR"
install -d -m 0750 -o "$APP_USER" -g "$APP_USER" "$LOG_DIR"
install -d -m 0750 -o "$APP_USER" -g "$APP_GROUP" "$MEDIA_DIR"
install -d -m 0750 -o "$APP_USER" -g "$APP_USER" "$BACKUP_DIR"

log "3/12: копирование приложения в $APP_DIR"
if [[ "$SRC_DIR" != "$APP_DIR" ]]; then
    rsync -a --delete \
        --exclude venv --exclude .venv --exclude .git \
        --exclude __pycache__ --exclude '*.pyc' \
        --exclude .pytest_cache --exclude db.sqlite3 \
        --exclude reports --exclude media --exclude staticfiles \
        "$SRC_DIR/" "$APP_DIR/"
fi
if [[ -d "$SRC_DIR/media" ]]; then
    rsync -a "$SRC_DIR/media/" "$MEDIA_DIR/"
fi
chown -R "$APP_USER:$APP_GROUP" "$APP_DIR" "$MEDIA_DIR"
find "$APP_DIR" -path "$APP_DIR/venv" -prune -o \
    -type d -exec chmod 0750 {} +
find "$APP_DIR" -path "$APP_DIR/venv" -prune -o \
    -type f -exec chmod 0640 {} +
find "$APP_DIR/deploy" -type f -name '*.sh' -exec chmod 0750 {} +
find "$MEDIA_DIR" -type d -exec chmod 0750 {} +
find "$MEDIA_DIR" -type f -exec chmod 0640 {} +

log "4/12: файл переменных окружения"
if [[ ! -f "$ENV_FILE" ]]; then
    SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')"
    DB_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
    ADMIN_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(12))')"
    cat > "$ENV_FILE" <<EOF
DJANGO_SETTINGS_MODULE=festcity.settings_prod
DJANGO_SECRET_KEY=$SECRET_KEY
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=$DOMAIN,localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=https://$DOMAIN,https://localhost
POSTGRES_DB=$DB_NAME
POSTGRES_USER=$DB_USER
POSTGRES_PASSWORD=$DB_PASSWORD
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
DB_CONN_MAX_AGE=60
DJANGO_SECURE_SSL_REDIRECT=1
DJANGO_SECURE_COOKIES=1
DJANGO_HSTS_SECONDS=31536000
DJANGO_STATIC_ROOT=$APP_DIR/staticfiles
DJANGO_MEDIA_ROOT=$MEDIA_DIR
DJANGO_LOG_DIR=$LOG_DIR
DJANGO_LOG_TO_FILE=1
APP_VERSION=14.0
GUNICORN_BIND=127.0.0.1:8001
GUNICORN_WORKERS=3
GUNICORN_THREADS=2
EOF
    printf '%s\n' "$ADMIN_PASSWORD" > "$ADMIN_FILE"
    chmod 0640 "$ENV_FILE"
    chmod 0600 "$ADMIN_FILE"
    chown root:"$APP_USER" "$ENV_FILE"
    chown root:root "$ADMIN_FILE"
fi
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
ADMIN_PASSWORD="$(cat "$ADMIN_FILE" 2>/dev/null || echo 'FestCity2026!')"

log "5/12: PostgreSQL (роль, база, параметры)"
systemctl enable --now postgresql
if ! sudo -u postgres psql -tAc \
    "SELECT 1 FROM pg_roles WHERE rolname='$DB_USER'" | grep -q 1; then
    sudo -u postgres psql -v ON_ERROR_STOP=1 -c \
        "CREATE ROLE \"$DB_USER\" LOGIN PASSWORD '$POSTGRES_PASSWORD';"
else
    sudo -u postgres psql -v ON_ERROR_STOP=1 -c \
        "ALTER ROLE \"$DB_USER\" WITH LOGIN PASSWORD '$POSTGRES_PASSWORD';"
fi
if ! sudo -u postgres psql -tAc \
    "SELECT 1 FROM pg_database WHERE datname='$DB_NAME'" | grep -q 1; then
    sudo -u postgres createdb -O "$DB_USER" "$DB_NAME"
fi
sudo -u postgres psql -v ON_ERROR_STOP=1 -c \
    "ALTER DATABASE \"$DB_NAME\" OWNER TO \"$DB_USER\";" >/dev/null

PG_VERSION="$(ls /etc/postgresql | sort -V | tail -1)"
PG_CONF="/etc/postgresql/$PG_VERSION/main/postgresql.conf"
if ! grep -q "FestCity production tuning" "$PG_CONF"; then
    cat >> "$PG_CONF" <<'EOF'

# FestCity production tuning (ПР14)
listen_addresses = 'localhost'
shared_buffers = 256MB
effective_cache_size = 768MB
work_mem = 8MB
maintenance_work_mem = 64MB
max_connections = 50
checkpoint_completion_target = 0.9
wal_compression = on
EOF
fi
systemctl restart postgresql

log "6/12: виртуальное окружение и зависимости"
if [[ ! -x "$APP_DIR/venv/bin/python" ]]; then
    python3 -m venv "$APP_DIR/venv"
fi
"$APP_DIR/venv/bin/pip" install --quiet --upgrade pip wheel
"$APP_DIR/venv/bin/pip" install --quiet -r "$APP_DIR/requirements-prod.txt"
chown -R "$APP_USER:$APP_GROUP" "$APP_DIR/venv"

log "7/12: миграции, демонстрационные данные, статика"
run_as_app "./venv/bin/python manage.py migrate --noinput"
FESTIVALS_COUNT="$(run_as_app \
    "./venv/bin/python manage.py shell -c \
    'from festivals.models import Festival; print(Festival.objects.count())'" \
    | tail -1)"
if [[ "$FESTIVALS_COUNT" == "0" ]]; then
    run_as_app "./venv/bin/python manage.py load_festival_data"
fi
run_as_app "./venv/bin/python manage.py collectstatic --noinput"
run_as_app "./venv/bin/python manage.py check --deploy"

HAS_ADMIN="$(run_as_app \
    "./venv/bin/python manage.py shell -c \
    'from django.contrib.auth import get_user_model; \
    print(get_user_model().objects.filter(is_superuser=True).exists())'" \
    | tail -1)"
if [[ "$HAS_ADMIN" != "True" ]]; then
    run_as_app "DJANGO_SUPERUSER_PASSWORD='$ADMIN_PASSWORD' \
        ./venv/bin/python manage.py createsuperuser --noinput \
        --username admin --email admin@example.com"
fi

log "8/12: TLS-сертификат"
if [[ ! -f /etc/ssl/certs/festcity.crt ]]; then
    openssl req -x509 -nodes -newkey rsa:4096 -days 365 \
        -keyout /etc/ssl/private/festcity.key \
        -out /etc/ssl/certs/festcity.crt \
        -subj "/C=RU/ST=Moscow/L=Moscow/O=FestCity/CN=$DOMAIN" \
        -addext "subjectAltName=DNS:$DOMAIN,DNS:localhost,IP:127.0.0.1" \
        >/dev/null 2>&1
    chmod 0600 /etc/ssl/private/festcity.key
    chmod 0644 /etc/ssl/certs/festcity.crt
fi

log "9/12: Nginx"
sed "s/__DOMAIN__/$DOMAIN/g" \
    "$APP_DIR/deploy/nginx/festcity.conf" \
    > /etc/nginx/sites-available/festcity
ln -sf /etc/nginx/sites-available/festcity \
    /etc/nginx/sites-enabled/festcity
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable --now nginx
systemctl reload nginx

log "10/12: systemd-сервисы приложения, мониторинга и бэкапа"
install -m 0644 "$APP_DIR/deploy/festcity.service" \
    /etc/systemd/system/festcity.service
install -m 0644 "$APP_DIR/deploy/festcity-health.service" \
    /etc/systemd/system/festcity-health.service
install -m 0644 "$APP_DIR/deploy/festcity-health.timer" \
    /etc/systemd/system/festcity-health.timer
install -m 0644 "$APP_DIR/deploy/festcity-backup.service" \
    /etc/systemd/system/festcity-backup.service
install -m 0644 "$APP_DIR/deploy/festcity-backup.timer" \
    /etc/systemd/system/festcity-backup.timer
systemctl daemon-reload
systemctl enable --now festcity
systemctl enable --now festcity-health.timer
systemctl enable --now festcity-backup.timer
systemctl start festcity-backup.service || true

log "11/12: брандмауэр, fail2ban, автообновления"
ufw allow OpenSSH >/dev/null 2>&1 || true
ufw allow 'Nginx Full' >/dev/null 2>&1 || true
ufw --force enable >/dev/null 2>&1 || \
    echo "WARN: ufw недоступен в этом окружении (WSL); на VPS включится."
install -m 0644 "$APP_DIR/deploy/fail2ban/festcity.local" \
    /etc/fail2ban/jail.d/festcity.local
systemctl enable --now fail2ban >/dev/null 2>&1 || \
    echo "WARN: fail2ban не запустился (ограничение ядра WSL)."
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
systemctl enable --now unattended-upgrades >/dev/null 2>&1 || true

log "12/12: проверка"
sleep 2
curl -skS --max-time 10 https://localhost/healthz/ || true
echo
systemctl --no-pager --lines=0 status festcity nginx postgresql || true
ufw status verbose 2>/dev/null || true

cat <<EOF

FestCity развёрнут.
  Сайт:       https://$DOMAIN/
  Админка:    https://$DOMAIN/admin/
  Health:     https://$DOMAIN/healthz/
  Логин:      admin
  Пароль:     $ADMIN_PASSWORD  (файл $ADMIN_FILE)

Самоподписанный сертификат заменяется на Let's Encrypt:
  apt install certbot python3-certbot-nginx
  certbot --nginx -d $DOMAIN --redirect -m admin@$DOMAIN --agree-tos -n
EOF
