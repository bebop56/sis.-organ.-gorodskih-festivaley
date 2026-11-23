"""Модели приложения organizers (ПР9): организатор фестиваля."""
from django.db import models


class Organizer(models.Model):
    """Организатор фестивалей.

    Соответствует таблице organizers базы данных ПР7. Модель описывает
    участника предметной области, а не учётную запись Django: она не даёт
    прав входа в административную панель.
    """

    name = models.CharField("имя", max_length=100)
    email = models.EmailField("e-mail", unique=True)

    class Meta:
        verbose_name = "организатор"
        verbose_name_plural = "организаторы"
        ordering = ("name",)

    def __str__(self) -> str:
        """Имя организатора с адресом электронной почты."""
        return f"{self.name} <{self.email}>"
