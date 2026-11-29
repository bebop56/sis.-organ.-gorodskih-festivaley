"""Представления фестивалей FestCity (ПР9–ПР11: ORM и формы)."""
from datetime import date

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Avg, CharField, Count, F, Func, Max, Min, Q, Sum
from django.db.models.functions import Coalesce, TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from organizers.models import Organizer
from venues.models import Venue

from .forms import (
    DEFAULT_SORT,
    SORT_OPTIONS,
    FestivalFilterForm,
    FestivalForm,
)
from .models import ACTIVE_STATUSES, Festival, FestivalStatus

PAGE_SIZE = 3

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
    """Собрать выборку через форму фильтрации и сохранить параметры.

    Django проверяет GET-параметры: `venue` превращается в объект Venue,
    `sort` принимает только заранее определённые значения. Некорректные
    значения дают ошибку формы и не попадают в ORM-запрос.
    """
    form = FestivalFilterForm(request.GET or None)
    venue = None
    if form.is_bound and form.is_valid():
        data = form.cleaned_data
        only_active = data["status"] == "active"
        query = data["q"].strip()
        venue = data["venue"]
        venue_id = venue.pk if venue else ""
        sort = data["sort"] or DEFAULT_SORT
    else:
        only_active = False
        query = ""
        venue_id = ""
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
    if venue is not None:
        festivals_list = festivals_list.filter(venue=venue)
    festivals_list = festivals_list.order_by(*SORT_OPTIONS[sort][1])
    return festivals_list, form, only_active, query, venue_id, sort


def festivals(request):
    """Список фестивалей с формой фильтрации и пагинацией."""
    festivals_list, form, only_active, query, venue_id, sort = (
        _festivals_queryset(request)
    )
    paginator = Paginator(festivals_list, PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))
    # Общее сообщение дополняет ошибки конкретных полей формы.
    error = None
    if form.is_bound and not form.is_valid():
        error = "Проверьте введённые значения фильтров."
    context = {
        "form": form,
        "error": error,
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


def _save_festival_form(form, festival=None):
    """Проверить занятость площадки и сохранить проверенную форму.

    Занятость определяется пользовательским менеджером active(): отменённые
    и завершённые фестивали площадку не блокируют. При редактировании
    проверяемый объект исключается из поиска, чтобы фестиваль не конфликтовал
    сам с собой. Ограничение базы данных остаётся последней защитой.
    """
    venue = form.cleaned_data["venue"]
    festival_date = form.cleaned_data["festival_date"]
    busy = Festival.objects.active().for_date(festival_date).filter(
        venue=venue
    )
    if festival is not None:
        busy = busy.exclude(pk=festival.pk)
    if busy.exists():
        form.add_error(
            None, "Выбранная площадка уже занята в этот день."
        )
        return None
    try:
        with transaction.atomic():
            return form.save()
    except IntegrityError:
        form.add_error(
            None, "Выбранная площадка уже занята в этот день."
        )
        return None


def festival_create(request):
    """Создать фестиваль через ModelForm (GET — форма, POST — запись)."""
    if request.method == "POST":
        form = FestivalForm(request.POST)
        if form.is_valid():
            festival = _save_festival_form(form)
            if festival is not None:
                messages.success(
                    request, f"Фестиваль «{festival.title}» создан."
                )
                return redirect(festival.get_absolute_url())
    else:
        form = FestivalForm(initial={"festival_date": timezone.localdate()})
    context = {"form": form, "festival": None, "action": "create"}
    return render(request, "festivals/festival_form.html", context)


def festival_update(request, festival_id):
    """Редактировать существующий фестиваль через instance в ModelForm."""
    festival = get_object_or_404(Festival, pk=festival_id)
    if request.method == "POST":
        form = FestivalForm(request.POST, instance=festival)
        if form.is_valid():
            saved = _save_festival_form(form, festival)
            if saved is not None:
                messages.success(
                    request, f"Фестиваль «{saved.title}» обновлён."
                )
                return redirect(saved.get_absolute_url())
    else:
        form = FestivalForm(instance=festival)
    context = {"form": form, "festival": festival, "action": "edit"}
    return render(request, "festivals/festival_form.html", context)


def festival_cancel(request, festival_id):
    """Отменить фестиваль после подтверждения (только POST меняет данные)."""
    festival = get_object_or_404(Festival, pk=festival_id)
    if request.method == "POST":
        festival.cancel()
        messages.success(
            request, f"Фестиваль «{festival.title}» отменён."
        )
        return redirect(festival.get_absolute_url())
    context = {"festival": festival}
    return render(request, "festivals/festival_confirm_cancel.html", context)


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
