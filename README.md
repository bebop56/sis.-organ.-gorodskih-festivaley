# FestCity — система организации городских фестивалей

Учебный сквозной проект: веб-приложение для планирования городских
фестивалей. Оно помогает организатору подобрать площадку подходящей
вместимости и закрепить её за фестивалем на нужную дату так, чтобы
на одной площадке в один день не проходило два активных мероприятия.

Репозиторий: https://github.com/bebop56/sis.-organ.-gorodskih-festivaley

> **Важно про пути.** После клонирования `manage.py`, `requirements.txt`
> и все Django-приложения находятся **в корне репозитория**. Все команды
> ниже выполняются из корня клона (`sis.-organ.-gorodskih-festivaley`),
> без перехода в дополнительные папки.

---

## Быстрый старт на Windows (PowerShell)

### 1. Подготовьте Python и Git

- Python **3.10 или новее** (проект проверен на Python 3.14 + Django 5.2.18):
  https://www.python.org/downloads/windows/ — при установке отметьте
  **Add python.exe to PATH**;
- Git: https://git-scm.com/download/win.

После установки перезапустите PowerShell и проверьте:

```powershell
python --version
git --version
```

> Если `python` открывает Microsoft Store, используйте `py` вместо
> `python` (например, `py -m venv venv`) или переустановите Python
> с галочкой «Add python.exe to PATH».

### 2. Скачайте проект

```powershell
cd $HOME\Desktop
git clone https://github.com/bebop56/sis.-organ.-gorodskih-festivaley.git
cd sis.-organ.-gorodskih-festivaley
```

Проверьте, что вы в корне проекта:

```powershell
Get-ChildItem manage.py, requirements.txt
```

