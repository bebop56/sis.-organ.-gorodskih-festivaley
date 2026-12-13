"""Тесты моделей, менеджера, страниц и Admin фестивалей (ПР9–ПР10)."""
from datetime import date, timedelta

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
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
        self.assertEqual(festival.days_left(self.data["today"]), 10)

    def test_load_percent(self):
        """Заполненность площадки считается по вместимости."""
        festival = self.data["food"]
        self.assertEqual(festival.load_percent, 70)

    def test_status_property(self):
        """Статус хранится в поле и учитывает дату и отмену."""
        self.assertEqual(self.data["food"].status, FestivalStatus.PLANNED)
        self.assertEqual(
            self.data["fireworks"].status, FestivalStatus.CANCELLED
        )
        self.assertEqual(
            self.data["completed"].status, FestivalStatus.COMPLETED
        )
        self.assertEqual(self.data["fireworks"].status_label, "Отменён")

    def test_cancel_and_restore_change_state(self):
        """Методы cancel()/restore() сохраняют новый статус в базе."""
        festival = self.data["jazz"]
        festival.cancel()
        festival.refresh_from_db()
        self.assertTrue(festival.is_cancelled)
        festival.restore()
        festival.refresh_from_db()
        self.assertFalse(festival.is_cancelled)
        self.assertEqual(festival.status, FestivalStatus.PLANNED)

    def test_active_festival_blocks_second_one_on_same_day(self):
        """Ограничение базы запрещает два активных фестиваля на площадке."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Festival.objects.create(
                    title="Второй фестиваль",
                    venue=self.data["food"].venue,
                    organizer=self.data["jazz"].organizer,
                    festival_date=self.data["food"].festival_date,
                    expected_visitors=100,
                )

    def test_completed_festival_does_not_block_same_day(self):
        """Завершённый фестиваль не занимает площадку в своей дате."""
        festival = Festival.objects.create(
            title="Ещё один прошедший фестиваль",
            venue=self.data["completed"].venue,
            organizer=self.data["completed"].organizer,
            festival_date=self.data["completed"].festival_date,
            expected_visitors=100,
            status=FestivalStatus.COMPLETED,
        )
        self.assertEqual(festival.status, FestivalStatus.COMPLETED)

    def test_organizer_with_festivals_is_protected(self):
        """Организатора с фестивалями нельзя удалить."""
        with self.assertRaises(ProtectedError):
            self.data["organizers"][0].delete()


class FestivalManagerTests(TestCase):
    """Пользовательский QuerySet и менеджер модели Festival."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def test_manager_methods(self):
        """Менеджер разделяет статусы и фильтрует по дате."""
        today = self.data["today"]
        self.assertEqual(Festival.objects.count(), 9)
        self.assertEqual(Festival.objects.active().count(), 6)
        self.assertEqual(Festival.objects.cancelled().count(), 2)
        self.assertEqual(Festival.objects.completed().count(), 1)
        self.assertEqual(
            Festival.objects.for_date(self.data["busy_day"]).count(), 2
        )
        self.assertEqual(
            Festival.objects.for_date(self.data["busy_day"])
            .active()
            .count(),
            1,
        )
        self.assertEqual(Festival.objects.upcoming(today).count(), 6)

    def test_active_excludes_cancelled_and_completed(self):
        """Активныефестивали не включают отменённые и завершённые."""
        titles = set(
            Festival.objects.active().values_list("title", flat=True)
        )
        self.assertNotIn("Фестиваль фейерверков", titles)
        self.assertNotIn("Осенний городской фестиваль", titles)
        self.assertIn("Фестиваль уличной еды", titles)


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
        self.assertEqual(response.context["paginator"].count, 9)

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
        self.assertEqual(summary["completed_count"], 1)
        self.assertEqual(summary["all_count"], 9)
        self.assertEqual(
            summary["visitors_total"],
            sum(
                festival.expected_visitors
                for festival in self.data["festivals"]
                if festival.status in
                (FestivalStatus.PLANNED, FestivalStatus.TODAY)
            ),
        )
        first_day = date.today() + timedelta(days=10)
        self.assertEqual(summary["first_date"], first_day)

    def test_statistics_by_status(self):
        """Статистика показывает все четыре статуса с их количеством."""
        response = self.client.get(reverse("festivals:statistics"))
        counts = {
            item["label"]: item["festivals_count"]
            for item in response.context["by_status"]
        }
        self.assertEqual(counts["Запланирован"], 6)
        self.assertEqual(counts["Идёт сегодня"], 0)
        self.assertEqual(counts["Завершён"], 1)
        self.assertEqual(counts["Отменён"], 2)
        self.assertContains(response, "Завершён")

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

    def test_cbv_titles_come_from_mixin(self):
        """Заголовок страницы и вкладки задаёт примесь DataMixin."""
        response = self.client.get(reverse("festivals:list"))
        self.assertEqual(response.context["title"], "Фестивали")
        response = self.client.get(reverse("festivals:create"))
        self.assertEqual(response.context["title"], "Новый фестиваль")
        festival = self.data["food"]
        response = self.client.get(festival.get_absolute_url())
        self.assertEqual(response.context["title"], festival.title)


