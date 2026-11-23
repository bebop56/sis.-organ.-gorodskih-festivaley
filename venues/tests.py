"""Тесты моделей и страниц площадок (ПР9–ПР10)."""
from datetime import timedelta

from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from festcity.testing import create_demo_data

from .models import Venue


class VenueModelTests(TestCase):
    """Модель Venue: поля, сортировка, связи, slug и защита от удаления."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def test_string_representation(self):
        """Строковое представление содержит название и вместимость."""
        venue = self.data["venues"][0]
        self.assertIn("Парк Горького", str(venue))
        self.assertIn("5000", str(venue))

    def test_default_ordering_by_capacity(self):
        """По умолчанию площадки упорядочены по убыванию вместимости."""
        capacities = list(Venue.objects.values_list("capacity", flat=True))
        self.assertEqual(capacities, sorted(capacities, reverse=True))

    def test_is_suitable_for_counts_visitors(self):
        """Площадка подходит, если вместимость не меньше числа гостей."""
        venue = self.data["venues"][2]
        self.assertTrue(venue.is_suitable_for(venue.capacity))
        self.assertFalse(venue.is_suitable_for(venue.capacity + 1))

    def test_slug_is_built_from_transliterated_name_and_id(self):
        """Slug содержит латиницу и идентификатор площадки."""
        venue = self.data["venues"][0]
        self.assertEqual(venue.slug, "park-gorkogo-" + str(venue.pk))
        self.assertTrue(venue.slug.isascii())

    def test_slug_does_not_change_when_name_changes(self):
        """Обычное сохранение не пересоздаёт существующий slug."""
        venue = self.data["venues"][0]
        old_slug = venue.slug
        venue.name = "Новое название площадки"
        venue.save()
        venue.refresh_from_db()
        self.assertEqual(venue.slug, old_slug)

    def test_get_absolute_url(self):
        """Метод формирует адрес страницы площадки по slug."""
        venue = self.data["venues"][0]
        self.assertEqual(
            venue.get_absolute_url(),
            reverse("venues:detail", kwargs={"slug": venue.slug}),
        )

    def test_festivals_are_protected_from_venue_deletion(self):
        """Удаление площадки с фестивалями запрещено параметром on_delete."""
        with self.assertRaises(ProtectedError):
            self.data["venues"][0].delete()


class VenuePageTests(TestCase):
    """Страницы площадок: фильтрация, карточка и поиск свободных мест."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def test_list_is_sorted_by_capacity(self):
        """Список площадок выводится по убыванию вместимости."""
        response = self.client.get(reverse("venues:list"))
        venues = list(response.context["venues"])
        self.assertEqual(venues[0].name, "Парк Горького")
        self.assertEqual(len(venues), 4)
        self.assertContains(response, venues[0].slug)

    def test_list_filters_by_min_capacity(self):
        """Параметр min_capacity оставляет только подходящие площадки."""
        response = self.client.get(
            reverse("venues:list"), {"min_capacity": 3000}
        )
        venues = list(response.context["venues"])
        self.assertEqual({venue.capacity for venue in venues}, {5000, 3000})

    def test_invalid_min_capacity_is_ignored(self):
        """Некорректный параметр фильтрации не приводит к ошибке."""
        response = self.client.get(
            reverse("venues:list"), {"min_capacity": "-5"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(list(response.context["venues"])), 4)

    def test_detail_shows_festivals_with_organizers(self):
        """Карточка площадки показывает фестивали и доступность."""
        venue = self.data["venues"][0]
        response = self.client.get(venue.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Фестиваль уличной еды")
        self.assertContains(response, "Анна Смирнова")
        self.assertEqual(response.context["festivals_total"], 3)
        self.assertEqual(response.context["venue"].slug, venue.slug)

    def test_missing_venue_returns_404(self):
        """Отсутствующая площадка обрабатывается методом get_object_or_404."""
        response = self.client.get(
            reverse("venues:detail", kwargs={"slug": "net-takoy-ploshchadki"})
        )
        self.assertEqual(response.status_code, 404)

    def test_available_excludes_busy_venue(self):
        """Площадка с активным фестивалем в выбранный день не показывается."""
        response = self.client.get(
            reverse("venues:available"),
            {"date": self.data["busy_day"].isoformat(), "visitors": 1000},
        )
        names = [venue.name for venue in response.context["venues"]]
        self.assertNotIn("Парк Горького", names)
        self.assertIn("Набережная Тараса Шевченко", names)

    def test_available_ignores_cancelled_festival(self):
        """Отменённый фестиваль не блокирует площадку."""
        response = self.client.get(
            reverse("venues:available"),
            {"date": self.data["busy_day"].isoformat(), "visitors": 1000},
        )
        names = [venue.name for venue in response.context["venues"]]
        self.assertIn("Набережная Тараса Шевченко", names)

    def test_available_ignores_completed_festival(self):
        """Завершённый фестиваль тоже не блокирует площадку."""
        completed = self.data["completed"]
        response = self.client.get(
            reverse("venues:available"),
            {"date": completed.festival_date.isoformat(), "visitors": 500},
        )
        names = [venue.name for venue in response.context["venues"]]
        self.assertIn("Площадь Революции", names)

    def test_available_filters_by_capacity(self):
        """Площадки меньшей вместимости в результат не попадают."""
        free_day = self.data["busy_day"] + timedelta(days=1)
        response = self.client.get(
            reverse("venues:available"),
            {"date": free_day.isoformat(), "visitors": 4000},
        )
        names = [venue.name for venue in response.context["venues"]]
        self.assertEqual(names, ["Парк Горького"])
