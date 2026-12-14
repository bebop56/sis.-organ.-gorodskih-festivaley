"""Health-check для мониторинга и балансировщика (ПР14)."""
import logging

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.utils import timezone

logger = logging.getLogger(__name__)


def health(request):
    """Проверить приложение и доступность базы данных.

    Возвращает 200, если приложение отвечает и ``SELECT 1`` выполняется,
    и 503, если база недоступна. Ответ не кэшируется, чтобы мониторинг
    видел актуальное состояние.
    """
    payload = {
        "status": "ok",
        "database": "ok",
        "version": settings.APP_VERSION,
        "time": timezone.now().isoformat(),
    }
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 - health-check не должен падать
        logger.exception("Health-check: база данных недоступна")
        payload.update(status="error", database="error")
        response = JsonResponse(payload, status=503)
    else:
        response = JsonResponse(payload)
    response["Cache-Control"] = "no-store"
    return response
