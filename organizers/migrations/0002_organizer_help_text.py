"""Подсказки полей организатора для административной панели (ПР10)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("organizers", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="organizer",
            name="name",
            field=models.CharField(
                help_text="Имя или название организации.",
                max_length=100,
                verbose_name="имя",
            ),
        ),
        migrations.AlterField(
            model_name="organizer",
            name="email",
            field=models.EmailField(
                help_text="Используется для связи с организатором.",
                max_length=254,
                unique=True,
                verbose_name="e-mail",
            ),
        ),
    ]
