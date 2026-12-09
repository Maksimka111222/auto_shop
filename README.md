# MOTOREX: вебзастосунок автомагазину

Навчальний проєкт групи ІПЗ-22: онлайн-автосалон на Flask і SQLite з сайтом, адмін-панеллю, REST API, автотестами та Docker-контейнером. Фінальна версія **v1.0.0** (лабораторна робота №9).

**Команда:** Хомич Максим Віталійович, Жук Діана Валеріївна, Сієнко Володимир Павлович.

| | |
|---|---|
| Репозиторій | https://github.com/Maksimka111222/auto_shop |
| Робочий сайт | https://motorexauto.pythonanywhere.com *(замініть на своє посилання)* |
| Swagger UI | `/apidocs/` на робочому сайті |
| Реліз | https://github.com/Maksimka111222/auto_shop/releases/tag/v1.0.0 |

## Про проєкт

**Проблема.** Купівля автомобіля починається з пошуку: покупцю потрібно швидко відфільтрувати каталог за маркою, кузовом, пальним і ціною, порівняти варіанти й залишити заявку, а власнику автосалону потрібно бачити замовлення, відгуки та продажі в одному місці.

**Рішення.** MOTOREX дає покупцям каталог з пошуком, фільтрами, сортуванням і пагінацією, кошик із замовленням, запис на тест-драйв і особистий кабінет. Менеджеру: адмін-панель з аналітикою продажів, керуванням авто, замовленнями, заявками та користувачами, а також експорт даних у CSV і JSON. Ті самі дані віддає REST API.

## Технології та обґрунтування

| Технологія | Навіщо саме вона |
|---|---|
| Python 3.13, Flask 3 | простий фреймворк з Blueprint-ами: весь код читається за один вечір, зручно для навчального проєкту |
| SQLite (`sqlite3`) | база в одному файлі, не потрібен окремий сервер; параметризовані запити, транзакції, зовнішні ключі |
| Jinja2 + Tailwind CSS 4 (CDN) | шаблони на сервері й адаптивна верстка без збірки фронтенду |
| JavaScript (без фреймворків) | тости, індикатори завантаження, мобільне меню, `fetch()` на сторінці API-демо |
| flasgger | Swagger UI з YAML-докстрінгів прямо в коді |
| pytest, pytest-cov, unittest | автотести: unit, integration та покриття |
| Gunicorn | промисловий WSGI-сервер замість вбудованого сервера Flask |
| Docker, Docker Compose, Nginx | однаковий запуск на будь-якому комп'ютері, volume для бази, reverse proxy |
| PythonAnywhere / Render | безкоштовний публічний хостинг (див. розділ «Розгортання») |

## Архітектура

```mermaid
graph TB
    U[Користувач] --> B[Браузер<br/>HTML, Tailwind CSS, JavaScript]
    B -->|HTTP| N[Nginx<br/>опційно, порт 80]
    N --> G
    B -->|HTTP, JSON| G[Gunicorn]
    G --> F[Flask<br/>сайт + REST API v1, v2]
    F --> M[models.py<br/>параметризовані SQL-запити]
    F --> X[analytics.py і routes/export.py<br/>статистика та експорт]
    M --> D[(SQLite<br/>database.db у volume)]
    H[Docker HEALTHCHECK<br/>і Render] -->|GET /health| F
```

Запит проходить такий шлях: браузер, Gunicorn, маршрут Flask (Blueprint), функція в `models.py`, SQLite, відповідь у вигляді HTML-сторінки або JSON. `/health` робить `SELECT 1` до бази й показує, що застосунок справді готовий.

```text
app.py                  створення застосунку, конфігурація зі змінних середовища, обробники помилок, /health
models.py               SQL-схема, індекси, CRUD, пошук і пагінація
analytics.py            статистика для адмін-панелі
routes/                 shop, admin, export, auth, feedback, test_drive, api_v1, api_v2, api_common
templates/, static/     шаблони Jinja2 і картинки
seed_data.py            демонстраційні дані
wsgi.py                 точка входу для PythonAnywhere
Dockerfile, compose.yaml, compose.dev.yaml, nginx.conf, render.yaml
tests/                  unit та integration тести (pytest) + тести unittest
scripts/                db_tool.py (резервні копії), check_indexes.py (плани запитів)
```

