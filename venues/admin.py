"""Настройки Django Admin для площадок (ПР10)."""
from django.contrib import admin

from festivals.models import Festival

from .models import Venue


class HasFestivalsFilter(admin.SimpleListFilter):
    """Фильтр площадок по наличию закреплённых фестивалей."""

    title = "наличие фестивалей"
    parameter_name = "has_festivals"

    def lookups(self, request, model_admin):
        """Два варианта: с фестивалями и без них."""
        return (
            ("yes", "Есть фестивали"),
            ("no", "Нет фестивалей"),
        )

    def queryset(self, request, queryset):
        """Применить выбранный фильтр к выборке площадок."""
        if self.value() == "yes":
            return queryset.filter(festivals__isnull=False).distinct()
        if self.value() == "no":
            return queryset.filter(festivals__isnull=True)
        return queryset


class VenueFestivalInline(admin.TabularInline):
    """Фестивали, закреплённые за площадкой."""

    model = Festival
    fk_name = "venue"
    extra = 0
    fields = (
        "title",
        "organizer",
        "festival_date",
        "expected_visitors",
        "status",
    )
    autocomplete_fields = ("organizer",)
    show_change_link = True


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    """Список и карточка площадки в административной панели."""

    list_display = (
        "name",
        "address",
        "capacity",
        "slug",
        "festivals_count",
    )
    list_display_links = ("name", "slug")
    search_fields = ("name", "address", "slug")
    list_filter = (HasFestivalsFilter,)
    ordering = ("-capacity", "name")
    list_per_page = 20
    readonly_fields = ("slug", "festivals_count")
    inlines = (VenueFestivalInline,)
    fieldsets = (
        (
            "Основная информация",
            {"fields": ("name", "address", "capacity")},
        ),
        (
            "Служебные данные",
            {"fields": ("slug", "festivals_count")},
        ),
    )
