"""Демонстрационные данные для автоматизированных тестов проекта.

Модуль создаёт те же сущности, что хранятся в базе ПР7, но с датами,
отсчитанными от текущего дня: тесты не зависят от календаря. В ПР10
признак отмены заменён полем status со значениями FestivalStatus.
"""
from datetime import date, timedelta

from festivals.models import Festival, FestivalStatus
from organizers.models import Organizer
from venues.models import Venue


def create_demo_data():
    """Создать площадки, организаторов и фестивали для тестов.

    Возвращает словарь с созданными объектами и датами, чтобы тесты
    могли проверять фильтрацию, статусы и статистику.
    """
    today = date.today()
    park = Venue.objects.create(
        name="Парк Горького",
        address="ул. Крымский Вал, 9",
        capacity=5000,
    )
    embankment = Venue.objects.create(
        name="Набережная Тараса Шевченко",
        address="наб. Тараса Шевченко",
        capacity=3000,
    )
    square = Venue.objects.create(
        name="Площадь Революции",
        address="пл. Революции, 1",
        capacity=1500,
    )
    hall = Venue.objects.create(
        name="Концертный зал «Зарядье»",
        address="ул. Варварка, 6",
        capacity=1600,
    )
    anna = Organizer.objects.create(
        name="Анна Смирнова", email="anna@festcity.ru"
    )
    igor = Organizer.objects.create(
        name="Игорь Волков", email="volkov@jazzfest.ru"
    )
    maria = Organizer.objects.create(
        name="Мария Кузнецова", email="maria@bookfest.ru"
    )

    busy_day = today + timedelta(days=10)
    food = Festival.objects.create(
        title="Фестиваль уличной еды",
        venue=park,
        organizer=anna,
        festival_date=busy_day,
        expected_visitors=3500,
    )
    jazz = Festival.objects.create(
        title="Джаз на набережной",
        venue=embankment,
        organizer=igor,
        festival_date=today + timedelta(days=20),
        expected_visitors=2000,
    )
    book = Festival.objects.create(
        title="Книжный фестиваль",
        venue=square,
        organizer=maria,
        festival_date=today + timedelta(days=30),
        expected_visitors=1200,
    )
    fireworks = Festival.objects.create(
        title="Фестиваль фейерверков",
        venue=park,
        organizer=anna,
        festival_date=today - timedelta(days=10),
        expected_visitors=4500,
        status=FestivalStatus.CANCELLED,
    )
    light = Festival.objects.create(
        title="Зимний фестиваль света",
        venue=hall,
        organizer=igor,
        festival_date=today + timedelta(days=40),
        expected_visitors=1400,
    )
    fair = Festival.objects.create(
        title="Новогодняя ярмарка",
        venue=park,
        organizer=maria,
        festival_date=today + timedelta(days=50),
        expected_visitors=2500,
    )
    theatre = Festival.objects.create(
        title="Фестиваль уличного театра",
        venue=embankment,
        organizer=anna,
        festival_date=today + timedelta(days=60),
        expected_visitors=1800,
    )
    cancelled_jazz = Festival.objects.create(
        title="Отменённый джазовый вечер",
        venue=embankment,
        organizer=igor,
        festival_date=busy_day,
        expected_visitors=900,
        status=FestivalStatus.CANCELLED,
    )
    completed = Festival.objects.create(
        title="Осенний городской фестиваль",
        venue=square,
        organizer=igor,
        festival_date=today - timedelta(days=5),
        expected_visitors=800,
        status=FestivalStatus.COMPLETED,
    )
    return {
        "today": today,
        "busy_day": busy_day,
        "venues": [park, embankment, square, hall],
        "organizers": [anna, igor, maria],
        "festivals": [
            food,
            jazz,
            book,
            fireworks,
            light,
            fair,
            theatre,
            cancelled_jazz,
            completed,
        ],
        "food": food,
        "jazz": jazz,
        "fireworks": fireworks,
        "cancelled_jazz": cancelled_jazz,
        "completed": completed,
    }
