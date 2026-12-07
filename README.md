# MOTOREX: вебзастосунок автомагазину + REST API

Навчальний проєкт групи ІПЗ-22 (Flask + SQLite). Лабораторна робота №5: «Розробка RESTful API з документацією» (рівні 1, 2 і 3).

**Команда:** Хомич Максим Віталійович, Жук Діана Валеріївна, Сієнко Володимир Павлович.
**Репозиторій:** https://github.com/Maksimka111222/auto_shop

## Про проєкт

MOTOREX має два інтерфейси до однієї бази SQLite. Перший — сайт із каталогом, кошиком, адмін-панеллю та особистим кабінетом (ЛР3, ЛР4). Другий — REST API, який віддає ті самі дані у форматі JSON (ЛР5). API підключене окремими Blueprint-ами, тому сайт працює як і раніше.

## Технології

| Що | Навіщо |
|---|---|
| Python 3, Flask 3 | вебфреймворк, Blueprint-и |
| SQLite (`sqlite3`) | база даних з ЛР4 |
| flasgger | Swagger UI на основі YAML-докстрінгів |
| Postman | тестування API (`postman_collection.json`) |
| unittest | автотести (`tests/test_app.py`, `tests/test_api.py`) |

## Запуск

```bash
git clone https://github.com/Maksimka111222/auto_shop.git
cd auto_shop
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
rm db.sqlite                     # Windows (PowerShell): del db.sqlite
python seed_data.py              # тестові дані: 9 авто, 2 користувачі, замовлення, відгук
python app.py
```

- Сайт: http://127.0.0.1:5000/
- Swagger UI: http://127.0.0.1:5000/apidocs/ (список угорі перемикає v1 і v2)
- Автотести: `python -m unittest -v`

Якщо при запуску з'являється `ModuleNotFoundError: No module named 'pkg_resources'`, виконайте `pip install "setuptools<82"`.

## Структура API

```text
app.py                 створення застосунку, Swagger, централізовані обробники помилок
models.py              робота з БД (ЛР4) + функції для API в кінці файлу
swagger_config.py      заголовок Swagger і схеми (definitions)
routes/api_common.py   валідація, ApiError, серіалізація, пагінація
routes/api_v1.py       /api/v1: базовий CRUD
routes/api_v2.py       /api/v2: пошук, фільтри, сортування, пагінація
tests/test_api.py      автотести API
postman_collection.json
```

## Ендпоінти

### v1 (`/api/v1`): базовий CRUD

| Метод | URI | Опис | Коди відповідей |
|---|---|---|---|
| GET | `/api/v1/cars` | Список усіх авто | 200 |
| GET | `/api/v1/cars/<id>` | Одне авто | 200, 404 |
| POST | `/api/v1/cars` | Створити авто | 201 (+Location), 400 |
| PUT | `/api/v1/cars/<id>` | Повністю замінити авто | 200, 400, 404 |
| PATCH | `/api/v1/cars/<id>` | Частково оновити (наприклад, ціну, наявність) | 200, 400, 404 |
| DELETE | `/api/v1/cars/<id>` | Видалити авто | 204, 404, 409 |
| GET | `/api/v1/orders` | Замовлення з позиціями (`?status=`) | 200, 400 |
| GET | `/api/v1/orders/<id>` | Одне замовлення | 200, 404 |
| POST | `/api/v1/orders` | Створити замовлення | 201 (+Location), 400, 409 |
| PATCH | `/api/v1/orders/<id>/status` | Змінити статус | 200, 400, 404 |
| GET | `/api/v1/feedback` | Список відгуків | 200 |
| GET | `/api/v1/feedback/<id>` | Один відгук | 200, 404 |
| POST | `/api/v1/feedback` | Залишити відгук | 201 (+Location), 400 |

### v2 (`/api/v2`): розширене читання

