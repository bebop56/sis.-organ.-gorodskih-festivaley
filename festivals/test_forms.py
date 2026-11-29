"""Тесты форм и POST-сценариев ПР11 для приложения festivals."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse

from festcity.testing import create_demo_data

from .forms import FestivalFilterForm, FestivalForm
from .models import Festival, FestivalStatus


class FestivalFilterFormTests(TestCase):
    """Форма фильтрации проверяет и преобразует GET-параметры."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def test_form_is_bound_to_get_data(self):
        """Переданные GET-параметры становятся данными формы."""
        form = FestivalFilterForm({"q": "джаз", "sort": "visitors"})
        self.assertTrue(form.is_bound)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["q"], "джаз")
        self.assertEqual(form.cleaned_data["sort"], "visitors")

    def test_form_rejects_unknown_sort_and_venue(self):
        """Недопустимые значения дают ошибки, а не исключение."""
        form = FestivalFilterForm({"sort": "drop table", "venue": "9999"})
        self.assertFalse(form.is_valid())
        self.assertIn("sort", form.errors)
        self.assertIn("venue", form.errors)

    def test_list_page_handles_bad_get_parameters(self):
        """Страница списка не падает и возвращает безопасную сортировку."""
        response = self.client.get(
            reverse("festivals:list"),
            {"sort": "unknown", "venue": "9999", "status": "wrong"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["sort"], "date")
        self.assertEqual(response.context["total"], 9)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(
            response.context["error"],
            "Проверьте введённые значения фильтров.",
        )
        self.assertContains(response, "Проверьте введённые значения фильтров.")

    def test_valid_filters_are_applied(self):
        """Правильные значения формы ограничивают выборку ORM."""
        venue = self.data["venues"][1]
        response = self.client.get(
            reverse("festivals:list"),
            {
                "q": "джаз",
                "status": "active",
                "venue": str(venue.pk),
                "sort": "visitors",
            },
        )
        self.assertTrue(response.context["form"].is_valid())
        titles = [item.title for item in response.context["festivals"]]
        self.assertEqual(titles, ["Джаз на набережной"])
        self.assertTrue(response.context["only_active"])


class FestivalFormTests(TestCase):
    """Проверка отдельных полей и связанных значений ModelForm."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def _payload(self, **overrides):
        """Подготовить корректные данные формы с возможностью правки."""
        payload = {
            "title": "Летний фестиваль",
            "venue": self.data["venues"][2].pk,
            "organizer": self.data["organizers"][0].pk,
            "festival_date": self.data["today"] + timedelta(days=70),
            "expected_visitors": 100,
        }
        payload.update(overrides)
        return payload

    def test_past_date_is_rejected(self):
        """Метод clean_festival_date запрещает прошедшую дату."""
        form = FestivalForm(
            self._payload(
                festival_date=self.data["today"] - timedelta(days=1)
            )
        )
        self.assertFalse(form.is_valid())
        self.assertIn("festival_date", form.errors)

    def test_visitors_cannot_exceed_venue_capacity(self):
        """Метод clean() сравнивает число гостей и вместимость площадки."""
        form = FestivalForm(self._payload(expected_visitors=99999))
        self.assertFalse(form.is_valid())
        self.assertIn("expected_visitors", form.errors)

    def test_valid_form_is_accepted(self):
        """Корректные данные проходят валидацию."""
        form = FestivalForm(self._payload())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["title"], "Летний фестиваль")


class FestivalFormViewsTests(TestCase):
    """Создание, редактирование и отмена фестиваля через веб-формы."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def _payload(self, **overrides):
        """Подготовить корректные данные POST-запроса."""
        payload = {
            "title": "Новый городской фестиваль",
            "venue": self.data["venues"][2].pk,
            "organizer": self.data["organizers"][0].pk,
            "festival_date": self.data["today"] + timedelta(days=70),
            "expected_visitors": 100,
        }
        payload.update(overrides)
        return payload

    def test_create_page_contains_csrf_and_initial_date(self):
        """GET формы создания содержит токен и начальную дату."""
        response = self.client.get(reverse("festivals:create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertEqual(
            response.context["form"].initial["festival_date"],
            self.data["today"],
        )
        # HTML-поле type="date" принимает только формат ISO (YYYY-MM-DD).
        self.assertContains(
            response,
            f'name="festival_date" value="{self.data["today"].isoformat()}"',
        )

    def test_create_saves_festival_and_redirects(self):
        """Успешный POST создаёт запись и ведёт на её карточку."""
        response = self.client.post(
            reverse("festivals:create"), self._payload()
        )
        festival = Festival.objects.get(
            title="Новый городской фестиваль"
        )
        self.assertRedirects(
            response,
            festival.get_absolute_url(),
            fetch_redirect_response=False,
        )
        self.assertEqual(festival.status, FestivalStatus.PLANNED)

    def test_create_rejects_busy_venue(self):
        """Активный фестиваль блокирует площадку на эту дату."""
        response = self.client.post(
            reverse("festivals:create"),
            self._payload(
                venue=self.data["food"].venue.pk,
                festival_date=self.data["busy_day"],
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertFalse(
            Festival.objects.filter(title="Новый городской фестиваль").exists()
        )

    def test_create_allows_venue_with_cancelled_festival(self):
        """Отменённый фестиваль не занимает площадку."""
        response = self.client.post(
            reverse("festivals:create"),
            self._payload(
                venue=self.data["cancelled_jazz"].venue.pk,
                festival_date=self.data["busy_day"],
            ),
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Festival.objects.filter(
                title="Новый городской фестиваль",
                festival_date=self.data["busy_day"],
            ).exists()
        )

    def test_update_form_prefills_existing_values(self):
        """Редактирование использует instance и текущие значения объекта."""
        festival = self.data["food"]
        response = self.client.get(
            reverse("festivals:update", args=[festival.pk])
        )
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(form.instance.pk, festival.pk)
        self.assertEqual(form.initial["title"], festival.title)

    def test_update_does_not_conflict_with_itself(self):
        """При редактировании фестиваль не конфликтует сам с собой."""
        festival = self.data["food"]
        response = self.client.post(
            reverse("festivals:update", args=[festival.pk]),
            {
                "title": "Обновлённый фестиваль уличной еды",
                "venue": festival.venue.pk,
                "organizer": festival.organizer.pk,
                "festival_date": festival.festival_date,
                "expected_visitors": festival.expected_visitors,
            },
        )
        self.assertEqual(response.status_code, 302)
        festival.refresh_from_db()
        self.assertEqual(festival.title, "Обновлённый фестиваль уличной еды")

    def test_update_rejects_conflict_with_other_festival(self):
        """Перенос на занятую площадку даёт общую ошибку формы."""
        festival = self.data["jazz"]
        response = self.client.post(
            reverse("festivals:update", args=[festival.pk]),
            self._payload(
                venue=self.data["food"].venue.pk,
                festival_date=self.data["busy_day"],
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())

    def test_cancel_requires_post_confirmation(self):
        """GET показывает подтверждение, POST меняет статус на отменён."""
        festival = self.data["jazz"]
        url = reverse("festivals:cancel", args=[festival.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "csrfmiddlewaretoken")
        festival.refresh_from_db()
        self.assertEqual(festival.status, FestivalStatus.PLANNED)

        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        festival.refresh_from_db()
        self.assertEqual(festival.status, FestivalStatus.CANCELLED)

    def test_missing_festival_pages_return_404(self):
        """Несуществующий объект обрабатывается через get_object_or_404."""
        for name in ("update", "cancel"):
            url = reverse(f"festivals:{name}", args=[999])
            self.assertEqual(self.client.get(url).status_code, 404)
