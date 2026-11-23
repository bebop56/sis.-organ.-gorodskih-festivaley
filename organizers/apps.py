"""Конфигурация приложения organizers."""
from django.apps import AppConfig


class OrganizersConfig(AppConfig):
    """Настройки приложения, в том числе название в административной панели."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "organizers"
    verbose_name = "Организаторы"
