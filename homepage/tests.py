"""Тесты страниц веб-интерфейса FestCity (ПР9–ПР10, health-check ПР14)."""
from datetime import date
from unittest import mock

from django.db import DatabaseError
from django.test import TestCase

from festcity.context_processors import site_info
from festcity.testing import create_demo_data


class PagesTests(TestCase):
    """Проверка страниц проекта на данных, созданных в тестовой базе."""

    @classmethod
    def setUpTestData(cls):
        """Создать площадки, организаторов и фестивали для всех тестов."""
        cls.data = create_demo_data()

    def test_index(self):
        """Главная страница открывается и показывает сводку."""
        response = self.client.get("/")
        self.assertContains(response, "FestCity")
        self.assertContains(response, "площадок в городе")
        self.assertContains(response, "Ближайшие фестивали")
        self.assertEqual(response.context["stats"]["festivals"], 6)

    def test_context_processor_supplies_common_data(self):
        """Контекстный процессор передаёт имя, год и число площадок."""
        info = site_info(None)
        self.assertEqual(info["site_name"], "FestCity")
        self.assertEqual(info["current_year"], date.today().year)
        self.assertEqual(info["venues_count"], 4)
        self.assertContains(self.client.get("/"), "площадок: 4")

    def test_venues_list_and_detail(self):
        """Список площадок и карточка площадки строятся по данным моделей."""
        self.assertContains(self.client.get("/venues/"), "Парк Горького")
        venue = self.data["venues"][0]
        response = self.client.get(venue.get_absolute_url())
        self.assertContains(response, "Вместимость")
        self.assertContains(response, venue.slug)

    def test_festivals_list_and_detail(self):
        """Список фестивалей показывает статус, карточка – организатора."""
        self.assertContains(self.client.get("/festivals/"), "отменён")
        self.assertContains(
            self.client.get(f"/festivals/{self.data['food'].pk}/"),
            "Анна Смирнова",
        )

    def test_missing_objects_return_404(self):
        """Отсутствующие объекты и адреса дают ответ 404."""
        self.assertEqual(
            self.client.get("/venues/net-takoy-ploshchadki/").status_code,
            404,
        )
        self.assertEqual(self.client.get("/festivals/999/").status_code, 404)
        self.assertEqual(self.client.get("/nonexistent/").status_code, 404)

    def test_pages_use_templates(self):
        """Страницы используют базовый шаблон и включаемые фрагменты."""
        response = self.client.get("/venues/")
        self.assertTemplateUsed(response, "base.html")
        self.assertTemplateUsed(response, "venues/includes/venue_card.html")
        self.assertContains(response, "Найдено площадок: 4")
        self.assertContains(response, "homepage/css/style.css")
        response = self.client.get("/festivals/999/")
        self.assertTemplateUsed(response, "homepage/404.html")
        self.assertContains(response, "не найдена", status_code=404)

    def test_available_venues_search(self):
        """Поиск свободных площадок учитывает дату и отмену фестиваля."""
        response = self.client.get(
            "/venues/available/",
            {"date": self.data["busy_day"].isoformat(), "visitors": 1000},
        )
        self.assertNotContains(response, "Парк Горького")
        self.assertContains(response, "Набережная Тараса Шевченко")
        response = self.client.get("/venues/available/", {"date": "oops"})
        self.assertContains(response, "ГГГГ-ММ-ДД")

    def test_capacity_filter_and_active_festivals(self):
        """Фильтры по вместимости и по статусу фестиваля работают."""
        response = self.client.get("/venues/", {"min_capacity": 2000})
        self.assertContains(response, "Найдено площадок: 2")
        response = self.client.get("/festivals/", {"status": "active"})
        self.assertNotContains(response, "Фестиваль фейерверков")
        self.assertNotContains(response, "Осенний городской фестиваль")

    def test_statistics_page(self):
        """Страница статистики показывает агрегаты и группировки."""
        response = self.client.get("/festivals/statistics/")
        self.assertTemplateUsed(response, "festivals/statistics.html")
        self.assertContains(response, "Популярные площадки")
        self.assertContains(response, "Анна Смирнова")
        self.assertContains(response, "Завершён")

    def test_home_page_is_class_based(self):
        """Главная отрисовывается классовым представлением TemplateView."""
        from django.views.generic import TemplateView

        from homepage.views import HomePageView

        self.assertTrue(issubclass(HomePageView, TemplateView))
        response = self.client.get("/")
        self.assertTemplateUsed(response, "homepage/index.html")


class HealthCheckTests(TestCase):
    """Проверка служебного адреса мониторинга (ПР14)."""

    def test_health_check_returns_ok(self):
        """Health-check отвечает 200 и подтверждает доступ к базе."""
        response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["database"], "ok")
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_health_check_is_available_without_authorization(self):
        """Мониторинг обращается к адресу без входа в систему."""
        response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertTrue(response.json()["version"])

    def test_health_check_reports_database_failure(self):
        """При недоступной базе health-check отвечает 503."""
        with mock.patch(
            "festcity.health.connection.cursor",
            side_effect=DatabaseError("database is down"),
        ), self.assertLogs("festcity.health", level="ERROR"):
            response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["status"], "error")
        self.assertEqual(response.json()["database"], "error")
        self.assertEqual(response["Cache-Control"], "no-store")