### 3. Создайте виртуальное окружение и установите зависимости

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m django --version
```

Последняя команда должна вывести `5.2.x`. В начале строки появится
`(venv)` — значит окружение активировано.

> Если PowerShell ругается на «running scripts is disabled on this system»,
> один раз выполните
> `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`
> и повторите активацию. Вместо активации можно сразу писать
> `venv\Scripts\python.exe ...` перед каждой командой.

Устанавливаются: Django 5.2, django-debug-toolbar, Unidecode (для `slug`),
Pillow (для `ImageField` и загрузки фотографий), pytest и flake8.

### 4. Подготовьте базу данных

Исходная база ПР7 `data/festcity.sqlite` уже лежит в репозитории, поэтому
пересоздавать её не обязательно. Если же нужно восстановить её из JSON:

```powershell
python -m db.import_json
```

Ожидаемый вывод: `venues: 4`, `organizers: 3`, `festivals: 11`.

Теперь создайте базу Django и перенесите данные:

```powershell
python manage.py migrate
python manage.py load_festival_data
python manage.py makemigrations --check --dry-run
python manage.py check
```

`load_festival_data` читает `data/festcity.sqlite` в режиме «только чтение»
и записывает данные в `db.sqlite3` через ORM. Команду можно повторять:
она очищает целевые таблицы и заполняет их заново, дубликатов не будет.
Ожидаемый вывод: `venues: 4, organizers: 3, festivals: 11`.

`makemigrations --check --dry-run` должен напечатать `No changes detected`,
а `check` — `System check identified no issues (0 silenced).`

Файл `db.sqlite3` создаётся миграциями и **не хранится в Git**
(он в `.gitignore`).

### 5. Создайте суперпользователя для админки

```powershell
python manage.py createsuperuser
```

Введите имя пользователя, e-mail и придумайте пароль. Эти данные нужны
только для входа на `/admin/`; не публикуйте их в репозитории.

### 6. Запустите сайт

```powershell
python manage.py runserver 127.0.0.1:8000
```

Откройте в браузере http://127.0.0.1:8000/:

| Адрес | Что открывается |
|-------|-----------------|
| `/` | главная: сводка и три ближайших активных фестиваля |
| `/venues/` | список площадок, фильтр по вместимости |
| `/venues/available/?date=2026-12-31&visitors=1000` | поиск свободных площадок |
| `/venues/park-gorkogo-1/` | карточка площадки по slug |
| `/festivals/` | список: поиск, фильтры, сортировка, пагинация |
| `/festivals/?status=active&q=джаз&sort=visitors` | пример поиска с фильтром |
| `/festivals/statistics/` | статистика по фестивалям и площадкам |
| `/festivals/create/` | создание фестиваля через форму |
| `/festivals/<id>/edit/` | редактирование фестиваля |
| `/festivals/<id>/cancel/` | подтверждение отмены (изменения — только POST) |
| `/venues/<slug>/edit/` | редактирование площадки и загрузка фотографии |
| `/admin/` | административная панель (логин из шага 5) |

Загруженные изображения сохраняются в `media/venues/` и отдаются Django
только при `DEBUG = True`; каталог `media/` в Git не попадает.

На страницах сайта справа появляется зелёный маркер **Django Debug
Toolbar**. Нажмите на него и выберите панель SQL, чтобы увидеть запросы
текущей страницы. Панель включена только при `DEBUG = True` и для
`INTERNAL_IPS = ["127.0.0.1", "localhost", "testserver"]`.

Остановить сервер — **Ctrl+C** в окне PowerShell.

### 7. Повторный запуск (когда всё уже установлено)

```powershell
cd $HOME\Desktop\sis.-organ.-gorodskih-festivaley
venv\Scripts\Activate.ps1
python manage.py runserver
```

Без активации окружения можно запускать так:

```powershell
venv\Scripts\python.exe manage.py runserver
```

### 8. Тесты и проверка качества кода

```powershell
pytest -v                              # 24 теста консольного слоя
python manage.py test                  # 79 тестов Django, включая формы ПР11
python manage.py check
python manage.py makemigrations --check --dry-run
flake8 . --extend-exclude=venv
```

Ожидаемо: `24 passed`, `Ran 79 tests ... OK`, `No changes detected`,
замечаний flake8 нет.

### 9. Консольная версия (по желанию)

```powershell
python main.py
```

Меню содержит пункты 1–12 и `0` для выхода. Данные хранятся в
`data/*.json`. Чтобы изменения консольной версии появились на сайте,
выполните после неё:

```powershell
python -m db.import_json
python manage.py load_festival_data
```

---

## Частые проблемы

| Симптом | Решение |
|---------|---------|
| `python` открывает Microsoft Store | использовать `py` вместо `python` |
| «running scripts is disabled on this system» | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` |
| `No module named 'django'` | активируйте `venv` и выполните `pip install -r requirements.txt` |
| `can't open file 'manage.py'` | вы не в корне клона — сделайте `cd $HOME\Desktop\sis.-organ.-gorodskih-festivaley` |
| сервер пишет про неприменённые миграции | выполните `python manage.py migrate` и `load_festival_data` |
| `no such table: venues` | база ПР7 не создана: `python -m db.import_json` |
| `Error: That port is already in use` | `python manage.py runserver 8001` |
| «кракозябры» в консоли | `chcp 65001` перед запуском `python main.py` |
| админка не показывает панель SQL | заходите на `127.0.0.1`, а не на внешний IP; нужен `DEBUG = True` |

---

## Структура репозитория

```text
sis.-organ.-gorodskih-festivaley/   ← корень клона: все команды здесь
├── manage.py              – управление Django-проектом
├── requirements.txt       – зависимости
├── setup.cfg              – настройки pytest и flake8
├── main.py                – консольная версия (меню 1–12, 0 – выход)
├── storage.py, utils.py   – JSON-хранилище и ввод данных
├── festcity/              – settings.py, urls.py, context_processors.py
├── homepage/              – главная страница, 404, статические файлы
├── venues/                – площадки: модель, slug, admin, страницы, форма фото
│   ├── forms.py           – VenueForm с ImageField
│   └── test_forms.py      – тесты загрузки изображения
├── organizers/            – организаторы: модель, admin, тесты
├── festivals/             – фестивали: модель, менеджер, admin, страницы, формы
│   ├── forms.py           – FestivalFilterForm и FestivalForm
│   ├── test_forms.py      – тесты форм, POST-сценариев и валидации
│   └── management/commands/load_festival_data.py
├── models/                – классы предметной области консольной версии
├── db/, sql/              – слой SQLite ПР7 (схема и 16 запросов)
├── data/                  – JSON и база ПР7 (источник для переноса)
├── media/                 – загруженные изображения площадок (не в Git)
├── templates/             – базовый шаблон и меню
└── tests/                 – тесты pytest консольного слоя
```

Отчётные материалы ПР10–ПР11 (скриншоты, `sql_analysis_pr10.txt`,
`Отчет_ПР10_Ильин.docx`, `Отчет_ПР11_Ильин.docx`) хранятся в исходной
учебной папке `reports\` рядом с локальным репозиторием, **вне** Git,
и в GitHub не загружаются.

---

## Устройство проекта

### Сущности и бизнес-правила

- **Venue** (площадка): название, адрес, вместимость, уникальный `slug`;
- **Organizer** (организатор): имя, уникальный e-mail;
- **Festival** (фестиваль): название, дата, площадка, организатор,
  ожидаемое число посетителей и статус.

Статусы (`FestivalStatus`): `planned`, `today`, `completed`, `cancelled`.
Активные — `planned` и `today`: только они занимают площадку и попадают
в статистику. Отменённые и завершённые фестивали остаются в истории,
но площадку не блокируют. Ограничение БД запрещает два активных
фестиваля на одной площадке в один день.

### Страницы и параметры запроса

| URL | Назначение |
|-----|------------|
| `/`, `/venues/`, `/venues/<slug>/` | главная, список площадок, карточка по slug |
| `/venues/available/` | свободные площадки: параметры `date`, `visitors` |
| `/festivals/` | список: `q`, `status=active`, `venue=<id>`, `sort`, `page` |
| `/festivals/<id>/` | карточка фестиваля |
| `/festivals/statistics/` | агрегаты по статусам, площадкам, организаторам |

Значения `sort`: `date`, `date_desc`, `title`, `venue`, `visitors`.
Неизвестное значение заменяется на `date`, некорректный номер страницы
исправляется `Paginator.get_page()`. Постраничный вывод — по 3 записи,
ссылки сохраняют поиск и фильтры через `{% querystring %}`.

### Django ORM

Слой данных построен на моделях `Venue`, `Organizer`, `Festival`
и их миграциях. `Festival.objects` — `FestivalManager` на базе
`FestivalQuerySet` с методами `active()`, `cancelled()`, `completed()`,
`for_date()`, `upcoming()`. В представлениях используются `filter()`,
`exclude()` с подзапросом, `Q`, `select_related()`, `annotate()`,
`aggregate()`, `TruncMonth`, `Coalesce` и `Paginator`.

Slug площадки строится как `slugify(unidecode(name)) + "-" + pk`,
`get_absolute_url()` возвращает `/venues/<slug>/`. Контекстный
процессор `site_info` передаёт в шаблоны название сайта, год и число
площадок.

### Django Admin

Доступен на `/admin/`. Зарегистрированы все три модели: настроены
русскоязычные названия, `list_display`, `search_fields`, `list_filter`,
`date_hierarchy`, сортировка, `autocomplete_fields`, `readonly_fields`,
встроенные формы (`TabularInline`) фестивалей в карточках площадки
и организатора, а также массовые действия по изменению `status`.

Админка не заменяет бизнес-логику: проверка доступности площадки
реализована в ORM-менеджере и ограничении базы данных.

### Django Forms (ПР11)

- `FestivalFilterForm(forms.Form)` обрабатывает GET-параметры `q`, `status`,
  `venue`, `sort`: значения попадают в ORM только после `is_valid()` через
  `cleaned_data`; некорректные параметры дают ошибки полей и общее сообщение;
- `FestivalForm(forms.ModelForm)` создаёт и редактирует фестиваль;
  `labels`, `help_texts` и `widgets` задают русскоязычный интерфейс;
  `clean_festival_date()` запрещает прошедшие даты, `clean()` сравнивает
  ожидаемое число посетителей с вместимостью площадки;
- занятость площадки проверяется через `Festival.objects.active().for_date()`
  с исключением редактируемой записи; дополнительно работает ограничение БД;
- все формы изменения данных передают `{% csrf_token %}`; отмена делает
  POST-запрос и меняет `status` на `cancelled`, GET показывает подтверждение;
- `VenueForm` загружает фотографию площадки через `request.FILES` и
  `enctype="multipart/form-data"`; поле `ImageField` появилось в `Venue`,
  добавлены `MEDIA_URL`, `MEDIA_ROOT` и раздача медиа при `DEBUG = True`.

### Предыдущие этапы

- ПР1–ПР3 — консольная версия, классы `Entity`/`Venue`/`Organizer`/
  `Festival`, JSON-хранилище;
- ПР5–ПР6 — Django-проект, шаблоны, Bootstrap, собственные CSS/JS;
- ПР7 — база `data/festcity.sqlite`, SQL-запросы, поиск и статистика;
- ПР9 — переход на Django ORM, миграции, перенос данных;
- ПР10 — Admin, статусы, менеджер, slug, контекстный процессор, DDT,
  оптимизация SQL;
- ПР11 — Django Forms: GET-фильтрация, ModelForm, валидация, отмена
  через POST и загрузка изображений.

В планах: регистрация организаторов, API, контейнеризация и CI/CD.

## Production-развёртывание (ПР14)

Приложение разворачивается на Ubuntu Server по схеме
**Nginx → Gunicorn → Django → PostgreSQL**. Nginx завершает TLS, отдаёт
статику и медиа, ограничивает частоту запросов к админке и формам.
Gunicorn работает под отдельным пользователем `festcity` и управляется
systemd. Секреты хранятся в `/etc/festcity/festcity.env` и не попадают
в репозиторий.

| Компонент | Файл / команда |
|-----------|----------------|
| Настройки production | `festcity/settings_prod.py`, `DJANGO_SETTINGS_MODULE=festcity.settings_prod` |
| WSGI-сервер | `gunicorn.conf.py`, `deploy/festcity.service` |
| Обратный прокси и TLS | `deploy/nginx/festcity.conf` |
| База данных | PostgreSQL, параметры в `deploy/festcity.env.example` |
| Первый деплой | `sudo DOMAIN=festcity.example.ru bash deploy/bootstrap.sh` |
| Обновление | `sudo bash deploy/deploy.sh` |
| Health-check | `GET /healthz/` (200 — приложение и БД доступны) |
| Мониторинг | `deploy/festcity-health.timer`, `deploy/server_report.sh`, journald |
| Резервные копии | `deploy/festcity-backup.timer`, `deploy/backup.sh` |
| Firewall и защита | UFW (`OpenSSH`, `Nginx Full`), fail2ban, `deploy/sshd_festcity.conf` |

Локальная проверка production-настроек:

```powershell
$env:DJANGO_SECRET_KEY = "local-check-only-long-random-value"
$env:DJANGO_SETTINGS_MODULE = "festcity.settings_prod"
.\venv\Scripts\python.exe manage.py check --deploy
```

После деплоя:

```bash
curl -k https://localhost/healthz/
systemctl status festcity nginx postgresql
journalctl -u festcity -n 50 --no-pager
ufw status verbose
```

