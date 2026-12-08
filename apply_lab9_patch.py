"""Застосовує зміни ЛР9 до models.py, routes/shop.py, routes/admin.py і seed_data.py.

Запуск з кореня репозиторію (де лежить app.py):
    python apply_lab9_patch.py

Скрипт нічого не пошкодить: якщо якийсь фрагмент не знайдено (файл уже змінений вручну),
він виведе помилку і НЕ запише жодного файлу. Повторний запуск безпечний: готові зміни пропускаються.
Після запуску перегляньте зміни командою  git diff.
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

# ======================================================== фрагменти коду

MODELS_INDEXES = r'''# Індекси (ЛР9): прискорюють фільтри каталогу, сортування, JOIN-и та підрахунки в адмінці.
# Створюються в init_db() ПІСЛЯ міграцій, бо деякі з них використовують додані колонки.
# Підрядковий пошук LIKE '%текст%' індекс не прискорює, зате фільтри за маркою, кузовом,
# пальним, ціною та зв'язки між таблицями працюють через індекси.
INDEXES = [
    'CREATE INDEX IF NOT EXISTS idx_cars_brand_name ON cars (brand, name)',
    'CREATE INDEX IF NOT EXISTS idx_cars_body_type ON cars (body_type)',
    'CREATE INDEX IF NOT EXISTS idx_cars_fuel ON cars (fuel)',
    'CREATE INDEX IF NOT EXISTS idx_cars_price ON cars (price)',
    'CREATE INDEX IF NOT EXISTS idx_cars_year ON cars (year DESC, id DESC)',
    'CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items (order_id)',
    'CREATE INDEX IF NOT EXISTS idx_order_items_car ON order_items (car_id)',
    'CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status)',
    'CREATE INDEX IF NOT EXISTS idx_orders_user ON orders (user_id)',
    'CREATE INDEX IF NOT EXISTS idx_test_drives_car ON test_drives (car_id)',
    'CREATE INDEX IF NOT EXISTS idx_test_drives_user ON test_drives (user_id)',
    'CREATE INDEX IF NOT EXISTS idx_feedback_processed ON feedback (is_processed, id DESC)',
]


'''

MODELS_INIT_OLD = r'''            db.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
    db.commit()
'''

MODELS_INIT_NEW = r'''            db.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
    for statement in INDEXES:
        db.execute(statement)
    db.commit()
'''

MODELS_SEARCH = r'''def _escape_like(text):
    """Екранує % і _ у пошуковому рядку: інакше запит «%» знаходив би всі авто."""
    return text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


def _car_filters(q, brand, body_type, fuel, transmission, price_min, price_max):
    """Збирає WHERE-частину для пошуку авто. Повертає (текст умови, список параметрів).

    Умова містить лише знаки `?`, самі значення фільтрів ідуть окремим списком (без SQL-ін'єкцій).
    """
    conditions = []
    params = []

    if q:
        # Шукаємо і в марці, і в моделі, і в описі
        pattern = f'%{_escape_like(q)}%'
        conditions.append("(brand || ' ' || name LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')")
        params += [pattern, pattern]
    if brand:
        conditions.append('brand = ?')
        params.append(brand)
    if body_type:
        conditions.append('body_type = ?')
        params.append(body_type)
    if fuel:
        conditions.append('fuel = ?')
        params.append(fuel)
    if transmission:
        conditions.append('transmission = ?')
        params.append(transmission)
    if price_min is not None:
        conditions.append('price >= ?')
        params.append(price_min)
    if price_max is not None:
        conditions.append('price <= ?')
        params.append(price_max)

    where = (' WHERE ' + ' AND '.join(conditions)) if conditions else ''
    return where, params


def search_cars(q='', brand='', body_type='', fuel='', transmission='',
                price_min=None, price_max=None, sort='new', limit=None, offset=0):
    """Пошук і фільтрація авто (Рівень 3). Для пагінації (ЛР9) передайте limit і offset."""
    where, params = _car_filters(q, brand, body_type, fuel, transmission, price_min, price_max)
    sql = 'SELECT * FROM cars' + where
    # Сортування: у SQL потрапляє лише рядок із білого списку SORT_OPTIONS
    sql += ' ORDER BY ' + SORT_OPTIONS.get(sort, SORT_OPTIONS['new'])[1]
    if limit is not None:
        sql += ' LIMIT ? OFFSET ?'
        params += [int(limit), int(offset)]
    return get_db().execute(sql, params).fetchall()


def count_cars(q='', brand='', body_type='', fuel='', transmission='',
               price_min=None, price_max=None):
    """Скільки авто підходить під фільтри (для лічильника й кількості сторінок)."""
    where, params = _car_filters(q, brand, body_type, fuel, transmission, price_min, price_max)
    return get_db().execute('SELECT COUNT(*) FROM cars' + where, params).fetchone()[0]


'''

SHOP_IMPORT_OLD = r'''import re
from xml.parsers.expat import errors
'''

SHOP_IMPORT_NEW = r'''import math
import re
'''

SHOP_ROUTE = r'''PER_PAGE = 6  # авто на одній сторінці каталогу


def parse_page(value):
    """'3' -> 3; порожнє, нечислове або менше за 1 значення -> 1."""
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 1


def page_window(page, pages, radius=2):
    """Номери сторінок для навігації: перша, остання та сусідні з поточною; None означає «…»."""
    numbers = [n for n in range(1, pages + 1) if n in (1, pages) or abs(n - page) <= radius]
    result = []
    for number in numbers:
        if result and number - result[-1] > 1:
            result.append(None)
        result.append(number)
    return result


@shop_bp.route('/shop')
def shop():
    # Параметри фільтрів приходять з адресного рядка: /shop?q=bmw&fuel=Бензин&page=2
    filters = {
        'q': request.args.get('q', '').strip(),
        'brand': request.args.get('brand', ''),
        'body_type': request.args.get('body_type', ''),
        'fuel': request.args.get('fuel', ''),
        'transmission': request.args.get('transmission', ''),
        'price_min': request.args.get('price_min', ''),
        'price_max': request.args.get('price_max', ''),
        'sort': request.args.get('sort', 'new'),
    }
    search = {
        'q': filters['q'],
        'brand': filters['brand'],
        'body_type': filters['body_type'],
        'fuel': filters['fuel'],
        'transmission': filters['transmission'],
        'price_min': parse_price(filters['price_min']),
        'price_max': parse_price(filters['price_max']),
    }
    # Пагінація: спочатку рахуємо всі підходящі авто, потім беремо лише одну сторінку
    total = models.count_cars(**search)
    pages = max(1, math.ceil(total / PER_PAGE))
    page = min(parse_page(request.args.get('page')), pages)
    cars = models.search_cars(**search, sort=filters['sort'],
                              limit=PER_PAGE, offset=(page - 1) * PER_PAGE)
    # Чи вибрано хоч один фільтр (щоб показати кнопку «Скинути»)
    is_filtered = any(value for key, value in filters.items() if key != 'sort')
    # Параметри для посилань пагінації: лише заповнені фільтри та вибране сортування
    query_args = {key: value for key, value in filters.items()
                  if value and not (key == 'sort' and value == 'new')}
    return render_template(
        'shop.html',
        cars=cars,
        total=total,
        page=page,
        pages=pages,
        page_numbers=page_window(page, pages),
        query_args=query_args,
        filters=filters,
        is_filtered=is_filtered,
        brands=models.get_brands(),
        body_types=models.BODY_TYPES,
        fuel_types=models.FUEL_TYPES,
        transmissions=models.TRANSMISSIONS,
        sort_options=models.SORT_OPTIONS,
    )


# ------------------------------------------------------------------ кошик

'''

SHOP_ADD_OLD = r'''    cart = get_cart()
    cart[car_id] = min(cart.get(car_id, 0) + 1, MAX_QUANTITY)
'''

SHOP_ADD_NEW = r'''    if not car['in_stock']:
        flash(f'«{car["brand"]} {car["name"]}» зараз немає в наявності.', 'error')
        return redirect(url_for('shop.shop'))

    cart = get_cart()
    cart[car_id] = min(cart.get(car_id, 0) + 1, MAX_QUANTITY)
'''

SHOP_CHECKOUT_OLD = r'''    errors = validate_checkout(form, cart_is_empty=not get_cart())
'''

SHOP_CHECKOUT_NEW = r'''    errors = validate_checkout(form, cart_is_empty=not get_cart())
    # Авто могли позначити «немає в наявності» вже після додавання в кошик
    for line in build_cart_lines():
        if not line['car']['in_stock']:
            errors.append(f'«{line["car"]["brand"]} {line["car"]["name"]}» уже немає в наявності. Приберіть його з кошика.')
'''

ADMIN_IMPORT_OLD = r'''import models

admin_bp'''

ADMIN_IMPORT_NEW = r'''import analytics
import models

admin_bp'''

ADMIN_DASH_OLD = r'''    return render_template('admin/dashboard.html', stats=stats)
'''

ADMIN_DASH_NEW = r'''    return render_template('admin/dashboard.html', stats=stats, analytics=analytics.get_dashboard_stats())
'''

SEED_IMPORT_OLD = r'''from app import app
import models
'''

SEED_IMPORT_NEW = r'''import os

import models
'''

SEED_MAIN_OLD = r'''if __name__ == '__main__':
    with app.app_context():
        seed()'''

SEED_MAIN_NEW = r'''if __name__ == '__main__':
    # app імпортуємо лише тут: так app.py може сам викликати seed() при старті (AUTO_SEED=1)
    from app import app

    with app.app_context():
        seed()'''

SEED_ADMIN_OLD = r'''    ('Адміністратор MOTOREX', 'admin@motorex.ua', 'admin123', 'admin'),
'''

SEED_ADMIN_NEW = r'''    # У хмарі пароль адміністратора задають змінною ADMIN_PASSWORD (див. .env.example)
    ('Адміністратор MOTOREX', 'admin@motorex.ua', os.environ.get('ADMIN_PASSWORD', 'admin123'), 'admin'),
'''

SEED_PRINT_OLD = r'''            print(f'Користувач {email} ({role}) створений, пароль: {password}')
'''

SEED_PRINT_NEW = r'''            print(f'Користувач {email} ({role}) створений')   # пароль у логи не виводимо
'''

# ======================================================== рушій заміни


def read(path):
    with open(path, 'rb') as file:
        raw = file.read().decode('utf-8')
    return raw.replace('\r\n', '\n'), '\r\n' in raw


def write(path, text, crlf):
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(path, 'wb') as file:
        file.write(text.encode('utf-8'))


class PatchError(Exception):
    pass


def replace_once(text, label, marker, old, new):
    if marker and marker in text:
        print(f'  пропущено (вже застосовано): {label}')
        return text
    if text.count(old) != 1:
        raise PatchError(f'не знайдено фрагмент для заміни: {label}')
    print(f'  застосовано: {label}')
    return text.replace(old, new)


def replace_between(text, label, marker, start, end, new):
    if marker in text:
        print(f'  пропущено (вже застосовано): {label}')
        return text
    first = text.find(start)
    last = text.find(end, first + 1) if first != -1 else -1
    if first == -1 or last == -1 or text.count(start) != 1:
        raise PatchError(f'не знайдено межі блоку: {label}')
    print(f'  застосовано: {label}')
    return text[:first] + new + text[last:]


def patch_models(text):
    text = replace_once(text, 'models.py: список INDEXES', 'INDEXES = [', 'def now():\n', MODELS_INDEXES + 'def now():\n')
    text = replace_once(text, 'models.py: створення індексів в init_db()', 'for statement in INDEXES:',
                        MODELS_INIT_OLD, MODELS_INIT_NEW)
    text = replace_between(text, 'models.py: search_cars + count_cars (пагінація)', 'def count_cars(',
                           'def search_cars(', 'def get_brands(', MODELS_SEARCH)
    return text


def patch_shop(text):
    text = replace_once(text, 'shop.py: прибрано зайвий імпорт, додано math', 'import math\n',
                        SHOP_IMPORT_OLD, SHOP_IMPORT_NEW)
    text = replace_between(text, 'shop.py: каталог з пагінацією', 'def page_window(',
                           "@shop_bp.route('/shop')\ndef shop():",
                           "@shop_bp.route('/cart/add/<int:car_id>', methods=['POST'])", SHOP_ROUTE)
    text = replace_once(text, 'shop.py: заборона додавати авто без наявності', "if not car['in_stock']:",
                        SHOP_ADD_OLD, SHOP_ADD_NEW)
    text = replace_once(text, 'shop.py: перевірка наявності при оформленні', 'уже немає в наявності',
                        SHOP_CHECKOUT_OLD, SHOP_CHECKOUT_NEW)
    return text


def patch_admin(text):
    text = replace_once(text, 'admin.py: імпорт analytics', 'import analytics\n', ADMIN_IMPORT_OLD, ADMIN_IMPORT_NEW)
    text = replace_once(text, 'admin.py: аналітика на дашборді', 'analytics=analytics.get_dashboard_stats()',
                        ADMIN_DASH_OLD, ADMIN_DASH_NEW)
    return text


def patch_seed(text):
    if SEED_IMPORT_OLD in text:
        text = replace_once(text, 'seed_data.py: імпорт app лише в __main__', None, SEED_IMPORT_OLD, SEED_IMPORT_NEW)
    else:
        print('  пропущено (вже застосовано): seed_data.py: імпорт app лише в __main__')
    text = replace_once(text, 'seed_data.py: запуск через python seed_data.py', '# app імпортуємо лише тут',
                        SEED_MAIN_OLD, SEED_MAIN_NEW)
    text = replace_once(text, 'seed_data.py: пароль адміна з ADMIN_PASSWORD', "os.environ.get('ADMIN_PASSWORD'",
                        SEED_ADMIN_OLD, SEED_ADMIN_NEW)
    text = replace_once(text, 'seed_data.py: пароль не потрапляє в логи', 'пароль у логи не виводимо',
                        SEED_PRINT_OLD, SEED_PRINT_NEW)
    return text


TARGETS = [
    ('models.py', patch_models),
    (os.path.join('routes', 'shop.py'), patch_shop),
    (os.path.join('routes', 'admin.py'), patch_admin),
    ('seed_data.py', patch_seed),
]


def main():
    results = []
    for relative, function in TARGETS:
        path = os.path.join(ROOT, relative)
        print(f'{relative}:')
        if not os.path.isfile(path):
            print(f'  ПОМИЛКА: файл не знайдено ({path})')
            return 1
        text, crlf = read(path)
        try:
            results.append((path, function(text), crlf))
        except PatchError as error:
            print(f'  ПОМИЛКА: {error}. Нічого не змінено.')
            return 1
    for path, text, crlf in results:
        write(path, text, crlf)
    print('Готово. Перегляньте зміни: git diff')
    return 0


if __name__ == '__main__':
    sys.exit(main())
