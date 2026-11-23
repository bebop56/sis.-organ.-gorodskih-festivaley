"""Модели приложения festivals: фестиваль, связи и statuses (ПР9–ПР10)."""
from datetime import date

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from organizers.models import Organizer
from venues.models import Venue


class FestivalStatus(models.TextChoices):
    """Статус фестиваля: запланирован, идёт, завершён или отменён."""

    PLANNED = "planned", "Запланирован"
    TODAY = "today", "Идёт сегодня"
    COMPLETED = "completed", "Завершён"
    CANCELLED = "cancelled", "Отменён"


# Активный фестиваль ещё не завершён и не отменён: именно он занимает
# площадку и участвует в сводках по планируемым мероприятиям.
ACTIVE_STATUSES = (FestivalStatus.PLANNED, FestivalStatus.TODAY)


class FestivalQuerySet(models.QuerySet):
    """Набор запросов фестивалей с методами предметной области."""

    def active(self):
        """Запланированные фестивали и фестивали, идущие сегодня."""
        return self.filter(status__in=ACTIVE_STATUSES)

    def cancelled(self):
        """Только отменённые фестивали."""
        return self.filter(status=FestivalStatus.CANCELLED)

    def completed(self):
        """Только завершённые фестивали."""
        return self.filter(status=FestivalStatus.COMPLETED)

    def for_date(self, festival_date):
        """Фестивали на указанную дату."""
        return self.filter(festival_date=festival_date)

    def upcoming(self, today=None):
        """Неотменённые фестивали, которые ещё не прошли."""
        return self.active().filter(festival_date__gte=today or date.today())


class FestivalManager(models.Manager.from_queryset(FestivalQuerySet)):
    """Менеджер модели Festival с расширенным QuerySet."""


class Festival(models.Model):
    """Фестиваль, закреплённый за площадкой на определённую дату.

    Связи «многие к одному» заданы внешними ключами: у площадки и
    организатора может быть много фестивалей. Параметр on_delete=PROTECT
    запрещает удалять площадку или организатора с закреплёнными
    фестивалями. В ПР10 вместо логического поля is_cancelled введено
    поле status со значениями FestivalStatus (TextChoices).
    """

    title = models.CharField(
        "название",
        max_length=200,
        help_text="Название фестиваля, отображаемое на сайте.",
    )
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
        help_text="Плановое число посетителей (больше нуля).",
    )
    status = models.CharField(
        "статус",
        max_length=20,
        choices=FestivalStatus.choices,
        default=FestivalStatus.PLANNED,
        help_text="Отменённый фестиваль не блокирует площадку.",
    )

    objects = FestivalManager()

    class Meta:
        verbose_name = "фестиваль"
        verbose_name_plural = "фестивали"
        ordering = ("festival_date", "title")
        constraints = [
            models.UniqueConstraint(
                fields=("venue", "festival_date"),
                condition=Q(status__in=ACTIVE_STATUSES),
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
        """Название, площадка, дата и статус фестиваля."""
        return (
            f"«{self.title}» – {self.venue.name}, "
            f"{self.festival_date:%d.%m.%Y}, {self.status_label.lower()}"
        )

    def get_absolute_url(self) -> str:
        """Адрес страницы фестиваля на сайте."""
        return reverse("festivals:detail", args=[self.pk])

    @staticmethod
    def status_for_date(festival_date, today=None):
        """Вычислить статус по дате, если фестиваль не отменён."""
        today = today or date.today()
        if festival_date == today:
            return FestivalStatus.TODAY
        if festival_date < today:
            return FestivalStatus.COMPLETED
        return FestivalStatus.PLANNED

    def save(self, *args, **kwargs):
        """Поддерживать статус неотменённого фестиваля актуальным."""
        if self.status != FestivalStatus.CANCELLED:
            self.status = self.status_for_date(self.festival_date)
        super().save(*args, **kwargs)

    @property
    def is_cancelled(self) -> bool:
        """Обратная совместимость: фестиваль отменён."""
        return self.status == FestivalStatus.CANCELLED

    @property
    def status_label(self) -> str:
        """Название статуса для отображения пользователю."""
        return FestivalStatus(self.status).label

    @property
    def is_active(self) -> bool:
        """Фестиваль не отменён и ещё не прошёл."""
        return (
            self.status != FestivalStatus.CANCELLED
            and self.festival_date >= date.today()
        )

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
        self.status = FestivalStatus.CANCELLED
        self.save(update_fields=["status"])

    def restore(self) -> None:
        """Вернуть фестиваль в активное состояние."""
        self.status = self.status_for_date(self.festival_date)
        self.save(update_fields=["status"])
