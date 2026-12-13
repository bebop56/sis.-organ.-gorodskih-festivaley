"""Представления фестивалей FestCity (ПР9–ПР13: ORM, формы, CBV)."""
from datetime import date

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Avg, CharField, Count, F, Func, Max, Min, Q, Sum
from django.db.models.functions import Coalesce, TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from organizers.models import Organizer
from venues.models import Venue

from .forms import (
    DEFAULT_SORT,
    SORT_OPTIONS,
    FestivalFilterForm,
    FestivalForm,
)
from .mixins import DataMixin
from .models import ACTIVE_STATUSES, Festival, FestivalStatus

PAGE_SIZE = 3

# Фильтр активных фестивалей для статистики по связанным моделям:
# метод active() нельзя вызвать внутри annotate(), поэтому условие
# вынесено в общий Q на базе той же константы ACTIVE_STATUSES.
ACTIVE_FESTIVAL_Q = Q(festivals__status__in=ACTIVE_STATUSES)


def _lower(field_name):
    """ORM-выражение нижнего регистра в кодировке Unicode."""
    return Func(
        F(field_name),
        function="unicode_lower",
        output_field=CharField(),
    )


def _festivals_queryset(request):
    """Собрать выборку через формы фильтрации и нормализацию параметров.

    Django проверяет GET-параметры: `venue` принимает в объект Venue,
    `sort` принимает только допустимые варианты сортировки. Некорректный
    параметр даёт ошибку формы и не попадает в ORM-запрос.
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


class FestivalListView(DataMixin, ListView):
    """Список фестивалей с фильтрацией, сортировкой и пагинацией (CBV)."""

    title_page = "Фестивали"
    model = Festival
    template_name = "festivals/festival_list.html"
    context_object_name = "festivals"
    paginate_by = PAGE_SIZE

    def get_queryset(self):
        """Сформировать queryset на основе GET-параметров формы."""
        (
            festivals_list,
            self.filter_form,
            self.only_active,
            self.query,
            self.venue_id,
            self.sort,
        ) = _festivals_queryset(self.request)
        return festivals_list

    def paginate_queryset(self, queryset, page_size):
        """Сохранять прежнее поведение пагинации (get_page)."""
        paginator = self.get_paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        page_number = self.request.GET.get(self.page_kwarg)
        page_obj = paginator.get_page(page_number)
        return (
            paginator,
            page_obj,
            page_obj.object_list,
            page_obj.has_other_pages(),
        )

    def get_context_data(self, **kwargs):
        """Добавить в контекст форму фильтра и служебные параметры."""
        context = super().get_context_data(**kwargs)
        form = self.filter_form
        error = None
        if form.is_bound and not form.is_valid():
            error = "Проверьте введённые значения фильтров."
        page_obj = context.get("page_obj")
        paginator = context.get("paginator")
        context.update(
            {
                "form": form,
                "error": error,
                "total": paginator.count if paginator else 0,
                "only_active": self.only_active,
                "query": self.query,
                "venue_id": self.venue_id,
                "sort": self.sort,
                "sort_options": [
                    (value, label)
                    for value, (label, _) in SORT_OPTIONS.items()
                ],
                "page_obj": page_obj,
                "paginator": paginator,
                "is_paginated": context.get("is_paginated", False),
            }
        )
        return context


class FestivalDetailView(DataMixin, DetailView):
    """Карточка фестиваля с площадкой и организатором (CBV)."""

    title_page = "Карточка фестиваля"
    model = Festival
    template_name = "festivals/festival_detail.html"
    context_object_name = "festival"
    pk_url_kwarg = "festival_id"

    def get_queryset(self):
        """Загрузить связанные объекты одним запросом."""
        return Festival.objects.select_related("venue", "organizer")

    def get_context_data(self, **kwargs):
        """Добавить вычисляемое поле «дней до фестиваля» и заголовок."""
        context = super().get_context_data(**kwargs)
        festival = context["festival"]
        context["days_left"] = festival.days_left()
        context = self.get_mixin_context(context, title=festival.title)
        return context


def _save_festival_form(form, festival=None):
    """Сохранить результат площадки и обработать конфликт формы.

    Защита работает дополнительным приёмом active(): отменённые
    и прошедшие фестивали площадку не блокируют. При конкурентной
    проверке записи unique-защитник в базе, чтобы фестиваль не конфликтовал
    сам с собой. Обработка базы нужна: остаток исполняет защиту.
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
            None, "Выбранная площадка уже занята в эту дату."
        )
        return None
    try:
        with transaction.atomic():
            return form.save()
    except IntegrityError:
        form.add_error(
            None, "Выбранная площадка уже занята в эту дату."
        )
        return None


