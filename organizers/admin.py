"""Настройки Django Admin для организаторов (ПР10)."""
from django.contrib import admin

from festivals.models import Festival

from .models import Organizer


class OrganizerFestivalInline(admin.TabularInline):
    """Фестивали, которые ведёт организатор."""

    model = Festival
    fk_name = "organizer"
    extra = 0
    fields = (
        "title",
        "venue",
        "festival_date",
        "expected_visitors",
        "status",
    )
    autocomplete_fields = ("venue",)
    show_change_link = True


@admin.register(Organizer)
class OrganizerAdmin(admin.ModelAdmin):
    """Список и карточка организатора в административной панели."""

    list_display = ("name", "email", "festivals_count")
    list_display_links = ("name",)
    search_fields = ("name", "email")
    ordering = ("name",)
    list_per_page = 20
    readonly_fields = ("festivals_count",)
    inlines = (OrganizerFestivalInline,)
    fieldsets = (
        (
            "Контактные данные",
            {"fields": ("name", "email")},
        ),
        (
            "Связи",
            {"fields": ("festivals_count",)},
        ),
    )
