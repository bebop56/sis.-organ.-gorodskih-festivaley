"""Заполнение slug для уже существующих площадок (ПР10)."""
from django.db import migrations
from django.utils.text import slugify
from unidecode import unidecode


def populate_venue_slugs(apps, schema_editor):
    """Сформировать slug из названия с транслитерацией и добавить ID."""
    Venue = apps.get_model("venues", "Venue")
    for venue in Venue.objects.all().order_by("pk"):
        base_slug = slugify(unidecode(venue.name)) or "venue"
        venue.slug = f"{base_slug}-{venue.pk}"
        venue.save(update_fields=["slug"])


class Migration(migrations.Migration):
    dependencies = [
        ("venues", "0002_venue_slug"),
    ]

    operations = [
        migrations.RunPython(
            populate_venue_slugs,
            migrations.RunPython.noop,
        ),
    ]
