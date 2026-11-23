"""Модели приложения festivals (ПР9): фестиваль и его связи."""
from datetime import date

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from organizers.models import Organizer
from venues.models import Venue


class FestivalStatus(models.TextChoices):
    """Статус фестиваля, вычисляемый по дате и признаку отмены."""

    PLANNED = "planned", "Запланирован"
    TODAY = "today", "Идёт сегодня"
    COMPLETED = "completed", "Завершён"
    CANCELLED = "cancelled", "Отменён"


class Festival(models.Model):
    """Фестиваль, закреплённый за площадкой на определённую дату.

    Соответствует таблице festivals базы данных ПР7. Связи «многие к одному»
    заданы внешними ключами: у площадки и организатора может быть много
    фестивалей, у фестиваля – ровно одна площадка и один организатор.
    on_delete=PROTECT запрещает удалять площадку или организатора, за
    которыми закреплены фестивали: сначала нужно отменить или перенести
    мероприятия.
    """

    title = models.CharField("название", max_length=200)
    venue = models.ForeignKey(
        Venue,
        verbose_name="площадка",
        on_delete=models.PROTECT,
        related_name="festivals",
    )
    organizer = models.ForeignKey(
        Organizer,
        verbose_name="организатор",
        on_delete=models.PROTECT,
        related_name="festivals",
    )
    festival_date = models.DateField("дата проведения")
    expected_visitors = models.PositiveIntegerField(
        "ожидается посетителей",
        validators=[MinValueValidator(1)],
    )
    is_cancelled = models.BooleanField("отменён", default=False)

    class Meta:
        verbose_name = "фестиваль"
        verbose_name_plural = "фестивали"
        ordering = ("festival_date", "title")
        constraints = [
            models.UniqueConstraint(
                fields=("venue", "festival_date"),
                condition=Q(is_cancelled=False),
                name="unique_active_festival_per_venue_day",
                violation_error_message=(
                    "На этой площадке уже есть активный фестиваль в этот день."
                ),
            ),
            models.CheckConstraint(
                condition=Q(expected_visitors__gt=0),
                name="festival_expected_visitors_positive",
            ),
        ]

    def __str__(self) -> str:
        """Название, площадка, дата и состояние фестиваля."""
        state = "отменён" if self.is_cancelled else "запланирован"
        return (
            f"«{self.title}» – {self.venue.name}, "
            f"{self.festival_date:%d.%m.%Y}, {state}"
        )

    def get_absolute_url(self) -> str:
        """Адрес страницы фестиваля на сайте."""
        return reverse("festivals:detail", args=[self.pk])

    @property
    def status(self) -> str:
        """Статус фестиваля: отменён, сегодня, завершён или запланирован."""
        if self.is_cancelled:
            return FestivalStatus.CANCELLED
        today = date.today()
        if self.festival_date == today:
            return FestivalStatus.TODAY
        if self.festival_date < today:
            return FestivalStatus.COMPLETED
        return FestivalStatus.PLANNED

    @property
    def status_label(self) -> str:
        """Название статуса для отображения пользователю."""
        return FestivalStatus(self.status).label

    @property
    def is_active(self) -> bool:
        """Фестиваль не отменён и ещё не прошёл."""
        return not self.is_cancelled and self.festival_date >= date.today()

    def days_left(self, today: date | None = None) -> int:
        """Сколько дней осталось до фестиваля (отрицательное – уже прошёл)."""
        return (self.festival_date - (today or date.today())).days

    @property
    def load_percent(self) -> int:
        """Заполненность площадки в процентах от её вместимости."""
        if not self.venue.capacity:
            return 0
        return round(self.expected_visitors * 100 / self.venue.capacity)

    def cancel(self) -> None:
        """Отменить фестиваль: площадка на эту дату освобождается."""
        self.is_cancelled = True
        self.save(update_fields=["is_cancelled"])