| Метод | URI | Опис | Коди відповідей |
|---|---|---|---|
| GET | `/api/v2/cars` | Пошук `q`, фільтри, `sort`, пагінація | 200, 400 |
| GET | `/api/v2/cars/<id>` | Одне авто з `links.self` | 200, 404 |
| GET | `/api/v2/orders` | Замовлення: `status`, пагінація | 200, 400 |
| GET | `/api/v2/orders/<id>` | Одне замовлення з `links.self` | 200, 404 |
| GET | `/api/v2/feedback` | Відгуки: `is_processed`, пагінація | 200, 400 |

Недозволений метод на існуючій адресі повертає 405, будь-яка неіснуюча адреса під `/api/` повертає 404. Обидва випадки у форматі JSON.

## Відмінності v1 і v2

| | v1 | v2 |
|---|---|---|
| Формат списку | масив `[...]` | об'єкт `{"items": [...], "total": 9, "page": 1, "per_page": 10, "pages": 1}` |
| Пошук і фільтри | немає | `q`, `brand`, `body_type`, `fuel`, `transmission`, `price_min`, `price_max`, `in_stock` |
| Сортування | за замовчуванням | `sort=new / price_asc / price_desc / name` |
| Пагінація | немає | `page` (від 1), `per_page` (1-50, за замовчуванням 10) |
| Посилання | немає | `links.self` у кожному об'єкті |
| Запис (POST, PUT, PATCH, DELETE) | є | немає, використовується v1 |

Формат відповіді списку змінився несумісно, тому це окрема версія. Клієнти v1 продовжують працювати без змін.

## Формат помилок і валідація

Усі помилки на `/api/...` повертаються як JSON, а не HTML:

```json
{
  "error": "Помилка валідації",
  "status_code": 400,
  "details": [
    {"field": "price", "message": "обов'язкове поле"}
  ]
}
```

Валідація (`routes/api_common.py`) працює так:

1. `request.get_json(silent=True)` повертає `None`, якщо Content-Type не JSON або JSON зламаний. Тоді відповідь 400. Тіло має бути JSON-об'єктом.
2. Перевіряються обов'язкові поля й типи (`str`, `int`, `float`). `true` і `false` не приймаються як числа.
3. Невідомі поля відхиляються (суворий режим).
4. Ціна має бути більшою за 0, рік від 1950 до 2100, кількість у замовленні від 1 до 5, а марка, модель та ім'я не порожні.
5. Тип кузова, пальне, коробка й статус замовлення мають бути зі списків у `models.py`.
6. Усі знайдені помилки повертаються одразу списком `details`, а не по одній.
7. У замовленні кожне авто має існувати (інакше 400) і бути в наявності (інакше 409). Ціни беруться з БД, а не з запиту.

Єдина точка обробки помилок знаходиться в `app.py`: власний виняток `ApiError`, обробники 400, 403, 404, 405, 500 та загальний обробник `Exception`. Для адрес поза `/api/` сайт, як і раніше, показує HTML-сторінки.

Поле `in_stock` (наявність) додано в таблицю `cars` міграцією з `DEFAULT 1`, тому наявні дані й сайт не ламаються.

## Тестування

**Postman.** Імпортуйте `postman_collection.json` (Bruno теж уміє імпортувати колекції Postman). Папки: `API v1 - Products`, `API v1 - Orders & Feedback`, `API v2 - Search & Pagination`, `Negative Tests - Errors 400 & 404`. Для запуску на чистій базі натисніть Run collection і залиште порядок за замовчуванням: деякі запити використовують `{{created_car_id}}` і `{{created_order_id}}` з попередніх.

**Автотести.** `python -m unittest -v` виконує і тести ЛР4, і тести API.

### Скріншоти

![Postman: успішний запит](lab-reports/image/lab05/postman-success.png)
![Postman: запит з помилкою 400/404](lab-reports/image/lab05/postman-error.png)
![Postman: Collection Runner](lab-reports/image/lab05/postman-runner.png)
![Swagger UI: /apidocs/](lab-reports/image/lab05/swagger.png)

## Обмеження

