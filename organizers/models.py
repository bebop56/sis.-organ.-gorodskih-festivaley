"""Модели приложения organizers: организатор фестиваля (ПР9–ПР10)."""
from django.db import models


class Organizer(models.Model):
    """Организатор фестивалей.

    Модель описывает участника предметной области, а не учётную запись
    Django: она не даёт прав входа в административную панель.
    """

    name = models.CharField(
        "имя", max_length=100, help_text="Имя или название организации."
    )
    email = models.EmailField(
        "e-mail",
        unique=True,
        help_text="Используется для связи с организатором.",
    )

    class Meta:
        verbose_name = "организатор"
        verbose_name_plural = "организаторы"
        ordering = ("name",)

    def __str__(self) -> str:
        """Имя организатора с адресом электронной почты."""
        return f"{self.name} <{self.email}>"

    def festivals_count(self) -> int:
        """Количество закреплённых фестивалей (для Django Admin)."""
        return self.festivals.count()

    festivals_count.short_description = "Фестивалей"
