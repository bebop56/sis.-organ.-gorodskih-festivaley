"""Перенос данных из базы ПР7 (data/festcity.sqlite) в базу Django ORM."""
import sqlite3
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from festivals.models import Festival
from organizers.models import Organizer
from venues.models import Venue

SOURCE_DB = Path(settings.BASE_DIR) / "data" / "festcity.sqlite"


class Command(BaseCommand):
    """Загрузить площадки, организаторов и фестивали в db.sqlite3.

    Исходная база ПР7 только читается: команда открывает её в режиме
    «только чтение», поэтому данные предыдущей практической работы
    остаются в неприкосновенности. Идентификаторы записей сохраняются,
    поэтому связи фестивалей с площадками и организаторами не меняются.
    """

    help = "Перенести данные из базы ПР7 в таблицы Django ORM."

    def add_arguments(self, parser):
        """Добавить параметр с путём к исходной базе ПР7."""
        parser.add_argument(
            "--source",
            default=str(SOURCE_DB),
            help="Путь к базе ПР7 (по умолчанию data/festcity.sqlite).",
        )

    def handle(self, *args, **options):
        """Прочитать исходную базу и записать данные через ORM."""
        source = Path(options["source"])
        if not source.exists():
            raise CommandError(
                f"Не найдена исходная база {source}. "
                "Выполните python -m db.import_json в проекте ПР7."
            )
        venues, organizers, festivals = self.read_source(source)
        with transaction.atomic():
            Festival.objects.all().delete()
            Venue.objects.all().delete()
            Organizer.objects.all().delete()
            Venue.objects.bulk_create(
                [
                    Venue(
                        pk=row["id"],
                        name=row["name"],
                        address=row["address"] or "",
                        capacity=row["capacity"],
                    )
                    for row in venues
                ]
            )
            Organizer.objects.bulk_create(
                [
                    Organizer(
                        pk=row["id"],
                        name=row["name"],
                        email=row["email"],
                    )
                    for row in organizers
                ]
            )
            Festival.objects.bulk_create(
                [
                    Festival(
                        pk=row["id"],
                        title=row["title"],
                        venue_id=row["venue_id"],
                        organizer_id=row["organizer_id"],
                        festival_date=row["festival_date"],
                        expected_visitors=row["expected_visitors"],
                        is_cancelled=bool(row["is_cancelled"]),
                    )
                    for row in festivals
                ]
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"venues: {Venue.objects.count()}, "
                f"organizers: {Organizer.objects.count()}, "
                f"festivals: {Festival.objects.count()}"
            )
        )

    def read_source(self, source: Path):
        """Прочитать три таблицы базы ПР7 в режиме только для чтения."""
        connection = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            venues = connection.execute(
                "SELECT id, name, address, capacity FROM venues ORDER BY id"
            ).fetchall()
            organizers = connection.execute(
                "SELECT id, name, email FROM organizers ORDER BY id"
            ).fetchall()
            festivals = connection.execute(
                """
                SELECT id, title, venue_id, organizer_id, festival_date,
                       expected_visitors, is_cancelled
                FROM festivals
                ORDER BY id
                """
            ).fetchall()
        finally:
            connection.close()
        return venues, organizers, festivals