- Запис через API не захищений автентифікацією (для навчальної роботи). У реальному проєкті потрібні токени або сесії та перевірка ролі admin.
- Пагінація виконується в пам'яті після вибірки з БД. Для великих таблиць її слід переносити в SQL (`LIMIT`/`OFFSET`).
- Немає обмеження кількості запитів (rate limiting).

## Висновки

У цій лабораторній роботі ми підключили клієнтську частину до API з ЛР5: створили сторінку `/api-demo`, яка показує список відгуків і дозволяє додати новий через форму без перезавантаження. Ми навчилися користуватися `fetch()` з `async/await` і зрозуміли, що `fetch()` не вважає помилкою відповіді 404 чи 500, тому після кожного запиту треба перевіряти `response.ok`. Найбільше часу забрала обробка помилок: довелося зробити, щоб користувач бачив зрозуміле повідомлення і коли не пройшла валідація, і коли сервер вимкнений. Також ми розібралися, що таке CORS, і чому він нам не потрібен: сторінку й API віддає один Flask-сервер. ШІ-асистент допоміг із структурою JavaScript-коду та поясненням тем, а працездатність сторінки ми перевіряли самі в браузері.



---

# Контейнеризація проєкту (ЛР8)

Лабораторна робота №8: «Контейнеризація проєкту». Застосунок MOTOREX запаковано в Docker-контейнер, базу даних SQLite винесено в окремий volume, додано змінні середовища, healthcheck, режим розробки, Nginx і резервні копії бази.

## Про застосунок

MOTOREX це вебзастосунок автомагазину на Flask з базою SQLite: каталог авто з пошуком і фільтрами, кошик і замовлення, тест-драйви, відгуки, користувачі з ролями, адмін-панель, REST API (`/api/v1`, `/api/v2`) з документацією Swagger (`/apidocs/`) та демонстраційна сторінка клієнта API (`/api-demo`). У ЛР8 ми запакували його в Docker-контейнер: застосунок працює під Gunicorn, а файл бази лежить у named volume і не зникає при перезапуску.

## Файли контейнеризації

```text
Dockerfile          багатоетапна збірка образу (python:3.13-slim)
.dockerignore       що не потрапляє в образ (.env, .git, локальна БД, тести кешу)
compose.yaml        робочий режим: web (+ nginx за профілем), volume, healthcheck
compose.dev.yaml    режим розробки: код з диска, FLASK_DEBUG=1
nginx.conf          reverse proxy на порту 80 і роздача /static/
.env.example        шаблон змінних середовища (справжній .env у Git не потрапляє)
scripts/db_tool.py  резервні копії та відновлення бази SQLite
```

## Запуск у Docker (від клонування до браузера)

Потрібен встановлений і запущений Docker Desktop.

```bash
git clone https://github.com/Maksimka111222/auto_shop.git
cd auto_shop
cp .env.example .env              # Windows PowerShell: Copy-Item .env.example .env
# відкрийте .env і вкажіть свій SECRET_KEY
docker compose up -d --build
docker compose exec web python seed_data.py    # демо-дані (лише при першому запуску)
```

Відкрийте http://localhost:5000. Перевірка стану: `docker compose ps` (статус `healthy`) і http://localhost:5000/health.

Якщо порт 5000 зайнятий (на macOS його займає AirPlay Receiver), додайте в `.env` рядок `WEB_PORT=5001` і відкривайте http://localhost:5001.

Демо-акаунти після `seed_data.py`: `admin@motorex.ua` / `admin123` (адміністратор) і `client@motorex.ua` / `client123` (клієнт). Лише для навчального проєкту.

![Контейнер у стані healthy](lab-reports/image/lab08/compose-ps-healthy.png)

![Сайт, що працює в контейнері](lab-reports/image/lab08/site-running.png)

### Інші режими

| Режим | Команда |
|---|---|
| Робочий + Nginx на порту 80 | `docker compose --profile nginx up -d` |
| Розробка (код з диска, `FLASK_DEBUG=1`) | `docker compose -f compose.dev.yaml up --build` |
| Зупинка (дані лишаються) | `docker compose down` |
| Зупинка з видаленням даних | `docker compose down -v` |
| Логи | `docker compose logs -f web` |
| Статус перевірки здоров'я | `docker inspect --format "{{json .State.Health}}" flask_app` |

