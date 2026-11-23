"""Окончание настройки slug и подсказок полей площадки (ПР10)."""
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("venues", "0003_populate_venue_slugs"),
    ]

    operations = [
        migrations.AlterField(
            model_name="venue",
            name="name",
            field=models.CharField(
                help_text="Полное название площадки, которое увидят посетители.",
                max_length=120,
                verbose_name="название",
            ),
        ),
        migrations.AlterField(
            model_name="venue",
            name="address",
            field=models.CharField(
                blank=True,
                help_text="Необязательный адрес площадки.",
                max_length=200,
                verbose_name="адрес",
            ),
        ),
        migrations.AlterField(
            model_name="venue",
            name="capacity",
            field=models.PositiveIntegerField(
                help_text="Сколько посетителей вмещает площадка.",
                validators=[django.core.validators.MinValueValidator(1)],
                verbose_name="вместимость, чел.",
            ),
        ),
        migrations.AlterField(
            model_name="venue",
            name="slug",
            field=models.SlugField(
                editable=False,
                help_text="Формируется автоматически из названия и ID.",
                max_length=180,
                unique=True,
                verbose_name="URL-идентификатор",
            ),
        ),
    ]
