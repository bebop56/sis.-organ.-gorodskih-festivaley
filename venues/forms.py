"""Форма площадки с загрузкой изображения (ПР11)."""
from django import forms

from .models import Venue


class VenueForm(forms.ModelForm):
    """Редактирование названия, вместимости и фотографии площадки.

    Поле slug не доступно пользователю: оно формируется приложением
    автоматически и не должно меняться через форму.
    """

    class Meta:
        model = Venue
        fields = ["name", "capacity", "image"]
        labels = {
            "name": "Название площадки",
            "capacity": "Вместимость, чел.",
            "image": "Изображение",
        }
        help_texts = {
            "name": "Полное название, которое увидят посетители.",
            "capacity": "Сколько посетителей вмещает площадка.",
            "image": (
                "Необязательно: JPEG, PNG или другой формат, "
                "который понимает Pillow."
            ),
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "capacity": forms.NumberInput(
                attrs={"class": "form-control", "min": 1}
            ),
            "image": forms.ClearableFileInput(attrs={"class": "form-control"}),
        }

    def clean_image(self):
        """Ограничить размер загружаемого файла пятью мегабайтами."""
        image = self.cleaned_data.get("image")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "Размер изображения не должен превышать 5 МБ."
            )
        return image
