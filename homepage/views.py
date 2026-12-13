"""Представления главной страницы FestCity (ПР9–ПР10, ПР13: TemplateView)."""
from django.db.models import Count, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import render
from django.views.generic import TemplateView

from festivals.models import Festival
from venues.models import Venue


class HomePageView(TemplateView):
    """Главная страница: сводка по базе и ближайшие фестивали.

    Шаблон задаётся атрибутом `template_name`, а данные для него
    собираются в `get_context_data()`: сводка считается агрегатными
    функциями ORM, список ближайших фестивалей — методом менеджера
    `upcoming()`, объединяющим фильтрацию по статусу и дате, сортировку
    и срез.
    """

    template_name = "homepage/index.html"

    def get_context_data(self, **kwargs):
        """Добавить в контекст сводку по базе и ближайшие фестивали."""
        context = super().get_context_data(**kwargs)
        venues_stats = Venue.objects.aggregate(
            venues_count=Count("id"),
            capacity_total=Coalesce(Sum("capacity"), 0),
        )
        festivals_stats = Festival.objects.active().aggregate(
            festivals=Count("id"),
            visitors=Coalesce(Sum("expected_visitors"), 0),
        )
        upcoming = (
            Festival.objects.upcoming()
            .select_related("venue")
            .order_by("festival_date")[:3]
        )
        context.update(
            {
                "venues_count": venues_stats["venues_count"],
                "capacity_total": venues_stats["capacity_total"],
                "stats": festivals_stats,
                "upcoming": upcoming,
            }
        )
        return context


def page_not_found(request, exception):
    """Собственная страница ошибки 404."""
    return render(request, "homepage/404.html", status=404)
