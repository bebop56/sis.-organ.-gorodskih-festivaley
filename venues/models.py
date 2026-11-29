"""Модели приложения venues: городская площадка (ПР9–ПР10)."""
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from unidecode import unidecode


def make_venue_slug(name, pk=None):
    """Сформировать латинский slug из названия площадки."""
    base_slug = slugify(unidecode(name)) or "venue"
    return f"{base_slug}-{pk}" if pk is not None else base_slug


class Venue(models.Model):
    """Площадка, на которой проводится фестиваль.

    Связь с фестивалями задаётся в модели Festival через ForeignKey
    (обратное имя – related_name="festivals"). В ПР10 добавлен slug:
    подробная страница открывается по текстовому идентификатору.
    """

    name = models.CharField(
        "название",
        max_length=120,
        help_text="Полное название площадки, которое увидят посетители.",
    )
    address = models.CharField(
        "адрес",
        max_length=200,
        blank=True,
        help_text="Необязательный адрес площадки.",
    )
    capacity = models.PositiveIntegerField(
        "вместимость, чел.",
        validators=[MinValueValidator(1)],
        help_text="Сколько посетителей вмещает площадка.",
    )
    slug = models.SlugField(
        "URL-идентификатор",
        max_length=180,
        unique=True,
        editable=False,
        help_text="Формируется автоматически из названия и ID.",
    )
    image = models.ImageField(
        "изображение",
        upload_to="venues/",
        blank=True,
        null=True,
        help_text="Фотография площадки для карточки (необязательна).",
    )

    class Meta:
        verbose_name = "площадка"
        verbose_name_plural = "площадки"
        ordering = ("-capacity", "name")

    def __str__(self) -> str:
        """Название площадки с вместимостью."""
        return f"{self.name} (до {self.capacity} чел.)"

    def save(self, *args, **kwargs):
        """Автоматически заполнить slug у новой площадки."""
        if not self.slug:
            if self.pk is None:
                # Сначала сохраняем объект, чтобы получить первичный ключ.
                super().save(*args, **kwargs)
                self.slug = make_venue_slug(self.name, self.pk)
                super().save(update_fields=["slug"])
                return
            self.slug = make_venue_slug(self.name, self.pk)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        """Адрес подробной страницы площадки по slug."""
        return reverse("venues:detail", kwargs={"slug": self.slug})

    def is_suitable_for(self, visitors: int) -> bool:
        """Проверить, вмещает ли площадка указанное число посетителей."""
        return self.capacity >= visitors

    def festivals_count(self) -> int:
        """Количество закреплённых фестивалей (для Django Admin)."""
        return self.festivals.count()

    festivals_count.short_description = "Фестивалей"
