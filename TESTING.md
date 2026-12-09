# Тестування (ЛР7)

Проєкт MOTOREX. Команда: Хомич Максим, Жук Діана, Сієнко Володимир. Фреймворк: **pytest**, покриття: **pytest-cov**.

Усього: **61 unit-тестів** (282 запусків з параметрами), **30 integration-тестів** (61 запусків) та 32 раніше написані тести на `unittest` (ЛР4 і ЛР5), які pytest теж запускає.

## 1. Як запускати

Спочатку активуйте віртуальне середовище й встановіть залежності: `pip install -r requirements.txt` (pytest і pytest-cov вже в списку).

| Що зробити | Команда |
|---|---|
| Запустити всі тести | `pytest` |
| Докладний вивід (назва кожного тесту) | `pytest -v` |
| Лише unit-тести (швидко) | `pytest -m unit` |
| Лише integration-тести | `pytest -m integration` |
| Один файл | `pytest tests/test_validators.py` |
| Тести за ключовим словом у назві | `pytest -k feedback` |
| Покриття коду зі списком непокритих рядків | `pytest --cov=app --cov=models --cov=routes --cov-report=term-missing` |
| HTML-звіт покриття (відкрити htmlcov/index.html) | `pytest --cov=app --cov=models --cov=routes --cov-report=html` |
| Зупинитись на першій помилці | `pytest -x` |
| Старий запуск unittest (також працює) | `python -m unittest -v` |

На macOS замість `python` пишіть `python3`.

## 2. Структура

```
project/
├── pytest.ini                   # testpaths, pythonpath, маркери unit / integration
├── TESTING.md                   # цей файл
└── tests/
    ├── conftest.py              # fixtures: client, seeded_client, app (окрема тимчасова БД)
    ├── test_validators.py       # unit: валідатори
    ├── test_helpers.py          # unit: допоміжні функції
    ├── test_shop_logic.py       # unit: логіка магазину
    ├── test_integration_api.py  # integration: REST API через Flask test client
    ├── test_api.py              # unittest з ЛР5 (залишено, 18 тестів)
    └── test_app.py              # unittest з ЛР4 (залишено, 14 тестів)
```

## 3. Fixtures та ізольована база даних

- `client(tmp_path)`: для кожного тесту pytest створює нову порожню папку `tmp_path`. У ній створюється файл `test.sqlite`, шлях записується в `app.config['DATABASE']`, таблиці створює `models.init_db()`. Робоча `db.sqlite` не використовується взагалі.
- `seeded_client`: те саме, але база наповнена демо-даними через `seed_data.seed()` (9 авто, 1 замовлення, 1 відгук, 2 користувачі).
- `app`: сам Flask-застосунок для тестів, яким потрібен `app_context`.
- У `conftest.py` змінна середовища `DATABASE` задається **до** `import app`, бо `app.py` під час імпорту викликає `init_db()`. Інакше імпорт у тестах міг би створити чи змінити робочу базу.

## 4. Unit тести