class FestivalCreateView(DataMixin, CreateView):
    """Создание фестиваля через ModelForm (CBV)."""

    title_page = "Новый фестиваль"
    model = Festival
    form_class = FestivalForm
    template_name = "festivals/festival_form.html"

    def get_initial(self):
        """Подставить сегодняшнюю дату по умолчанию."""
        initial = super().get_initial()
        initial.setdefault("festival_date", timezone.localdate())
        return initial

    def get_context_data(self, **kwargs):
        """Добавить режим формы для шаблона."""
        context = super().get_context_data(**kwargs)
        context["action"] = "create"
        context["festival"] = None
        return context

    def form_valid(self, form):
        """Сохранить фестиваль с проверкой занятости площадки."""
        festival = _save_festival_form(form)
        if festival is None:
            return self.form_invalid(form)
        self.object = festival
        messages.success(
            self.request, f"Фестиваль «{festival.title}» создан."
        )
        return redirect(festival.get_absolute_url())


class FestivalUpdateView(DataMixin, UpdateView):
    """Редактирование существующего фестиваля (CBV)."""

    title_page = "Редактирование фестиваля"
    model = Festival
    form_class = FestivalForm
    template_name = "festivals/festival_form.html"
    pk_url_kwarg = "festival_id"
    context_object_name = "festival"

    def get_context_data(self, **kwargs):
        """Добавить режим формы для шаблона."""
        context = super().get_context_data(**kwargs)
        context["action"] = "edit"
        return context

    def form_valid(self, form):
        """Сохранить изменения с проверкой занятости площадки."""
        saved = _save_festival_form(form, self.object)
        if saved is None:
            return self.form_invalid(form)
        self.object = saved
        messages.success(
            self.request, f"Фестиваль «{saved.title}» обновлён."
        )
        return redirect(saved.get_absolute_url())


def festival_cancel(request, festival_id):
    """Отменить фестиваль только подтверждением (только POST-кнопка)."""
    festival = get_object_or_404(Festival, pk=festival_id)
    if request.method == "POST":
        festival.cancel()
        messages.success(
            request, f"Фестиваль «{festival.title}» отменён."
        )
        return redirect(festival.get_absolute_url())
    context = {"festival": festival}
    return render(request, "festivals/festival_confirm_cancel.html", context)


class StatisticsView(DataMixin, ListView):
    """Статистика по площадкам, организаторам, месяцам и статусам (CBV)."""

    title_page = "Статистика фестивалей"
    template_name = "festivals/statistics.html"
    context_object_name = "by_venue"

    def get_queryset(self):
        """Вернуть группировку по площадкам как основной queryset."""
        return (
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

    def get_context_data(self, **kwargs):
        """Собрать агрегаты и группировки для страницы статистики."""
        context = super().get_context_data(**kwargs)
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

        by_venue = context["by_venue"]
        popular_venues = [
            item for item in by_venue if item.festivals_count > 1
        ]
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
        context.update(
            {
                "summary": summary,
                "by_organizer": by_organizer,
                "popular_venues": popular_venues,
                "by_month": by_month,
                "by_status": by_status,
                "today": date.today(),
            }
        )
        return context
