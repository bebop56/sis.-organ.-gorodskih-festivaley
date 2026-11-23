"""Представления площадок FestCity (ПР9: данные получаются через ORM)."""
from datetime import date

from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from festivals.models import Festival

from .models import Venue


def parse_positive_int(value):
    """Число из GET-параметра или None, если значение не задано/неверно."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def venues(request):
    """Список площадок; при ?min_capacity=N – только вмещающие N человек.

    Используются выборка набора объектов, фильтрация по одному условию
    и явная сортировка по двум полям.
    """
    min_capacity = parse_positive_int(request.GET.get("min_capacity"))
    venues_list = Venue.objects.all()
    if min_capacity is not None:
        venues_list = venues_list.filter(capacity__gte=min_capacity)
    venues_list = venues_list.order_by("-capacity", "name")
    context = {
        "venues": venues_list,
        "min_capacity": min_capacity,
        "venues_count": venues_list.count(),
    }
    return render(request, "venues/venue_list.html", context)


def venue_detail(request, venue_id):
    """Карточка площадки, её доступность сегодня и фестивали на ней.

    Площадка получается по идентификатору с обработкой отсутствия записи
    (get_object_or_404), а связанные фестивали загружаются одним запросом
    вместе с организаторами (select_related).
    """
    venue = get_object_or_404(
        Venue.objects.annotate(festivals_count=Count("festivals")),
        pk=venue_id,
    )
    festivals_list = venue.festivals.select_related("organizer").order_by(
        "festival_date"
    )
    busy_today = venue.festivals.filter(
        festival_date=date.today(),
        is_cancelled=False,
    ).exists()
    context = {
        "venue": venue,
        "festivals": festivals_list,
        "available": not busy_today,
    }
    return render(request, "venues/venue_detail.html", context)


def available_venues(request):
    """Поиск площадок, свободных на дату и вмещающих нужное число гостей.

    Занятость определяется через исключение связанных записей: площадка
    отбрасывается, только если на выбранную дату у неё есть активный
    (не отменённый) фестиваль.
    """
    festival_date = request.GET.get("date", "")
    visitors = parse_positive_int(request.GET.get("visitors")) or 1
    error = None
    venues_list = Venue.objects.none()
    if festival_date:
        try:
            date.fromisoformat(festival_date)
        except ValueError:
            error = "Укажите дату в формате ГГГГ-ММ-ДД."
        else:
            busy_venues = Festival.objects.filter(
                festival_date=festival_date,
                is_cancelled=False,
            ).values("venue_id")
            venues_list = (
                Venue.objects.filter(capacity__gte=visitors)
                .exclude(pk__in=busy_venues)
                .order_by("-capacity", "name")
            )
    context = {
        "festival_date": festival_date,
        "visitors": visitors,
        "venues": venues_list,
        "error": error,
    }
    return render(request, "venues/available.html", context)