## Структура бази даних

```mermaid
erDiagram
    USERS ||--o{ ORDERS : "робить"
    USERS ||--o{ TEST_DRIVES : "записується"
    ORDERS ||--|{ ORDER_ITEMS : "містить"
    CARS ||--o{ ORDER_ITEMS : "входить до"
    CARS ||--o{ TEST_DRIVES : "для авто"
    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role "client або admin"
        string created_at
    }
    CARS {
        int id PK
        string brand
        string name
        string body_type
        string fuel
        string transmission
        int year
        real price
        string image
        string description
        int in_stock "0 або 1"
    }
    ORDERS {
        int id PK
        int user_id FK "може бути NULL"
        string customer_name
        string email
        string phone
        string comment
        real total_price
        string status
        string created_at
    }
    ORDER_ITEMS {
        int id PK
        int order_id FK
        int car_id FK
        int quantity
        real unit_price "ціна на момент замовлення"
    }
    TEST_DRIVES {
        int id PK
        int car_id FK
        int user_id FK "може бути NULL"
        string customer_name
        string phone
        string email
        string preferred_date
        string status
        string created_at
    }
    FEEDBACK {
        int id PK
        string name
        string email
        string message
        int is_processed "0 або 1"
        string created_at
    }
```

Правила цілісності: видалення замовлення каскадно видаляє його позиції (`ON DELETE CASCADE`), авто з замовлення видалити не можна (`ON DELETE RESTRICT`), після видалення користувача його замовлення лишаються (`SET NULL`). Паролі зберігаються лише як хеші.

## Функціонал

**Для покупців:** каталог із пошуком (марка, модель, опис), фільтрами (марка, кузов, пальне, коробка, ціна) і сортуванням; кошик із обмеженням кількості; оформлення замовлення з перевіркою даних; запис на тест-драйв; реєстрація, вхід і особистий кабінет з історією замовлень; форма зворотного зв'язку.

**Для адміністратора:** огляд з аналітикою; керування авто (додавання, редагування, видалення), замовленнями та їх статусами, заявками на тест-драйв, відгуками та ролями користувачів; експорт даних.

**REST API:** `/api/v1` (повний CRUD), `/api/v2` (пошук, фільтри, сортування, пагінація, `links.self`), документація Swagger.

## Нові функції (ЛР9)

