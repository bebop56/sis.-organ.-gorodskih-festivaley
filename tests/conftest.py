import shutil
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from models import Organizer, Venue

DAY = date(2026, 9, 19)

TESTS_TMP_DIR = Path(__file__).resolve().parent.parent / "tmp" / "pytest"


@pytest.fixture
def tmp_dir():
    """Временный каталог для тестов, работающих с файлами.

    Каталог создаётся внутри проекта и удаляется после теста, поэтому
    тесты не зависят от системного временного каталога.
    """
    TESTS_TMP_DIR.mkdir(parents=True, exist_ok=True)
    path = TESTS_TMP_DIR / f"case-{uuid4().hex[:8]}"
    path.mkdir()
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def venues() -> list[Venue]:
    return [
        Venue(1, "Парк Горького", "Крымский Вал, 9", 5000),
        Venue(2, "Площадь Революции", "пл. Революции, 1", 1500),
    ]


@pytest.fixture
def organizers() -> list[Organizer]:
    return [
        Organizer(1, "Анна Смирнова", "anna@festcity.ru"),
        Organizer(2, "Игорь Волков", "volkov@jazzfest.ru"),
    ]
