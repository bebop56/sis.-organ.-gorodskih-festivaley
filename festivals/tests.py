"""Тесты моделей и страниц фестивалей (ПР9)."""
from datetime import date, timedelta

from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from festcity.testing import create_demo_data

from .models import Festival, FestivalStatus


class FestivalModelTests(TestCase):
    """Модель Festival: связи, ограничения и вычисляемые свойства."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def test_string_representation(self):
        """Строковое представление содержит площадку и дату."""
        festival = self.data["food"]
        self.assertIn("Фестиваль уличной еды", str(festival))
        self.assertIn("Парк Горького", str(festival))

    def test_related_objects_available_both_ways(self):
        """Связи работают в прямом и обратном направлении."""
        festival = self.data["food"]
        self.assertEqual(festival.venue.name, "Парк Горького")
        self.assertEqual(festival.organizer.name, "Анна Смирнова")
        self.assertIn(festival, festival.venue.festivals.all())
        self.assertIn(festival, festival.organizer.festivals.all())

    def test_days_left(self):
        """Количество дней до фестиваля считается от переданной даты."""
        festival = self.data["food"]
        self.assertEqual(
            festival.days_left(self.data["today"]),
            10,
        )

    def test_load_percent(self):
        """Заполненность площадки считается по вместимости."""
        festival = self.data["food"]
        self.assertEqual(festival.load_percent, 70)

    def test_status_property(self):
        """Статус вычисляется по дате и признаку отмены."""
        self.assertEqual(self.data["food"].status, FestivalStatus.PLANNED)
        self.assertEqual(
            self.data["fireworks"].status, FestivalStatus.CANCELLED
        )
        self.assertEqual(self.data["fireworks"].status_label, "Отменён")

    def test_cancel_changes_state(self):
        """Метод cancel() сохраняет изменение в базе данных."""
        festival = self.data["jazz"]
        festival.cancel()
        festival.refresh_from_db()
        self.assertTrue(festival.is_cancelled)

    def test_active_festival_blocks_second_one_on_same_day(self):
        """Ограничение базы запрещает два активных фестиваля на площадке."""
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Festival.objects.create(
                    title="Второй фестиваль",
                    venue=self.data["food"].venue,
                    organizer=self.data["jazz"].organizer,
                    festival_date=self.data["food"].festival_date,
                    expected_visitors=100,
                )

    def test_organizer_with_festivals_is_protected(self):
        """Организатора с фестивалями нельзя удалить."""
        with self.assertRaises(ProtectedError):
            self.data["organizers"][0].delete()


class FestivalPageTests(TestCase):
    """Страницы фестивалей: поиск, фильтры, сортировка и пагинация."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def test_list_is_paginated(self):
        """Список разбит на страницы, на каждой не больше трёх записей."""
        response = self.client.get(reverse("festivals:list"))
        self.assertTrue(response.context["is_paginated"])
        self.assertEqual(len(response.context["festivals"]), 3)
        self.assertEqual(response.context["paginator"].count, 8)

    def test_second_page_opens(self):
        """Вторая страница списка открывается и содержит другие записи."""
        first = self.client.get(reverse("festivals:list"))
        second = self.client.get(reverse("festivals:list"), {"page": 2})
        first_ids = {item.pk for item in first.context["festivals"]}
        second_ids = {item.pk for item in second.context["festivals"]}
        self.assertTrue(first_ids.isdisjoint(second_ids))

    def test_invalid_page_number_is_handled(self):
        """Некорректный номер страницы заменяется допустимым."""
        response = self.client.get(reverse("festivals:list"), {"page": "last"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 1)
        response = self.client.get(reverse("festivals:list"), {"page": 99})
        self.assertEqual(response.context["page_obj"].number, 3)

    def test_pagination_keeps_query_parameters(self):
        """Ссылки пагинации сохраняют фильтр и сортировку."""
        response = self.client.get(
            reverse("festivals:list"), {"status": "active", "sort": "title"}
        )
        self.assertContains(response, "status=active")
        self.assertContains(response, "sort=title")

    def test_search_by_title_and_related_fields(self):
        """Поиск ищет по названию, площадке и организатору."""
        response = self.client.get(reverse("festivals:list"), {"q": "джаз"})
        titles = [item.title for item in response.context["festivals"]]
        self.assertIn("Джаз на набережной", titles)
        response = self.client.get(reverse("festivals:list"), {"q": "Зарядье"})
        self.assertEqual(
            [item.title for item in response.context["festivals"]],
            ["Зимний фестиваль света"],
        )
        response = self.client.get(
            reverse("festivals:list"), {"q": "Кузнецова"}
        )
        self.assertEqual(len(response.context["festivals"]), 2)

    def test_filter_by_status_and_venue(self):
        """Фильтры по статусу и по идентификатору площадки работают."""
        response = self.client.get(
            reverse("festivals:list"), {"status": "active"}
        )
        self.assertEqual(response.context["total"], 6)
        venue = self.data["venues"][0]
        response = self.client.get(
            reverse("festivals:list"), {"venue": str(venue.pk)}
        )
        self.assertEqual(response.context["total"], 3)

    def test_sorting_options(self):
        """Сортировка меняет порядок записей."""
        response = self.client.get(
            reverse("festivals:list"), {"sort": "visitors"}
        )
        visitors = [
            item.expected_visitors for item in response.context["festivals"]
        ]
        self.assertEqual(visitors, sorted(visitors, reverse=True))
        response = self.client.get(
            reverse("festivals:list"), {"sort": "venue"}
        )
        names = [item.venue.name for item in response.context["festivals"]]
        self.assertEqual(names, sorted(names))

    def test_unknown_sort_falls_back_to_default(self):
        """Неизвестная сортировка заменяется значением по умолчанию."""
        response = self.client.get(
            reverse("festivals:list"), {"sort": "'; DROP TABLE festivals; --"}
        )
        self.assertEqual(response.context["sort"], "date")
        dates = [item.festival_date for item in response.context["festivals"]]
        self.assertEqual(dates, sorted(dates))

    def test_detail_and_missing_festival(self):
        """Карточка открывается, отсутствующий фестиваль даёт 404."""
        festival = self.data["food"]
        response = self.client.get(festival.get_absolute_url())
        self.assertContains(response, "Фестиваль уличной еды")
        self.assertContains(response, "70%")
        missing = reverse("festivals:detail", args=[999])
        self.assertEqual(self.client.get(missing).status_code, 404)

    def test_statistics_aggregates(self):
        """Статистика считает сводные показатели запросами ORM."""
        response = self.client.get(reverse("festivals:statistics"))
        summary = response.context["summary"]
        self.assertEqual(summary["festivals_count"], 6)
        self.assertEqual(summary["cancelled_count"], 2)
        self.assertEqual(
            summary["visitors_total"],
            sum(
                festival.expected_visitors
                for festival in self.data["festivals"]
                if not festival.is_cancelled
            ),
        )
        first_day = date.today() + timedelta(days=10)
        self.assertEqual(summary["first_date"], first_day)

    def test_statistics_annotated_groups(self):
        """Группировка по площадкам учитывает только активные фестивали."""
        response = self.client.get(reverse("festivals:statistics"))
        by_venue = {item.name: item for item in response.context["by_venue"]}
        self.assertEqual(by_venue["Парк Горького"].festivals_count, 2)
        self.assertEqual(by_venue["Парк Горького"].visitors_total, 6000)
        popular = {item.name for item in response.context["popular_venues"]}
        self.assertEqual(
            popular, {"Парк Горького", "Набережная Тараса Шевченко"}
        )