## Docker-образ

| Параметр | Значення |
|---|---|
| Базовий образ | `python:3.13-slim` (на обох етапах однаковий) |
| Багатоетапна збірка | так: етап `builder` ставить пакети у `/opt/venv`, у фінальний образ копіюється лише це віртуальне середовище |
| Розмір образу | 262 МБ на диску (стиснений 57,7 МБ), за даними `docker images` |
| Кешування шарів | `requirements.txt` копіюється і встановлюється окремо від коду |
| Користувач | `app` (uid 1000), не root |
| Змінні в образі | `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1`, `DATABASE_PATH=/app/data/database.db` |
| Порт | `EXPOSE 5000` |
| HEALTHCHECK | Python `urllib.request` на `/health` (у slim-образі немає `curl` і `wget`) |
| Команда запуску | Gunicorn: 2 воркери по 4 потоки, `--preload`, логи у stdout і stderr |

![Розмір образу](lab-reports/image/lab08/images-size.png)

## compose.yaml: сервіси і volumes

| Сервіс або ресурс | Призначення |
|---|---|
| `web` | Flask-застосунок. `env_file: .env`, `restart: unless-stopped`, healthcheck, ротація логів (10 МБ, 3 файли) |
| `nginx` (профіль `nginx`) | reverse proxy на порту 80, віддає `/static/` напряму, чекає, поки `web` стане `healthy` |
| volume `sqlite_data` | named volume, змонтований у `/app/data`; тут лежать `database.db` і папка `backups/` |

Окремий `compose.dev.yaml` для розробки: код підключено з диска (`.:/app`), увімкнено `FLASK_DEBUG=1`, база лежить в окремому volume `sqlite_data_dev`, щоб не змішуватися з робочою.

![Сайт через Nginx на порту 80](lab-reports/image/lab08/nginx.png)

## Змінні середовища

Шаблон лежить у [`.env.example`](.env.example). Справжній `.env` додано в `.gitignore`.

| Змінна | Значення | Призначення |
|---|---|---|
| `SECRET_KEY` | випадковий рядок | підпис cookie сесії |
| `FLASK_DEBUG` | `0` або `1` | режим налагодження (у робочому режимі 0) |
| `DATABASE_PATH` | `/app/data/database.db` | шлях до файлу SQLite (папка з volume) |
| `WEB_PORT` | `5000` за замовчуванням | порт на комп'ютері |

## Збереження даних

Файл бази лежить у volume `sqlite_data`, тому дані переживають `docker compose down`, перезбирання образу й перезапуск. Їх видаляє лише `docker compose down -v`. Перевірка: надіслали відгук, виконали `docker compose down` і `docker compose up -d`, відгук залишився.

До перезапуску:

![Відгуки до перезапуску](lab-reports/image/lab08/persistence-before.png)

Після `docker compose down` і `docker compose up -d`:

![Відгуки після перезапуску](lab-reports/image/lab08/persistence-after.png)

## Резервні копії

Скрипт `scripts/db_tool.py` використовує вбудований механізм `sqlite3.backup()`, тому копія цілісна, навіть коли застосунок працює. Зберігаються останні 7 копій. Перед відновленням скрипт робить копію поточної бази (`before-restore-*.db`).

```bash
docker compose exec web python scripts/db_tool.py backup                  # створити копію
docker compose exec web python scripts/db_tool.py list                    # список копій
docker compose exec web python scripts/db_tool.py restore backups/database-РРРРММДД-ГГММСС.db   # відновити
docker cp flask_app:/app/data/backups ./backups                           # копії на комп'ютер
```

Відновлення після повної втрати даних (`docker compose down -v`): скопіюйте файл копії в контейнер як `restore.db` і відновіть його.

