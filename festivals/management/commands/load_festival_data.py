"""Перенос данных из базы ПР7 (data/festcity.sqlite) в базу Django ORM."""
import sqlite3
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import connection, transaction

from festivals.models import Festival, FestivalStatus
from organizers.models import Organizer
from venues.models import Venue, make_venue_slug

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
            # bulk_create() не вызывает Model.save(), поэтому slug и status
            # заполняются явно: slug – из названия и ID, status – по дате
            # и старому признаку is_cancelled из базы ПР7.
            Venue.objects.bulk_create(
                [
                    Venue(
                        pk=row["id"],
                        name=row["name"],
                        address=row["address"] or "",
                        capacity=row["capacity"],
                        slug=make_venue_slug(row["name"], row["id"]),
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
                        festival_date=self.parse_date(row["festival_date"]),
                        expected_visitors=row["expected_visitors"],
                        status=self.convert_status(
                            row["is_cancelled"], row["festival_date"]
                        ),
                    )
                    for row in festivals
                ]
            )
            # PostgreSQL не обновляет sequence при вставке явных ID.
            # Без сброса следующая запись из интерфейса получила бы
            # занятый первичный ключ. Для SQLite список команд пуст.
            with connection.cursor() as cursor:
                for statement in connection.ops.sequence_reset_sql(
                    no_style(), [Venue, Organizer, Festival]
                ):
                    cursor.execute(statement)
        self.stdout.write(
            self.style.SUCCESS(
                f"venues: {Venue.objects.count()}, "
                f"organizers: {Organizer.objects.count()}, "
                f"festivals: {Festival.objects.count()}"
            )
        )

    @staticmethod
    def parse_date(value):
        """Привести дату из SQLite (строка ISO) к объекту date."""
        if isinstance(value, date):
            return value
        return date.fromisoformat(value)

    @classmethod
    def convert_status(cls, is_cancelled, festival_date):
        """Преобразовать флаг отмены ПР7 в значение FestivalStatus."""
        if is_cancelled:
            return FestivalStatus.CANCELLED
        return Festival.status_for_date(cls.parse_date(festival_date))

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
