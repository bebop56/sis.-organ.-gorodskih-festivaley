"""Формы фестивалей: фильтрация списка и ModelForm записи (ПР11)."""
from django import forms
from django.utils import timezone

from venues.models import Venue

from .models import Festival

# Допустимые варианты сортировки: параметр запроса → подпись и поля модели.
# Вынесены сюда, чтобы форма и представление использовали один источник.
SORT_OPTIONS = {
    "date": ("По дате", ("festival_date", "title")),
    "date_desc": ("Сначала поздние", ("-festival_date", "title")),
    "title": ("По названию", ("title",)),
    "venue": ("По площадке", ("venue__name", "festival_date")),
    "visitors": ("По числу посетителей", ("-expected_visitors", "title")),
}
DEFAULT_SORT = "date"


class FestivalFilterForm(forms.Form):
    """Форма фильтрации списка фестивалей через GET-параметры.

    Все поля необязательны: пустая форма означает «показать все записи».
    Django сам преобразует строку `venue` в объект Venue и проверит, что
    значение сортировки входит в разрешённый список.
    """

    q = forms.CharField(
        required=False,
        label="Поиск",
        widget=forms.TextInput(
            attrs={
                "type": "search",
                "class": "form-control",
                "placeholder": "название, площадка, организатор",
            }
        ),
    )
    status = forms.ChoiceField(
        required=False,
        label="Статус",
        choices=[
            ("", "Все фестивали"),
            ("active", "Только активные"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    venue = forms.ModelChoiceField(
        required=False,
        label="Площадка",
        queryset=Venue.objects.order_by("name"),
        empty_label="Все площадки",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    sort = forms.ChoiceField(
        required=False,
        label="Сортировка",
        choices=[
            (value, label) for value, (label, _) in SORT_OPTIONS.items()
        ],
        initial=DEFAULT_SORT,
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class FestivalForm(forms.ModelForm):
    """Создание и редактирование фестиваля.

    Статус намеренно не показан пользователю: начальное значение задаёт
    модель, а при сохранении оно уточняется по дате. Проверка занятости
    площадки выполняется в представлении, так как требует запроса к БД
    с учётом текущего объекта.
    """

    class Meta:
        model = Festival
        fields = [
            "title",
            "venue",
            "organizer",
            "festival_date",
            "expected_visitors",
        ]
        labels = {
            "title": "Название фестиваля",
            "venue": "Площадка",
            "organizer": "Организатор",
            "festival_date": "Дата проведения",
            "expected_visitors": "Ожидается посетителей",
        }
        help_texts = {
            "title": "Название, которое будет показано на сайте.",
            "venue": "Выберите площадку на выбранную дату.",
            "festival_date": "Укажите дату проведения фестиваля.",
            "expected_visitors": "Число посетителей должно быть больше нуля.",
        }
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "venue": forms.Select(attrs={"class": "form-select"}),
            "organizer": forms.Select(attrs={"class": "form-select"}),
            "festival_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"},
                format="%Y-%m-%d",
            ),
            "expected_visitors": forms.NumberInput(
                attrs={"class": "form-control", "min": 1}
            ),
        }

    def clean_festival_date(self):
        """Запретить планировать фестиваль на прошедшую дату."""
        festival_date = self.cleaned_data["festival_date"]
        if festival_date < timezone.localdate():
            raise forms.ValidationError(
                "Нельзя создать фестиваль на прошедшую дату."
            )
        return festival_date

    def clean(self):
        """Проверить связанные поля: число гостей не больше вместимости."""
        cleaned_data = super().clean()
        venue = cleaned_data.get("venue")
        visitors = cleaned_data.get("expected_visitors")
        if venue and visitors and visitors > venue.capacity:
            self.add_error(
                "expected_visitors",
                (
                    f"Площадка «{venue.name}» вмещает "
                    f"не более {venue.capacity} чел."
                ),
            )
        return cleaned_data