Перевіряють окремі функції без БД, мережі й HTTP. Усі за схемою AAA (Arrange, Act, Assert), з параметризацією (`@pytest.mark.parametrize`) та граничними значеннями (порожні рядки, `None`, `0`, від'ємні й дуже великі числа, межі довжин).

### `tests/test_validators.py`: Валідатори (форма відгуку, API-відгуки, авто, замовлення, статус)

| Тест | Що перевіряє | Очікуваний результат | Запусків |
|---|---|---|---|
| `test_form_valid_data_has_no_errors` | Форма відгуку: коректні дані | [] (помилок немає) | 1 |
| `test_form_empty_fields_give_three_errors` | Форма відгуку: усі поля порожні | 3 помилки з правильними текстами | 1 |
| `test_form_name_boundaries` | Ім'я: порожнє, 1, 100 і 101 символ | помилка лише для порожнього та 101 символу | 4 |
| `test_form_invalid_email_is_rejected` | Email без @, без домену, з пробілом, подвійна @ тощо | одна помилка «коректний email» | 8 |
| `test_form_valid_email_is_accepted` | Мінімально допустимий email і email з + та піддоменом | [] (помилок немає) | 2 |
| `test_form_message_length_boundaries` | Повідомлення: 0, 4, 5, 6, 2000, 2001 символ | помилка для 0, 4 та 2001 | 6 |
| `test_api_feedback_returns_stripped_values` | API-валідатор відгуку обрізає пробіли | очищений словник | 1 |
| `test_api_feedback_invalid_payload_raises_400` | 12 некоректних тіл запиту (None, не рядок, 4 символи, 2001, невідоме поле...) | ApiError 400, у details названі саме потрібні поля | 12 |
| `test_api_feedback_boundary_lengths_are_valid` | Ім'я 1/100 та повідомлення 5/2000 символів | дані приймаються | 2 |
| `test_car_valid_data_is_returned_clean` | Авто: коректні дані з пробілами навколо марки | очищений словник | 1 |
| `test_car_year_boundaries` | Рік: 1950, 2100 (межі), 1949, 2101, 0, від'ємний, рядок, float, True, None | приймаються лише 1950, 2022 і 2100 | 11 |
| `test_car_price_boundaries` | Ціна: 0.01, дуже велике 10^12, 0, від'ємна, рядок, None, True, NaN, Infinity | приймаються лише числа > 0 | 12 |
| `test_car_brand_length_and_type` | Марка: 1, 100, 101 символ, порожня, пробіли, None, число | помилка для 101, порожніх і не-рядків | 7 |
| `test_car_value_outside_allowed_list_is_rejected` | Пальне, кузов, коробка поза списком допустимих (у т.ч. інший регістр) | ApiError 400 для потрібного поля | 5 |
| `test_car_missing_required_field_is_reported` | Відсутнє кожне з 7 обов'язкових полів по черзі | у details названо саме пропущене поле | 7 |
| `test_car_in_stock_must_be_real_boolean` | in_stock: true/false проти 1, 0, "true", None | приймаються лише справжні bool | 6 |
| `test_car_unknown_field_is_rejected` | Невідоме поле у тілі запиту | ApiError 400 | 1 |
| `test_car_partial_update_accepts_single_field` | PATCH з одним полем | {"price": 100.0} | 1 |
| `test_car_partial_update_with_empty_body_is_error` | PATCH з порожнім тілом | ApiError 400 (поле body) | 1 |
| `test_car_error_collects_all_problems_at_once` | Одразу три помилки в одному запиті | у details усі три поля | 1 |
| `test_order_valid_data_is_normalized` | Замовлення: email у нижній регістр, пробіли обрізано, кошик {1: 2} | очищені дані | 1 |
| `test_order_phone_boundaries` | Телефон: формати, 9/10/20/21 символ, порожній, текст, None | приймаються 10-20 символів з цифр і дозволених знаків | 11 |
| `test_order_quantity_boundaries` | Кількість: 1, 5 (межі), 0, 6, -1, 10^9, "1", None, True, 1.0 | приймаються лише цілі від 1 до 5 | 10 |
| `test_order_invalid_car_id_is_rejected` | car_id: 0, -1, рядок, None, True, 1.5 | ApiError 400 для items[0].car_id | 6 |
| `test_order_items_must_be_non_empty_list` | items: None, [], рядок, {}, 0 | ApiError 400 для items | 5 |
| `test_order_maximum_number_of_positions` | 20 позицій проти 21 | 20 приймається, 21 відхиляється | 2 |
| `test_order_same_car_twice_sums_quantities` | Те саме авто двічі: 2 + 3 | кошик {1: 5} (межа) | 1 |
| `test_order_same_car_over_limit_is_rejected` | Те саме авто двічі: 3 + 3 | ApiError 400 (сума 6 > 5) | 1 |
| `test_order_item_must_be_object` | Позиція замовлення не є об'єктом | ApiError 400 для items[0] | 1 |
| `test_order_comment_boundaries` | Коментар: None, "", 1000, 1001 символ, число | відхиляються 1001 і число | 5 |
| `test_order_empty_body_reports_all_required_fields` | Порожнє тіло замовлення | у details 4 обов'язкові поля | 1 |
| `test_status_known_values_pass` | 5 допустимих статусів замовлення | статус повертається без змін | 5 |
| `test_status_unknown_values_raise_400` | Невідомий, порожній, інший регістр, None, число | ApiError 400 для status | 5 |

### `tests/test_helpers.py`: Допоміжні функції (параметри запиту, пагінація, типи, ціна, дата)

| Тест | Що перевіряє | Очікуваний результат | Запусків |
|---|---|---|---|
| `test_parse_price` | Фільтр ціни: числа, "0", "1e3", дуже велике, від'ємні, "", None, текст, "1,5", "nan" | число або None (фільтр не застосовується) | 13 |
| `test_parse_int_arg_valid_values_and_default` | Параметр запиту: немає, порожній, межі 1 і 100 | число або значення за замовчуванням | 5 |
| `test_parse_int_arg_invalid_values_raise_400` | 0, 101, -3, "abc", "1.5", пробіл, "1e2" | ApiError 400 з назвою параметра | 7 |
| `test_parse_float_arg_valid` | Дробовий параметр: немає, порожній, "0", "12.5" | None або число | 4 |
| `test_parse_float_arg_invalid_raises_400` | -1, "abc", nan, inf, -inf | ApiError 400 | 5 |
| `test_parse_bool_arg_valid` | true/TRUE/1, false/False/0, немає, порожній | True, False або None | 8 |
| `test_parse_bool_arg_invalid_raises_400` | "yes", "no", "2", "tru" | ApiError 400 | 4 |
| `test_parse_choice_arg_accepts_allowed_or_empty` | Сортування: немає, порожнє, допустиме значення | рядок як є | 4 |
| `test_parse_choice_arg_rejects_unknown_value` | Невідоме значення, інший регістр, спроба SQL-ін'єкції | ApiError 400 | 3 |
| `test_parse_pagination_defaults_and_limits` | page/per_page: за замовчуванням, межі 1 і 50 | кортеж (page, per_page) | 4 |
| `test_parse_pagination_out_of_range_raises_400` | per_page 51 і 0, page 0 і 1000001 | ApiError 400 | 4 |
| `test_paginate` | Нарізання списку: 25, 20, 0, 3, 1 елемент; сторінка за межами | правильна довжина сторінки та кількість сторінок | 7 |
| `test_paginate_returns_the_right_slice` | Друга сторінка по 3 елементи | [3, 4, 5] | 1 |
| `test_is_int_rejects_bool_and_non_integers` | Цілі числа проти True/False, 1.0, рядка, None, списку | True лише для справжніх int | 10 |
| `test_is_number_rejects_bool_nan_inf_and_strings` | Числа проти True, NaN, Infinity, рядка, None | True лише для скінченних чисел | 9 |
| `test_problem_builds_detail_item` | Елемент списку details | {"field", "message"} | 1 |
| `test_api_error_keeps_status_message_and_defaults_details` | Клас ApiError | status_code, message, details = [] | 1 |
| `test_money_formats_price_with_spaces` | Формат ціни: 0, 999, 1000, 32500, дробове, 10^9 | "$32 500" та подібні | 6 |
| `test_money_none_is_not_supported` | Ціна None | TypeError (фіксуємо поточну поведінку) | 1 |
| `test_today_returns_iso_date_of_today` | models.today() | рядок РРРР-ММ-ДД = сьогодні | 1 |
| `test_now_has_sortable_format` | models.now() | рядок РРРР-ММ-ДД ГГ:ХХ:СС | 1 |

### `tests/test_shop_logic.py`: Логіка магазину (кількість у кошику, оформлення замовлення, безпечний redirect)

| Тест | Що перевіряє | Очікуваний результат | Запусків |
|---|---|---|---|
| `test_clamp_quantity` | Кількість у кошику: рядки, 0, від'ємні, 5, 6, 10^12, "abc", "", None, "2.5" | ціле число від 0 до 5; для сміття 1 | 15 |
| `test_clamp_quantity_respects_custom_maximum` | Власний максимум 3 | 3 | 1 |
| `test_checkout_valid_form_has_no_errors` | Оформлення замовлення: коректна форма | [] | 1 |
| `test_checkout_empty_cart_is_an_error` | Порожній кошик | ["Кошик порожній."] | 1 |
| `test_checkout_everything_wrong_gives_four_errors` | Усе некоректно | 4 помилки | 1 |
| `test_checkout_phone_boundaries` | Телефон 9/10/20/21 символ, порожній, текст | помилка лише поза діапазоном 10-20 | 8 |
| `test_is_safe_redirect` | Адреси переходу: внутрішні, зовнішні, //, javascript:, зворотний слеш, None | True лише для внутрішніх адрес | 12 |

## 5. Integration тести

Надсилають запити до застосунку через `app.test_client()` і перевіряють весь ланцюжок: маршрут, валідацію, SQLite і JSON-відповідь. Є позитивні (`200`, `201`, `204`) та негативні (`400`, `404`, `405`, `409`) сценарії. Файл: `tests/test_integration_api.py`.

| Тест | Запит і дія | Очікуваний результат | Запусків |
|---|---|---|---|
| `test_feedback_list_is_empty_on_fresh_database` | GET /api/v1/feedback (порожня БД) | 200, [] | 1 |
| `test_feedback_create_returns_201_and_location` | POST /api/v1/feedback (коректні дані) | 201, заголовок Location, is_processed = false | 1 |
| `test_feedback_create_then_list_and_get` | POST, потім GET списку й GET за id | 200, 200; у списку 1 запис | 1 |
| `test_feedback_invalid_payload_returns_400_with_details` | POST /api/v1/feedback з 6 різними некоректними тілами | 400 + JSON-помилка з details; запис не збережено | 6 |
| `test_feedback_non_json_body_returns_400` | POST з тілом text/plain | 400, JSON-помилка | 1 |
| `test_feedback_unknown_id_returns_404` | GET /api/v1/feedback/999 | 404, JSON-помилка | 1 |
| `test_database_is_isolated_between_tests` | Той самий тест двічі: POST і GET списку | щоразу рівно 1 запис (БД не спільна) | 2 |
| `test_tests_never_use_the_working_database` | Шлях до БД у конфігурації | файл у tmp_path, не db.sqlite | 1 |
| `test_cars_list_is_empty_on_fresh_database` | GET /api/v1/cars (порожня БД) | 200, [] | 1 |
| `test_car_full_lifecycle_post_get_patch_delete` | POST, GET, PATCH, DELETE, GET авто | 201 + Location, 200, 200, 204, 404 | 1 |
| `test_car_year_boundary_values_are_accepted` | POST авто з роком 1950 та 2100 | 201 | 2 |
| `test_car_invalid_payload_returns_400_and_saves_nothing` | POST авто з 8 некоректними тілами (ціна 0, рік 1949/2101, невідоме поле...) | 400; список авто лишається порожнім | 8 |
| `test_car_patch_with_empty_body_returns_400` | PATCH /api/v1/cars/1 з {} | 400 | 1 |
| `test_unknown_car_returns_404` | GET /api/v1/cars/9999 | 404, JSON-помилка | 1 |
| `test_order_total_is_price_times_quantity` | POST /api/v1/orders з кількістю 1, 2, 5 | 201, статус «Нове», total_price = ціна × кількість | 3 |
| `test_order_with_invalid_quantity_returns_400` | POST /api/v1/orders з кількістю 0, 6, -1 | 400 | 3 |
| `test_order_for_unknown_car_returns_400` | POST /api/v1/orders з car_id = 9999 | 400 | 1 |
| `test_order_for_out_of_stock_car_returns_409` | PATCH авто in_stock = false, потім POST замовлення | 200, потім 409 | 1 |
| `test_car_that_is_in_an_order_cannot_be_deleted` | DELETE авто, яке є в замовленні | 409 (ON DELETE RESTRICT) | 1 |
| `test_order_status_can_be_changed_to_a_valid_value` | PATCH /api/v1/orders/{id}/status = «Виконане» | 200, статус змінено | 1 |
| `test_order_status_errors` | PATCH статусу: невідомий статус; неіснуюче замовлення | 400; 404 | 2 |
| `test_v2_pagination_metadata` | GET /api/v2/cars з 6 комбінаціями page/per_page | 200; правильні total, pages і кількість елементів | 6 |
| `test_v2_search_by_brand_finds_two_toyotas` | GET /api/v2/cars?q=toyota&sort=price_desc | 200; 2 авто, відсортовані за спаданням ціни | 1 |
| `test_v2_search_without_matches_returns_empty_page_not_404` | GET /api/v2/cars?q=zzzzzz | 200, total = 0, items = [] | 1 |
| `test_v2_bad_query_parameters_return_400` | GET /api/v2/cars з 8 некоректними параметрами | 400 | 8 |
| `test_unknown_api_path_returns_json_404` | GET /api/v1/nothing | 404, JSON | 1 |
| `test_wrong_http_method_returns_json_405` | DELETE /api/v1/orders/1 | 405, JSON | 1 |
| `test_unknown_site_page_returns_html_404` | GET /no-such-page | 404, HTML | 1 |
| `test_contact_form_saves_feedback_that_api_returns` | POST /contact (форма сайту), потім GET /api/v1/feedback | 302; відгук видно через API | 1 |
| `test_contact_form_with_invalid_data_saves_nothing` | POST /contact з порожніми полями | 400; БД порожня | 1 |

## 6. Раніше написані тести (unittest)

Файли `tests/test_app.py` (14 тестів: сторінки, відгуки, пошук, SQL-ін'єкція, кошик, ролі, паролі) і `tests/test_api.py` (18 тестів: API v1, v2, помилки, Swagger) залишено без змін. Вони вже використовують тимчасову БД, а pytest уміє запускати `unittest.TestCase`, тому конфліктів немає.

## 7. Результати запуску

Скріншот `pytest -v`:

![pytest -v](lab-reports/image/lab07/pytest-v.png)

Скріншот звіту покриття (`--cov-report=term-missing`):

![coverage](lab-reports/image/lab07/coverage.png)

| Файл | Рядки (Stmts) | Пропущено (Miss) | Покриття (Cover) |
|---|---:|---:|---:|
| `app.py` | 74 | 11 | 85% |
| `models.py` | 222 | 36 | 84% |
| `routes/__init__.py` | 7 | 0 | 100% |
| `routes/admin.py` | 155 | 89 | 43% |
| `routes/api_common.py` | 234 | 9 | 96% |
| `routes/api_v1.py` | 100 | 5 | 95% |
| `routes/api_v2.py` | 59 | 11 | 81% |
| `routes/auth.py` | 78 | 12 | 85% |
| `routes/feedback.py` | 34 | 1 | 97% |
| `routes/shop.py` | 101 | 21 | 79% |
| `routes/test_drive.py` | 35 | 7 | 80% |
| **TOTAL** | **1213** | **206** | **83%** |

Високе покриття не гарантує відсутності помилок: воно лише показує, що рядки виконувались, а не що результат правильний. Тест без `assert` дає покриття, але нічого не перевіряє.

## 8. Що ми знайшли під час тестування

- **Open redirect через зворотний слеш у `routes/shop.py`:** під час винесення перевірки `next_url` у чисту функцію `is_safe_redirect()` виявилося, що попередня умова пропускала адреси на кшталт `/\evil.com`, які частина браузерів трактує як зовнішнє перенаправлення. Додали перевірку `'\\' not in url` і покрили це unit-тестом.
- **Побічний ефект імпорту `app.py`:** при імпорті `app.py` одразу викликає `init_db()` для робочої `db.sqlite`. Щоб тести не зачіпали основну базу, у `tests/conftest.py` змінна `DATABASE` задається до імпорту `app`.
- **Конфлікт назви `routes/test_drive.py`:** префікс `test_` змушував `pytest` шукати тести в модулі маршрутів. Обмежили пошук через `testpaths = tests` у `pytest.ini`.
- **Низьке покриття `routes/admin.py` (43%):** звіт `pytest-cov` показав, що найбільше непокритих рядків лишилося в HTML-маршрутах адмінки, тоді як логіка API та валідаторів покрита на 81–97%.

## 9. Висновки

У ході лабораторної роботи ми налаштували автоматизоване тестування вебзастосунку MOTOREX на базі `pytest` та `pytest-cov`, зберігши наявні `unittest`-тести з попередніх робіт. Ми розділили перевірки на ізольовані unit-тести чистих функцій (валідатори, хелпери, логіка кошика) та integration-тести REST API з тимчасовою базою даних через фікстуру `client(tmp_path)`. Загалом проєкт має 375 пройдених тестових запусків і 82% покриття коду (95–97% у ключових модулях API та відгуків). Написання тестів допомогло винести бізнес-логіку з маршрутів `shop.py` і закрити потенційну проблему зі зворотним слешем у редиректі. ШІ-асистент допоміг зі структурою тестового набору та оформленням документації, а запуск, виправлення коду та перевірку результатів команда виконала самостійно.