```bash
docker cp ./backups/database-РРРРММДД-ГГММСС.db flask_app:/app/data/restore.db
docker compose exec web python scripts/db_tool.py restore restore.db
```

![Backup і restore](lab-reports/image/lab08/backup-restore.png)

## Обґрунтування рішень

- **`python:3.13-slim`.** Значно менший за повний образ і сумісний з бібліотекою glibc, на відміну від Alpine, де інша бібліотека C (musl).
- **Багатоетапна збірка.** Кеш pip і тимчасові файли не потрапляють у фінальний образ.
- **Gunicorn замість вбудованого сервера Flask.** Вбудований сервер призначений лише для розробки. Прапорець `--preload` потрібен, щоб міграції в `init_db()` не запускали одночасно два воркери. Потоки (`--threads 4`) потрібні, щоб порожні з'єднання браузера не блокували воркер.
- **Користувач `app` замість root.** Контейнер без прав адміністратора безпечніший.
- **SQLite у named volume.** Файл бази не потрапляє в образ, а права на папку `/app/data` налаштовано під користувача `app`.
- **`/health` виконує `SELECT 1`.** Docker бачить не лише «процес живий», а й «база відповідає».
- **Healthcheck на Python.** У slim-образі немає `curl` і `wget`, а Python є завжди.
- **Один web-контейнер.** SQLite це файл з одним записувачем, тому масштабувати web на одну базу кількома репліками не можна. Для цього потрібна клієнт-серверна СУБД.
- **Окремі `compose.yaml` і `compose.dev.yaml`.** Робочий режим стабільний, режим розробки дає миттєві зміни коду.

## Архітектура

```mermaid
graph LR
    B[Браузер] -->|порт 80| N[nginx]
    B -->|порт 5000| W
    N -->|/static/| S[(static/ з диска)]
    N -->|проксі| W[web: Gunicorn + Flask]
    W --> V[(volume sqlite_data<br/>/app/data/database.db)]
    H[HEALTHCHECK] -->|GET /health| W
```

## Типові проблеми

| Симптом | Причина і рішення |
|---|---|
| `port is already allocated` на macOS | порт 5000 займає AirPlay Receiver: додайте `WEB_PORT=5001` у `.env` |
| `env file .env not found` | створіть `.env` з `.env.example` |
| `ModuleNotFoundError` у логах | пакета немає в `requirements.txt`: додайте його і виконайте `docker compose up -d --build` |
| Контейнер працює, а сторінка не відкривається | сервер слухає не `0.0.0.0` |
| `unable to open database file` або `readonly database` | права на `/app/data`: `docker compose exec -u root web chown -R app:app /app/data` |
| Сайт порожній після запуску | база нова: `docker compose exec web python seed_data.py` |
| Змін у коді не видно | образ містить копію коду: `docker compose up -d --build` або використовуйте `compose.dev.yaml` |
| `WORKER TIMEOUT` у логах Gunicorn | вимкнено потоки: у `CMD` має бути `--threads 4` |
| Дані зникли | було `docker compose down -v`: відновіть із копії `db_tool.py restore` |

## Висновки (ЛР8)

У цій роботі ми контейнеризували застосунок MOTOREX на Flask з базою SQLite. Максим підготував багатоетапний Dockerfile на `python:3.13-slim`, маршрут `/health` для перевірки стану і запуск через Gunicorn; фінальний образ займає 262 МБ. Вова налаштував `compose.yaml` з named volume, політикою перезапуску й healthcheck, а також окремий `compose.dev.yaml` для розробки та Nginx як reverse proxy. Діана написала скрипт резервних копій і перевірила, що дані переживають `docker compose down`, а після `down -v` відновлюються з копії на комп'ютері. Головний висновок: SQLite у контейнері потребує volume, інакше база зникає разом із контейнером. Найбільше часу забрали права доступу до папки `/app/data` і налаштування воркерів Gunicorn. ШІ-асистент допомагав зі структурою конфігурацій, а збірку, запуск і перевірку ми виконували самі.
