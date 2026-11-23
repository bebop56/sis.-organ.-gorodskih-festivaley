"""Переход от is_cancelled к полю status на основе TextChoices (ПР10)."""
from datetime import date

import django.core.validators
from django.db import migrations, models
from django.db.models import Q


def convert_cancelled_to_status(apps, schema_editor):
    """Перенести старый признак отмены в новое поле status."""
    Festival = apps.get_model("festivals", "Festival")
    today = date.today()
    for festival in Festival.objects.all().order_by("pk"):
        if festival.is_cancelled:
            festival.status = "cancelled"
        elif festival.festival_date == today:
            festival.status = "today"
        elif festival.festival_date < today:
            festival.status = "completed"
        else:
            festival.status = "planned"
        festival.save(update_fields=["status"])


def restore_cancelled_flag(apps, schema_editor):
    """Обратная миграция: восстановить логическое поле is_cancelled."""
    Festival = apps.get_model("festivals", "Festival")
    Festival.objects.filter(status="cancelled").update(is_cancelled=True)
    Festival.objects.exclude(status="cancelled").update(is_cancelled=False)


class Migration(migrations.Migration):
    dependencies = [
        ("festivals", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="festival",
            name="status",
            field=models.CharField(
                choices=[
                    ("planned", "Запланирован"),
                    ("today", "Идёт сегодня"),
                    ("completed", "Завершён"),
                    ("cancelled", "Отменён"),
                ],
                default="planned",
                help_text="Отменённый фестиваль не блокирует площадку.",
                max_length=20,
                verbose_name="статус",
            ),
        ),
        migrations.AlterField(
            model_name="festival",
            name="title",
            field=models.CharField(
                help_text="Название фестиваля, отображаемое на сайте.",
                max_length=200,
                verbose_name="название",
            ),
        ),
        migrations.AlterField(
            model_name="festival",
            name="expected_visitors",
            field=models.PositiveIntegerField(
                help_text="Плановое число посетителей (больше нуля).",
                validators=[django.core.validators.MinValueValidator(1)],
                verbose_name="ожидается посетителей",
            ),
        ),
        migrations.RunPython(
            convert_cancelled_to_status,
            restore_cancelled_flag,
        ),
        # SQLite не поддерживает ALTER CONSTRAINT: Django выводит no-op.
        # Поэтому старый индекс удаляется и создаётся заново.
        migrations.RemoveConstraint(
            model_name="festival",
            name="unique_active_festival_per_venue_day",
        ),
        migrations.AddConstraint(
            model_name="festival",
            constraint=models.UniqueConstraint(
                condition=Q(status__in=["planned", "today"]),
                fields=("venue", "festival_date"),
                name="unique_active_festival_per_venue_day",
                violation_error_message=(
                    "На этой площадке уже есть активный фестиваль в этот день."
                ),
            ),
        ),
        migrations.RemoveField(
            model_name="festival",
            name="is_cancelled",
        ),
    ]
