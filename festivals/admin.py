"""Настройки Django Admin для фестивалей (ПР10)."""
from django.contrib import admin
from django.db import IntegrityError, transaction

from .models import Festival, FestivalStatus


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    """Список и карточка фестиваля в административной панели."""

    list_display = (
        "title",
        "venue",
        "organizer",
        "festival_date",
        "status",
        "expected_visitors",
        "days_left",
    )
    list_display_links = ("title",)
    search_fields = (
        "title",
        "venue__name",
        "venue__slug",
        "organizer__name",
        "organizer__email",
    )
    list_filter = ("status", "festival_date", "venue", "organizer")
    date_hierarchy = "festival_date"
    ordering = ("festival_date", "title")
    list_per_page = 20
    readonly_fields = (
        "status_label",
        "is_cancelled",
        "load_percent",
        "days_left",
    )
    autocomplete_fields = ("venue", "organizer")
    actions = ("cancel_festivals", "restore_festivals")
    fieldsets = (
        (
            "Основная информация",
            {
                "fields": (
                    "title",
                    "venue",
                    "organizer",
                    "festival_date",
                    "expected_visitors",
                    "status",
                )
            },
        ),
        (
            "Вычисляемые данные",
            {
                "fields": (
                    "status_label",
                    "is_cancelled",
                    "load_percent",
                    "days_left",
                )
            },
        ),
    )

    def days_left(self, obj):
        """Число дней до начала фестиваля для списка и карточки."""
        return obj.days_left()

    days_left.short_description = "Дней до начала"

    @admin.action(description="Отменить выбранные фестивали")
    def cancel_festivals(self, request, queryset):
        """Массово перевести фестивали в статус «Отменён»."""
        updated = queryset.exclude(
            status=FestivalStatus.CANCELLED
        ).update(status=FestivalStatus.CANCELLED)
        self.message_user(request, f"Отменено фестивалей: {updated}.")

    @admin.action(description="Снять статус «Отменён»")
    def restore_festivals(self, request, queryset):
        """Вернуть отменённые фестивали к статусу по дате."""
        restored = 0
        conflicts = 0
        for festival in queryset.filter(status=FestivalStatus.CANCELLED):
            try:
                with transaction.atomic():
                    festival.restore()
            except IntegrityError:
                conflicts += 1
            else:
                restored += 1
        message = f"Восстановлено фестивалей: {restored}."
        if conflicts:
            message += f" Конфликтов по дате: {conflicts}."
        self.message_user(request, message)
