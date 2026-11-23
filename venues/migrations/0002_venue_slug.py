"""Добавление поля slug (ПР10, промежуточный этап)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("venues", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="venue",
            name="slug",
            field=models.SlugField(
                blank=True,
                editable=False,
                help_text="Формируется автоматически из названия и ID.",
                max_length=180,
                null=True,
                verbose_name="URL-идентификатор",
            ),
        ),
    ]
