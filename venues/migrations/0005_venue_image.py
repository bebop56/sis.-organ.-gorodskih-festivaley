"""Добавление поля изображения площадки (ПР11)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("venues", "0004_finalize_venue_slug"),
    ]

    operations = [
        migrations.AddField(
            model_name="venue",
            name="image",
            field=models.ImageField(
                blank=True,
                help_text="Фотография площадки для карточки (необязательна).",
                null=True,
                upload_to="venues/",
                verbose_name="изображение",
            ),
        ),
    ]