| № | Функція | Що саме зроблено |
|---|---|---|
| 1 | Експорт даних | адмін завантажує автомобілі та замовлення у CSV (для Excel: роздільник `;`, BOM для кирилиці, захист від CSV-ін'єкцій) і JSON (замовлення з позиціями) |
| 2 | Аналітика в адмін-панелі | виручка, кількість замовлень, середній чек, авто в наявності, топ марок і моделей за продажами, замовлення за статусами, каталог за кузовом, лічильники «потребують уваги» |
| 3 | Пагінація каталогу | 6 авто на сторінці, посилання «Назад», «Далі» і номери з пропусками; фільтри й сортування зберігаються; некоректні номери сторінок не ламають каталог |
| 4 | Оптимізація бази й запитів | 12 індексів SQLite, підрахунок і вибірка однією сторінкою замість усього каталогу, `loading="lazy"` для фото, кеш статичних файлів у браузері на 7 днів |
| 5 | Тости й індикатори | повідомлення зникають самі (помилки показуються довше), кнопка закриття, функція `showToast()`; на кнопках форм після натискання з'являється спінер |
| 6 | Наявність авто та безпека | авто без наявності не додається в кошик і не потрапляє в замовлення; заголовки безпеки, захищена cookie сесії, сторінки помилок без технічних подробиць |

## API: основні endpoints

### v1 (`/api/v1`)

| Метод | URI | Опис | Коди |
|---|---|---|---|
| GET | `/api/v1/cars` | список авто | 200 |
| GET | `/api/v1/cars/<id>` | одне авто | 200, 404 |
| POST | `/api/v1/cars` | створити авто | 201, 400 |
| PUT, PATCH | `/api/v1/cars/<id>` | замінити або частково оновити | 200, 400, 404 |
| DELETE | `/api/v1/cars/<id>` | видалити авто | 204, 404, 409 |
| GET, POST | `/api/v1/orders` | замовлення: список і створення | 200, 201, 400, 409 |
| GET | `/api/v1/orders/<id>` | одне замовлення | 200, 404 |
| PATCH | `/api/v1/orders/<id>/status` | змінити статус | 200, 400, 404 |
| GET, POST | `/api/v1/feedback` | відгуки: список і створення | 200, 201, 400 |

### v2 (`/api/v2`)

| Метод | URI | Опис |
|---|---|---|
| GET | `/api/v2/cars` | пошук `q`, фільтри, `sort`, пагінація (`page`, `per_page`) |
| GET | `/api/v2/cars/<id>`, `/api/v2/orders`, `/api/v2/orders/<id>`, `/api/v2/feedback` | читання з пагінацією та `links.self` |

### Службові адреси

| URI | Опис |
|---|---|
| `GET /health` | стан застосунку й бази (200 або 503) |
| `GET /admin/export/<cars або orders>/<csv або json>` | експорт, лише для адміністратора |
| `GET /apidocs/` | Swagger UI |

Усі помилки під `/api/` повертаються у форматі JSON, а на сайті відображаються сторінкою без технічних подробиць.

## Виправлені помилки та покращення

| Проблема | Що зробили |
|---|---|
| Сайт дозволяв додати в кошик і замовити авто, яких немає в наявності (API це забороняв) | перевірка в кошику та під час оформлення, позначка «Немає в наявності» на картці |
| У пошуку символи `%` і `_` працювали як шаблони (запит «%» повертав усе) | екранування у `LIKE ... ESCAPE` |
| Сторінка 500 і не оброблені винятки показували стандартну сторінку сервера | власна сторінка без подробиць; подробиці лише в логах; налагоджувач тільки при `FLASK_DEBUG=1` |
| Скрипт демо-даних друкував пароль адміністратора в логи | пароль не друкується, його можна задати змінною `ADMIN_PASSWORD` |
| Зайвий імпорт `xml.parsers.expat.errors` у `routes/shop.py` перекривав локальну змінну | прибрано |
| Браузер щоразу отримував 404 на `/favicon.ico` | вбудована іконка |
| Gunicorn скаржився на `WORKER TIMEOUT` через порожні з'єднання браузера (ЛР8) | `--threads 4` |
| База без індексів, увесь каталог завантажувався на кожну сторінку | індекси та пагінація на рівні SQL |
| `seed_data.py` імпортував `app`, а `app.py` потребував `seed_data` (циклічний імпорт у хмарі) | імпорт `app` лише у блоці `__main__` |

**Відомі обмеження.** Запис через API не захищено автентифікацією. Ціна `0.001` проходить перевірку «більше 0», але округлюється до `0.0`. Пагінація працює для сайту; API v2 має власну пагінацію в пам'яті. SQLite не підходить для кількох копій застосунку на одній базі.

## Технічні виклики

- **SQLite у контейнері й хмарі.** Файл бази має жити в volume, інакше він зникає разом із контейнером. На Render файлова система тимчасова, тому додано `AUTO_SEED=1`: при порожній базі застосунок сам додає демо-дані.
- **Запуск через Gunicorn.** Блок `if __name__ == '__main__'` не виконується, тож `init_db()` перенесено на рівень модуля; `--preload` не дозволяє двом воркерам одночасно виконувати міграції.
- **Права доступу.** Контейнер працює не від root, а папка `/app/data` має належати користувачу `app`; файл, скопійований через `docker cp`, належить root, тому відновлення бази йде через `/app/data/restore.db`.
- **Тести та робоча база.** Змінна `DATABASE_PATH` у `conftest.py` задається до `import app`, інакше імпорт торкнувся б справжньої бази.
- **Порт 5000 на macOS** займає AirPlay Receiver: змінна `WEB_PORT`.

## Тестування і оптимізація

```bash
pip install -r requirements-dev.txt
pytest                                                    # усі тести
pytest -m unit                                            # швидкі unit-тести
pytest -m integration                                     # запити до API й сайту з тимчасовою БД
pytest --cov=app --cov=models --cov=routes --cov-report=term-missing
python scripts/check_indexes.py                           # плани запитів: чи працюють індекси
```

Кожен integration-тест працює зі своєю тимчасовою базою SQLite. Для ЛР9 додано `tests/test_lab9.py`: пагінація, експорт і доступ, аналітика, індекси, наявність авто, заголовки безпеки та сторінка 404. Детальна таблиця тестів і покриття: [TESTING.md](TESTING.md).

## Запуск

### Локально

```bash
git clone https://github.com/Maksimka111222/auto_shop.git
cd auto_shop
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed_data.py                    # демо-дані: 9 авто, 2 користувачі, замовлення, відгук
FLASK_DEBUG=1 python app.py            # Windows PowerShell: $env:FLASK_DEBUG=1; python app.py
```

Сайт: http://127.0.0.1:5000. Демо-акаунти: `admin@motorex.ua` / `admin123`, `client@motorex.ua` / `client123`.

### Docker

```bash
cp .env.example .env                   # Windows PowerShell: Copy-Item .env.example .env
# у .env вкажіть свій SECRET_KEY
docker compose up -d --build
docker compose exec web python seed_data.py
```

Сайт: http://localhost:5000. З Nginx на порту 80: `docker compose --profile nginx up -d`. Режим розробки: `docker compose -f compose.dev.yaml up --build`. Резервні копії: `docker compose exec web python scripts/db_tool.py backup`. Докладніше про образ, volume і проблеми: розділ «Контейнеризація (Docker)» нижче.

### PythonAnywhere (використано для публічного сайту)

1. Bash-консоль: `git clone https://github.com/Maksimka111222/auto_shop.git`, потім `mkvirtualenv motorex --python=/usr/bin/python3.13` і `pip install -r requirements.txt`.
2. У репозиторії створіть `.env` з `SECRET_KEY`, `ADMIN_PASSWORD`, `COOKIE_SECURE=1`.
3. Вкладка Web: Add a new web app, Manual configuration, версія Python як у virtualenv; у розділі Virtualenv вкажіть `/home/<імя>/.virtualenvs/motorex`.
4. У WSGI-файлі залиште лише: `import sys`, `sys.path.insert(0, '/home/<імя>/auto_shop')`, `from wsgi import application`.
5. Натисніть Reload. База створюється й заповнюється демо-даними при першому запуску.

### Render (альтернатива)

Створіть Blueprint із репозиторію (файл `render.yaml`), у змінній `ADMIN_PASSWORD` вкажіть пароль. Render збере `Dockerfile`, задасть `PORT` і перевірятиме `/health`. На безкоштовному плані сервіс засинає після 15 хвилин без запитів, а база очищується при кожному перезапуску, тому демо-дані додаються автоматично.

## Змінні середовища

| Змінна | Призначення |
|---|---|
| `SECRET_KEY` | підпис cookie сесії (обов'язково для публічного сайту) |
| `FLASK_DEBUG` | `0` у робочому режимі, `1` лише для розробки |
| `DATABASE_PATH` | шлях до файлу SQLite (Docker: `/app/data/database.db`) |
| `ADMIN_PASSWORD` | пароль демо-адміністратора при створенні бази |
| `AUTO_SEED` | `1` додає демо-дані при порожній базі |
| `COOKIE_SECURE` | `1` для сайту по HTTPS |
| `WEB_PORT` | порт на комп'ютері для Docker |

## Контейнеризація (Docker)

| Параметр | Значення |
|---|---|
| Базовий образ | `python:3.13-slim`, багатоетапна збірка: пакети ставляться у `/opt/venv` на першому етапі, у фінальний образ копіюється лише це середовище |
| Розмір образу | 262 МБ на диску (стиснений 57,7 МБ) |
| Користувач | `app` (uid 1000), не root |
| Запуск | Gunicorn: 2 воркери по 4 потоки, `--preload`, порт зі змінної `PORT` (за замовчуванням 5000) |
| HEALTHCHECK | Python `urllib.request` на `/health` (у slim-образі немає `curl`) |
| Кешування шарів | `requirements.txt` копіюється й ставиться окремо від коду |

| Сервіс або ресурс | Призначення |
|---|---|
| `web` | застосунок: `env_file: .env`, `restart: unless-stopped`, healthcheck, ротація логів (10 МБ, 3 файли) |
| `nginx` (профіль `nginx`) | reverse proxy на порту 80, віддає `/static/` напряму |
| volume `sqlite_data` | файл `database.db` і папка `backups/`: дані переживають `docker compose down` (їх видаляє лише `down -v`) |

Режим розробки (`compose.dev.yaml`): код підключено з диска, `FLASK_DEBUG=1`, окремий volume `sqlite_data_dev`.

**Резервні копії.** `scripts/db_tool.py` використовує вбудований `sqlite3.backup()`, тому копія цілісна навіть під час роботи застосунку; зберігаються останні 7 копій, а перед відновленням поточна база зберігається як `before-restore-*.db`.

```bash
docker compose exec web python scripts/db_tool.py backup
docker compose exec web python scripts/db_tool.py restore backups/database-РРРРММДД-ГГММСС.db
docker cp flask_app:/app/data/backups ./backups              # копії на комп'ютер
```

![Контейнер healthy](lab-reports/image/lab08/compose-ps-healthy.png)

![Сайт через Nginx](lab-reports/image/lab08/nginx.png)

| Проблема | Рішення |
|---|---|
| `port is already allocated` (macOS, AirPlay Receiver) | `WEB_PORT=5001` у `.env` |
| `env file .env not found` | створіть `.env` з `.env.example` |
| `unable to open database file` | `docker compose exec -u root web chown -R app:app /app/data` |
| Каталог порожній | `docker compose exec web python seed_data.py` |
| `WORKER TIMEOUT` | у `CMD` Dockerfile має бути `--threads 4` |

## Скріншоти

![Адмін-панель з аналітикою](lab-reports/image/lab09/dashboard.png)
![Каталог із пагінацією](lab-reports/image/lab09/shop-pagination.png)
![Тост-повідомлення](lab-reports/image/lab09/toast.png)
![Експорт у CSV](lab-reports/image/lab09/export.png)
![Сайт у хмарі](lab-reports/image/lab09/deployed.png)

## Висновки та рефлексія

У фінальній роботі ми довели застосунок до стану, придатного для публічного розгортання: додали шість нових функцій (експорт, аналітика, пагінація, індекси та оптимізація, тости та індикатори завантаження, перевірка наявності з безпекою), виправили знайдені помилки, підготували запуск через Gunicorn, Docker, PythonAnywhere і Render та описали все в документації. Найбільше нового ми дізналися про особливості SQLite у хмарі (тимчасова файлова система, права доступу, одночасний запуск міграцій) і про те, як тести допомагають змінювати код без страху щось зламати. Якби проєкт розвивався далі, ми б перенесли базу в PostgreSQL, додали автентифікацію для запису через API та обмеження кількості запитів. ШІ-асистент допомагав зі структурою коду та документації, а реалізацію, запуск, тестування та розгортання ми виконували й перевіряли самі.
