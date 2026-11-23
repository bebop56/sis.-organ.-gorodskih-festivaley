"""Конфигурация приложения festivals."""
from django.apps import AppConfig
from django.db.backends.signals import connection_created


def register_sqlite_unicode_functions(sender, connection, **kwargs):
    """Добавить в SQLite функцию lower() с поддержкой кириллицы.

    Встроенная функция LOWER() в SQLite меняет регистр только латинских
    букв, поэтому поиск без учёта регистра по русским названиям через
    стандартный icontains не находит слова с заглавной буквы. Собственная
    функция unicode_lower решает эту задачу и используется в ORM-выражениях
    представления списка фестивалей.
    """
    if connection.vendor != "sqlite":
        return
    connection.connection.create_function(
        "unicode_lower",
        1,
        lambda value: value.lower() if isinstance(value, str) else value,
        deterministic=True,
    )


class FestivalsConfig(AppConfig):
    """Настройки приложения, в том числе название в административной панели."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "festivals"
    verbose_name = "Фестивали"

    def ready(self):
        """Подключить функции SQLite при открытии соединения с базой."""
        connection_created.connect(
            register_sqlite_unicode_functions,
            dispatch_uid="festivals_sqlite_unicode_lower",
        )
