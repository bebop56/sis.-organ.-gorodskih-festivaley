"""Представления площадок FestCity (ПР9–ПР11: ORM, формы и медиафайлы)."""
from datetime import date

from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render

from festivals.models import Festival

from .forms import VenueForm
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


def venue_detail(request, slug):
    """Карточка площадки, её доступность сегодня и фестивали на ней.

    Площадка выбирается по slug (ПР10). Обратная связь использует методы
    пользовательского менеджера: active() и for_date() учитывают статус
    фестиваля, поэтому отменённое мероприятие площадку не блокирует.
    """
    venue = get_object_or_404(
        Venue.objects.annotate(festivals_total=Count("festivals")),
        slug=slug,
    )
    festivals_list = venue.festivals.select_related("organizer").order_by(
        "festival_date"
    )
    busy_today = (
        venue.festivals.active().for_date(date.today()).exists()
    )
    context = {
        "venue": venue,
        "festivals": festivals_list,
        "festivals_total": venue.festivals_total,
        "available": not busy_today,
    }
    return render(request, "venues/venue_detail.html", context)


def venue_update(request, slug):
    """Изменить площадку и загрузить её изображение через ModelForm."""
    venue = get_object_or_404(Venue, slug=slug)
    if request.method == "POST":
        # Файл передаётся отдельно от обычных полей — через request.FILES.
        form = VenueForm(request.POST, request.FILES, instance=venue)
        if form.is_valid():
            form.save()
            messages.success(
                request, f"Площадка «{venue.name}» обновлена."
            )
            return redirect(venue.get_absolute_url())
    else:
        form = VenueForm(instance=venue)
    context = {"form": form, "venue": venue}
    return render(request, "venues/venue_form.html", context)


def available_venues(request):
    """Поиск площадок, свободных на дату и вмещающих нужное число гостей.

    Занятость определяется через исключение связанных записей: площадка
    отбрасывается, только если на выбранную дату у неё есть активный
    (не отменённый и не завершённый) фестиваль. Статус проверяется
    менеджером Festival.objects.active().
    """
    festival_date = request.GET.get("date", "")
    visitors = parse_positive_int(request.GET.get("visitors")) or 1
    error = None
    venues_list = Venue.objects.none()
    if festival_date:
        try:
            selected_date = date.fromisoformat(festival_date)
        except ValueError:
            error = "Укажите дату в формате ГГГГ-ММ-ДД."
        else:
            busy_venues = Festival.objects.active().for_date(
                selected_date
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
