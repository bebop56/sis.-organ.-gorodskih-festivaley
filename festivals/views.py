"""Представления фестивалей FestCity (ПР9–ПР10: данные через ORM)."""
from datetime import date

from django.core.paginator import Paginator
from django.db.models import Avg, CharField, Count, F, Func, Max, Min, Q, Sum
from django.db.models.functions import Coalesce, TruncMonth
from django.shortcuts import get_object_or_404, render

from organizers.models import Organizer
from venues.models import Venue

from .models import ACTIVE_STATUSES, Festival, FestivalStatus

PAGE_SIZE = 3

# Допустимые варианты сортировки: параметр запроса → поля модели.
SORT_OPTIONS = {
    "date": ("По дате", ("festival_date", "title")),
    "date_desc": ("Сначала поздние", ("-festival_date", "title")),
    "title": ("По названию", ("title",)),
    "venue": ("По площадке", ("venue__name", "festival_date")),
    "visitors": ("По числу посетителей", ("-expected_visitors", "title")),
}
DEFAULT_SORT = "date"

# Условие активного фестиваля для статистики по связанным моделям:
# менеджер active() нельзя вызвать внутри annotate(), поэтому условие
# выражено через Q и те же значения ACTIVE_STATUSES.
ACTIVE_FESTIVAL_Q = Q(festivals__status__in=ACTIVE_STATUSES)


def _lower(field_name):
    """ORM-выражение «нижний регистр» с поддержкой кириллицы."""
    return Func(
        F(field_name),
        function="unicode_lower",
        output_field=CharField(),
    )


def _festivals_queryset(request):
    """Собрать выборку фестивалей с учётом параметров запроса.

    Параметры status, q, venue и sort проверяются: в фильтрацию и в
    сортировку попадают только заранее определённые значения.
    """
    only_active = request.GET.get("status") == "active"
    query = request.GET.get("q", "").strip()
    venue_id = request.GET.get("venue", "")
    sort = request.GET.get("sort", DEFAULT_SORT)
    if sort not in SORT_OPTIONS:
        sort = DEFAULT_SORT

    festivals_list = Festival.objects.select_related("venue", "organizer")
    if only_active:
        festivals_list = festivals_list.active()
    if query:
        festivals_list = festivals_list.annotate(
            title_lower=_lower("title"),
            venue_name_lower=_lower("venue__name"),
            organizer_name_lower=_lower("organizer__name"),
        ).filter(
            Q(title_lower__contains=query.lower())
            | Q(venue_name_lower__contains=query.lower())
            | Q(organizer_name_lower__contains=query.lower())
        )
    if venue_id.isdigit():
        festivals_list = festivals_list.filter(venue_id=int(venue_id))
    festivals_list = festivals_list.order_by(*SORT_OPTIONS[sort][1])
    return festivals_list, only_active, query, venue_id, sort


def festivals(request):
    """Список фестивалей с поиском, фильтрами, сортировкой и пагинацией."""
    festivals_list, only_active, query, venue_id, sort = _festivals_queryset(
        request
    )
    paginator = Paginator(festivals_list, PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))
    context = {
        "page_obj": page_obj,
        "paginator": paginator,
        "is_paginated": page_obj.has_other_pages(),
        "festivals": page_obj.object_list,
        "total": paginator.count,
        "only_active": only_active,
        "query": query,
        "venue_id": venue_id,
        "sort": sort,
        "sort_options": [
            (value, label) for value, (label, _) in SORT_OPTIONS.items()
        ],
        "venues": Venue.objects.order_by("name"),
    }
    return render(request, "festivals/festival_list.html", context)


def festival_detail(request, festival_id):
    """Карточка фестиваля с площадкой и организатором.

    Связанные объекты загружаются одним запросом (select_related),
    отсутствующий фестиваль даёт ответ 404.
    """
    festival = get_object_or_404(
        Festival.objects.select_related("venue", "organizer"),
        pk=festival_id,
    )
    context = {
        "festival": festival,
        "days_left": festival.days_left(),
    }
    return render(request, "festivals/festival_detail.html", context)


def statistics(request):
    """Статистика по площадкам, организаторам, месяцам и статусам.

    Сводные показатели считаются через aggregate(), показатели по
    группам – через annotate() с группировкой, в том числе с условием
    фильтрации внутри агрегатной функции. Отменённые и завершённые
    фестивали не учитываются в загрузке площадок.
    """
    active = Festival.objects.active()
    summary = active.aggregate(
        festivals_count=Count("id"),
        visitors_total=Coalesce(Sum("expected_visitors"), 0),
        visitors_avg=Avg("expected_visitors"),
        visitors_min=Min("expected_visitors"),
        visitors_max=Max("expected_visitors"),
        first_date=Min("festival_date"),
        last_date=Max("festival_date"),
    )
    summary["cancelled_count"] = Festival.objects.cancelled().count()
    summary["completed_count"] = Festival.objects.completed().count()
    summary["all_count"] = Festival.objects.count()

    by_venue = (
        Venue.objects.annotate(
            festivals_count=Count(
                "festivals", filter=ACTIVE_FESTIVAL_Q
            ),
            visitors_total=Coalesce(
                Sum(
                    "festivals__expected_visitors",
                    filter=ACTIVE_FESTIVAL_Q,
                ),
                0,
            ),
        )
        .order_by("-festivals_count", "name")
    )
    # Выборка by_venue уже вычисляется в шаблоне: фильтруем результат в
    # Python, чтобы не выполнять второй почти такой же SQL-запрос.
    popular_venues = [item for item in by_venue if item.festivals_count > 1]
    by_organizer = Organizer.objects.annotate(
        festivals_count=Count("festivals"),
        cancelled_count=Count(
            "festivals",
            filter=Q(festivals__status=FestivalStatus.CANCELLED),
        ),
        completed_count=Count(
            "festivals",
            filter=Q(festivals__status=FestivalStatus.COMPLETED),
        ),
    ).order_by("-festivals_count", "name")
    by_month = (
        active.annotate(month=TruncMonth("festival_date"))
        .values("month")
        .annotate(
            festivals_count=Count("id"),
            visitors_total=Coalesce(Sum("expected_visitors"), 0),
        )
        .order_by("month")
    )

    # Группировка ORM возвращает пары (статус, количество); список
    # приводится к словарю, чтобы отобразить все четыре статуса, даже
    # если для какого-то из них записей нет.
    status_counts = dict(
        Festival.objects.values_list("status").annotate(
            festivals_count=Count("id")
        )
    )
    by_status = [
        {
            "status": value,
            "label": label,
            "festivals_count": status_counts.get(value, 0),
        }
        for value, label in FestivalStatus.choices
    ]
    context = {
        "summary": summary,
        "by_venue": by_venue,
        "by_organizer": by_organizer,
        "popular_venues": popular_venues,
        "by_month": by_month,
        "by_status": by_status,
        "today": date.today(),
    }
    return render(request, "festivals/statistics.html", context)
