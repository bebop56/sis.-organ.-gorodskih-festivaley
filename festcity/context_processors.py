"""Общие данные, доступные всем шаблонам проекта (ПР10)."""
from datetime import date

from venues.models import Venue


def site_info(request):
    """Передать название сайта, год и число площадок в общие элементы UI.

    Запрос к базе здесь один и очень дешёвый (COUNT): значение нужно в
    навигации на всех страницах. Тяжёлые агрегаты остаются в представлениях.
    """
    return {
        "site_name": "FestCity",
        "current_year": date.today().year,
        "venues_count": Venue.objects.count(),
    }
