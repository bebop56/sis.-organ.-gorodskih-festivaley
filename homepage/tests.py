"""Тесты страниц веб-интерфейса FestCity (данные получаются через ORM)."""
from django.test import TestCase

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

    def test_venues_list_and_detail(self):
        """Список площадок и карточка площадки строятся по данным моделей."""
        self.assertContains(self.client.get("/venues/"), "Парк Горького")
        self.assertContains(self.client.get("/venues/1/"), "Вместимость")

    def test_festivals_list_and_detail(self):
        """Список фестивалей показывает статус, карточка – организатора."""
        self.assertContains(self.client.get("/festivals/"), "отменён")
        self.assertContains(
            self.client.get(f"/festivals/{self.data['food'].pk}/"),
            "Анна Смирнова",
        )

    def test_missing_objects_return_404(self):
        """Отсутствующие объекты и адреса дают ответ 404."""
        self.assertEqual(self.client.get("/venues/999/").status_code, 404)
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

    def test_statistics_page(self):
        """Страница статистики показывает агрегаты и группировки."""
        response = self.client.get("/festivals/statistics/")
        self.assertTemplateUsed(response, "festivals/statistics.html")
        self.assertContains(response, "Популярные площадки")
        self.assertContains(response, "Анна Смирнова")
