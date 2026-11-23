"""Модели приложения venues (ПР9): городская площадка."""
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class Venue(models.Model):
    """Площадка, на которой проводится фестиваль.

    Соответствует таблице venues базы данных ПР7: название, необязательный
    адрес и вместимость. Связь с фестивалями задаётся в модели Festival
    через ForeignKey (обратное имя – related_name="festivals").
    """

    name = models.CharField("название", max_length=120)
    address = models.CharField("адрес", max_length=200, blank=True)
    capacity = models.PositiveIntegerField(
        "вместимость, чел.",
        validators=[MinValueValidator(1)],
        help_text="Сколько посетителей вмещает площадка.",
    )

    class Meta:
        verbose_name = "площадка"
        verbose_name_plural = "площадки"
        ordering = ("-capacity", "name")

    def __str__(self) -> str:
        """Название площадки с вместимостью."""
        return f"{self.name} (до {self.capacity} чел.)"

    def get_absolute_url(self) -> str:
        """Адрес страницы площадки на сайте."""
        return reverse("venues:detail", args=[self.pk])

    def is_suitable_for(self, visitors: int) -> bool:
        """Проверить, вмещает ли площадка указанное число посетителей."""
        return self.capacity >= visitors
