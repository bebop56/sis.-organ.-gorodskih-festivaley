"""Тесты формы площадки и загрузки изображения (ПР11)."""
import os
import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from festcity.testing import create_demo_data

from .models import Venue


class VenueImageFormTests(TestCase):
    """ModelForm площадки принимает файл через request.FILES."""

    @classmethod
    def setUpClass(cls):
        """Создать временный MEDIA_ROOT и убрать файлы после тестов."""
        super().setUpClass()
        cls._media_root = tempfile.mkdtemp()
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_root)
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        """Удалить временные изображения и сбросить настройку MEDIA_ROOT."""
        cls._media_override.disable()
        shutil.rmtree(cls._media_root, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        """Создать площадки и фестивали для тестов."""
        cls.data = create_demo_data()

    def _image_upload(self, name="park.png"):
        """Подготовить небольшое PNG-изображение для загрузки."""
        buffer = BytesIO()
        Image.new("RGB", (120, 80), "orange").save(buffer, format="PNG")
        return SimpleUploadedFile(
            name, buffer.getvalue(), content_type="image/png"
        )

    def test_update_page_contains_multipart_form_and_csrf(self):
        """Форма редактирования содержит enctype и токен CSRF."""
        venue = self.data["venues"][0]
        response = self.client.get(
            reverse("venues:update", args=[venue.slug])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "enctype=\"multipart/form-data\"")
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_image_is_saved_and_shown_on_detail_page(self):
        """Файл попадает в media/, путь — в БД, картинка видна на странице."""
        venue = self.data["venues"][0]
        response = self.client.post(
            reverse("venues:update", args=[venue.slug]),
            {
                "name": venue.name,
                "capacity": venue.capacity,
                "image": self._image_upload(),
            },
        )
        self.assertEqual(response.status_code, 302)
        venue.refresh_from_db()
        self.assertTrue(venue.image.name.startswith("venues/"))
        self.assertTrue(venue.image.storage.exists(venue.image.name))

        detail = self.client.get(venue.get_absolute_url())
        self.assertContains(detail, venue.image.url)

    def test_update_without_image_keeps_optional_field_empty(self):
        """Площадку можно сохранить и без изображения."""
        venue = self.data["venues"][1]
        response = self.client.post(
            reverse("venues:update", args=[venue.slug]),
            {
                "name": venue.name,
                "capacity": 2500,
                "image": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        venue.refresh_from_db()
        self.assertEqual(venue.capacity, 2500)
        self.assertFalse(venue.image)

    def test_oversized_image_is_rejected(self):
        """Пользовательский валидатор ограничивает размер файла."""
        venue = self.data["venues"][2]
        buffer = BytesIO()
        size = 1400
        Image.frombytes(
            "RGB", (size, size), os.urandom(size * size * 3)
        ).save(buffer, format="PNG")
        big_file = SimpleUploadedFile(
            "big.png", buffer.getvalue(), content_type="image/png"
        )
        response = self.client.post(
            reverse("venues:update", args=[venue.slug]),
            {
                "name": venue.name,
                "capacity": venue.capacity,
                "image": big_file,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "5 МБ")
        self.assertEqual(
            Venue.objects.get(pk=venue.pk).capacity, venue.capacity
        )
