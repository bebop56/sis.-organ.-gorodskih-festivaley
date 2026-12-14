"""Конфигурация Gunicorn для FestCity (ПР14).

Запуск:
    gunicorn --config gunicorn.conf.py festcity.wsgi:application
"""
import multiprocessing
import os

bind = os.environ.get("GUNICORN_BIND", "127.0.0.1:8001")
workers = int(
    os.environ.get(
        "GUNICORN_WORKERS",
        max(2, multiprocessing.cpu_count() * 2 + 1),
    )
)
threads = int(os.environ.get("GUNICORN_THREADS", "2"))
worker_class = "gthread"

timeout = 60
graceful_timeout = 30
keepalive = 5
max_requests = 1000
max_requests_jitter = 100

# Журнал контейнера/сервиса: systemd складывает вывод в journalctl.
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("GUNICORN_LOGLEVEL", "info")

# Доверять X-Forwarded-* только локальному Nginx.
forwarded_allow_ips = "127.0.0.1"
proxy_allow_ips = "127.0.0.1"
