#!/usr/bin/env bash
# FestCity: сводка состояния сервера для отчёта и мониторинга (ПР14).
set -uo pipefail

echo "== Дата и хост =="
date -Is
hostnamectl 2>/dev/null | sed -n '1,6p' || uname -a
echo
echo "== Загрузка и память =="
uptime
free -h
echo
echo "== Диск =="
df -h /
echo
echo "== Сервисы =="
for service in festcity nginx postgresql fail2ban; do
    printf '%-12s %s\n' "$service" \
        "$(systemctl is-active "$service" 2>/dev/null || echo unknown)"
done
echo
echo "== Health-check =="
curl -skS --max-time 10 https://localhost/healthz/ || true
echo
echo
echo "== Версии =="
/opt/festcity/venv/bin/python --version
/opt/festcity/venv/bin/python -c 'import django; print("Django", django.get_version())'
nginx -v 2>&1
psql --version
echo
echo "== Таймеры =="
systemctl list-timers --all --no-pager 2>/dev/null | \
    grep -E 'festcity|NEXT' || true
echo
echo "== Последние записи мониторинга =="
journalctl -t festcity-health -n 3 --no-pager 2>/dev/null || true
