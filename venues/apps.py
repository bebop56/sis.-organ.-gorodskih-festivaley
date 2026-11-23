"""Конфигурация приложения venues."""
from django.apps import AppConfig


class VenuesConfig(AppConfig):
    """Настройки приложения, в том числе название в административной панели."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "venues"
    verbose_name = "Площадки"
