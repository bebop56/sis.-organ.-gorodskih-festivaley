"""Тесты модели организатора (ПР9)."""
from django.core.exceptions import ValidationError
from django.test import TestCase

from festcity.testing import create_demo_data

from .models import Organizer


class OrganizerModelTests(TestCase):
    """Модель Organizer: поля, проверки и обратная связь с фестивалями."""

    @classmethod
    def setUpTestData(cls):
        """Создать демонстрационные данные."""
        cls.data = create_demo_data()

    def test_string_representation(self):
        """Строковое представление содержит имя и адрес почты."""
        organizer = self.data["organizers"][0]
        self.assertEqual(
            str(organizer), "Анна Смирнова <anna@festcity.ru>"
        )

    def test_default_ordering_by_name(self):
        """Организаторы по умолчанию упорядочены по имени."""
        names = list(Organizer.objects.values_list("name", flat=True))
        self.assertEqual(names, sorted(names))

    def test_related_festivals_are_available(self):
        """Через обратную связь видны фестивали организатора."""
        anna = self.data["organizers"][0]
        titles = {festival.title for festival in anna.festivals.all()}
        self.assertEqual(
            titles,
            {"Фестиваль уличной еды", "Фестиваль фейерверков",
             "Фестиваль уличного театра"},
        )

    def test_email_must_be_unique(self):
        """Повторяющийся адрес почты не проходит проверку модели."""
        duplicate = Organizer(name="Другой организатор",
                              email="anna@festcity.ru")
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_invalid_email_is_rejected(self):
        """Адрес почты проверяется валидатором поля."""
        with self.assertRaises(ValidationError):
            Organizer(name="Без почты", email="not-an-email").full_clean()
