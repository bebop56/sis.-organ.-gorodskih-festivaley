# ПР13 — Классовые представления (CBV) в Django

Проект: **FestCity** — система управления городскими фестивалями.
Репозиторий: https://github.com/bebop56/sis.-organ.-gorodskih-festivaley
Ветка: `main`.

> **Соответствие предметной области.** В методичке примеры даны на проекте Roomly,
> в реализации используется предметная область FestCity:
>
> | Roomly (методичка) | FestCity (проект) |
> |--------------------|-------------------|
> | `Room` — помещение | `Venue` — площадка |
> | `User` — пользователь | `Organizer` — организатор |
> | `Booking` — бронирование | `Festival` — фестиваль |
> | `booking_date` | `festival_date` |
> | `room__name`, `user__name` | `venue__name`, `organizer__name` |
> | `BookingListView` | `FestivalListView` |
> | `BookingDetailView` | `FestivalDetailView` |
> | `BookingCreateView` / `BookingUpdateView` | `FestivalCreateView` / `FestivalUpdateView` |

Практическая работа: `PR13_Django_View.pdf`, тема — Class-Based Views (CBV),
`TemplateView`, `ListView`, `DetailView`, `CreateView`, `UpdateView`, пагинация,
`get_queryset()`, `get_context_data()`, `extra_context`.

---

## 1. Что такое CBV и чем они отличаются от FBV?

FBV (Function-Based View) — представление-функция, которое принимает `request`
и само решает, что делать для GET/POST. CBV (Class-Based View) — представление-класс,
где логика разнесена по методам (`get()`, `post()`, `get_queryset()`,
`get_context_data()`, `form_valid()` и т. д.). CBV удобно переиспользовать и
расширять через наследование и миксины.

В FestCity список, карточка, создание, редактирование и статистика фестивалей
реализованы как CBV (`festivals/views.py`), а отмена фестиваля оставлена FBV,
потому что это простое подтверждающее действие только по POST.

## 2. Как класс-представление подключается в `urls.py`?

CBV подключается через метод `as_view()`, который возвращает вызываемую view-функцию:

```python
path("", views.FestivalListView.as_view(), name="list"),
path("<int:festival_id>/", views.FestivalDetailView.as_view(), name="detail"),
path("create/", views.FestivalCreateView.as_view(), name="create"),
path("<int:festival_id>/edit/", views.FestivalUpdateView.as_view(), name="update"),
```

Маршруты объявлены в `festivals/urls.py`.

## 3. Для чего используется `ListView`?

`ListView` отвечает за вывод списка объектов. Он сам получает queryset,
передаёт его в шаблон и умеет пагинировать данные.

В проекте `FestivalListView`:
- задаёт `model = Festival`, `template_name`, `context_object_name = "festivals"`;
- в `get_queryset()` собирает выборку с фильтрами, поиском и сортировкой;
- в `paginate_queryset()` сохраняет привычное поведение пагинации через
  `paginator.get_page()` (некорректный номер страницы не ломает страницу);
- в `get_context_data()` добавляет форму фильтра, ошибки, параметры сортировки
  и счётчик результатов.

## 4. Как в `ListView` работает пагинация?

Пагинация включается атрибутом `paginate_by`:

```python
class FestivalListView(ListView):
    paginate_by = 3
```

После этого Django добавляет в контекст `page_obj`, `paginator`, `is_paginated`.
В шаблоне `festivals/templates/festivals/festival_list.html` используются
`page_obj.has_previous/has_next`, `page_obj.number`, `paginator.num_pages`,
а ссылки на страницы формируются через `{% querystring page=... %}`, поэтому
фильтры и сортировка сохраняются при переходе по страницам.

## 5. Для чего используется `DetailView`?

`DetailView` показывает один объект. Django сам получает объект по параметру
URL (в проекте `pk_url_kwarg = "festival_id"`).

`FestivalDetailView` переопределяет:
- `get_queryset()` — загружает `venue` и `organizer` через `select_related()`,
  чтобы не было лишних SQL-запросов;
- `get_context_data()` — добавляет `days_left` (сколько дней до фестиваля).

Шаблон: `festivals/templates/festivals/festival_detail.html`.

## 6. Для чего используются `CreateView` и `UpdateView`?

`CreateView` и `UpdateView` обрабатывают формы модели: показывают форму на GET
и сохраняют данные на POST.

В FestCity:
- `FestivalCreateView` использует `FestivalForm`, подставляет дату по умолчанию
  в `get_initial()`, проверяет занятость площадки и сохраняет фестиваль;
- `FestivalUpdateView` использует тот же `FestivalForm`, но получает существующий
  объект по `festival_id` и не считает конфликтом сам редактируемый фестиваль.

Общая бизнес-проверка вынесена в `_save_festival_form()`: площадка не может
быть занята двумя активными фестивалями в один день, при гонке ошибка также
ловится через `IntegrityError`.

## 7. В чём разница между `get_queryset()` и `get_context_data()`?

`get_queryset()` отвечает за выборку данных (что именно достаём из БД).
`get_context_data()` отвечает за данные шаблона (что передаём в контекст).

Пример из проекта:
- `FestivalListView.get_queryset()` применяет поиск/фильтры/сортировку;
- `FestivalListView.get_context_data()` кладёт в контекст `form`, `error`,
  `total`, `sort_options`, `only_active`, `query`.

## 8. Чем полезны `extra_context` и `get_context_data()`?

`extra_context` удобен для статических значений, которые не зависят от запроса.
`get_context_data()` нужен, когда контекст вычисляется динамически.

В текущей реализации FestCity используется `get_context_data()`, потому что
контекст зависит от GET-параметров, результатов фильтрации, пагинации и
агрегатов статистики. Для статистики это особенно важно: `StatisticsView`
собирает summary/группировки по площадкам, организаторам, месяцам и статусам.

## 9. Что было изменено в коде проекта

- `festivals/views.py` — FBV списка/карточки/создания/редактирования переведены
  на `FestivalListView`, `FestivalDetailView`, `FestivalCreateView`,
  `FestivalUpdateView`; статистика оформлена как `StatisticsView(ListView)`.
- `festivals/urls.py` — маршруты подключены через `as_view()`.
- `festivals/models.py` — оставлена модель/менеджер/статусы (без изменений по
  бизнес-логике, уже были готовы в предыдущих практиках).
- Данные БД приведены к рабочему состоянию: есть актуальные запланированные
  фестивали, есть фестиваль «сегодня», отменённые и завершённые записи.

## 10. Проверка

Проверка выполнялась командой:

```bash
.\venv\Scripts\python.exe manage.py test --verbosity=0
```

Результат: `Ran 79 tests in ... OK`.

Дополнительно проверены страницы локальным тест-клиентом Django:
`/`, `/festivals/`, `/festivals/<id>/`, `/festivals/create/`,
`/festivals/statistics/`, `/venues/` — ответы 200.

## Итог

Практика ПР13 выполнена на проекте FestCity: основные представления фестивалей
переведены на CBV, сохранены фильтрация, пагинация, валидация формы и проверка
занятости площадки. Проект открывается без ошибок, в списке есть рабочие
фестивали (запланированные, сегодняшний, завершённый и отменённые примеры).