class FestivalAdminTests(TestCase):
    """Административная панель: регистрация, списки, поиск и inlines."""

    @classmethod
    def setUpTestData(cls):
        """Создать данные и суперпользователя для входа в Admin."""
        cls.data = create_demo_data()
        cls.user = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@festcity.ru",
            password="secure-pass-123",
        )

    def setUp(self):
        """Войти в административную панель."""
        self.client.force_login(self.user)

    def test_models_are_registered(self):
        """Все три модели проекта зарегистрированы в Admin."""
        from venues.models import Venue
        from organizers.models import Organizer

        self.assertIn(Festival, admin.site._registry)
        self.assertIn(Venue, admin.site._registry)
        self.assertIn(Organizer, admin.site._registry)

    def test_admin_lists_russian_labels(self):
        """Списки моделей открываются и показывают русские названия."""
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "Площадки")
        self.assertContains(response, "Организаторы")
        self.assertContains(response, "Фестивали")

        url = reverse("admin:festivals_festival_changelist")
        response = self.client.get(url)
        self.assertContains(response, "Дата проведения")
        self.assertContains(response, "Статус")
        self.assertContains(response, "Фестиваль уличной еды")
        self.assertContains(response, "Дней до начала")

    def test_admin_search_by_related_venue(self):
        """Поиск находит фестиваль по названию связанной площадки."""
        response = self.client.get(
            reverse("admin:festivals_festival_changelist"),
            {"q": "Зарядье"},
        )
        self.assertContains(response, "Зимний фестиваль света")
        self.assertNotContains(response, "Фестиваль уличной еды")

    def test_admin_filter_by_status(self):
        """Фильтр по статусу ограничивает список фестивалей."""
        response = self.client.get(
            reverse("admin:festivals_festival_changelist"),
            {"status__exact": FestivalStatus.CANCELLED},
        )
        self.assertContains(response, "Отменённый джазовый вечер")
        self.assertNotContains(response, "Джаз на набережной")

    def test_related_festivals_are_shown_as_inlines(self):
        """В карточках площадки и организатора видны их фестивали."""
        venue = self.data["venues"][0]
        response = self.client.get(
            reverse("admin:venues_venue_change", args=[venue.pk])
        )
        self.assertContains(response, "Фестиваль уличной еды")
        self.assertContains(response, "Фестивали")

        organizer = self.data["organizers"][0]
        response = self.client.get(
            reverse("admin:organizers_organizer_change", args=[organizer.pk])
        )
        self.assertContains(response, "Фестиваль уличной еды")

    def test_restore_action_changes_status(self):
        """Массовое действие снимает статус «Отменён»."""
        festival = self.data["cancelled_jazz"]
        self.client.post(
            reverse("admin:festivals_festival_changelist"),
            {
                "action": "restore_festivals",
                "_selected_action": [str(festival.pk)],
            },
        )
        festival.refresh_from_db()
        self.assertEqual(festival.status, FestivalStatus.PLANNED)
