"""Представления главной страницы FestCity (ПР9–ПР10: данные из ORM)."""
from django.db.models import Count, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import render

from festivals.models import Festival
from venues.models import Venue


def index(request):
    """Главная страница: сводка по базе и ближайшие фестивали.

    Сводка считается агрегатными функциями ORM, а список ближайших
    фестивалей – методом пользовательского менеджера upcoming(),
    объединяющим фильтрацию по статусу и дате, сортировку и срез.
    """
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
    context = {
        "venues_count": venues_stats["venues_count"],
        "capacity_total": venues_stats["capacity_total"],
        "stats": festivals_stats,
        "upcoming": upcoming,
    }
    return render(request, "homepage/index.html", context)


def page_not_found(request, exception):
    """Собственная страница ошибки 404."""
    return render(request, "homepage/404.html", status=404)
