"""Точка входу вебзастосунку MOTOREX.

Тут створюється Flask-застосунок, задається конфігурація (зі змінних середовища),
реєструються Blueprint-и (групи маршрутів), загальні для всіх шаблонів змінні та фільтри,
документація Swagger і обробники помилок.

ЛР5: REST API (routes/api_v1.py, routes/api_v2.py), Swagger UI (/apidocs/), централізована обробка помилок.
ЛР8: конфігурація зі змінних середовища, маршрут /health для Docker HEALTHCHECK.
ЛР9: експорт даних, аналітика в адмінці, безпечні сторінки помилок, заголовки безпеки,
     автоматичне наповнення демо-даними в хмарі (AUTO_SEED=1).
"""
import os
import sqlite3
from datetime import datetime, timedelta

from flasgger import Swagger
from flask import Flask, jsonify, render_template, session, url_for
from werkzeug.exceptions import HTTPException

import models
from routes import (admin_bp, api_v1_bp, api_v2_bp, auth_bp, feedback_bp,
                    shop_bp, test_drive_bp)
from routes.api_common import ApiError, error_response, is_api_request
from routes.auth import load_current_user
from routes.export import export_bp
from swagger_config import SWAGGER_CONFIG, SWAGGER_TEMPLATE

app = Flask(__name__)

DEBUG_MODE = os.environ.get('FLASK_DEBUG') == '1'
DEFAULT_SECRET_KEY = 'motorex-dev-key-change-me'

# Шлях до файлу БД беремо зі змінної середовища DATABASE_PATH (у Docker це /app/data/database.db,
# тобто папка з volume). Без змінної працюємо як раніше: db.sqlite поруч з app.py.
# Стару назву змінної DATABASE теж підтримуємо, щоб нічого не зламати.
app.config['DATABASE'] = (os.environ.get('DATABASE_PATH')
                          or os.environ.get('DATABASE')
                          or os.path.join(app.root_path, 'db.sqlite'))

# Секретний ключ підписує cookie сесії (кошик, повідомлення, вхід користувача).
# У робочому середовищі його ОБОВ'ЯЗКОВО задають змінною SECRET_KEY (файл .env).
app.secret_key = os.environ.get('SECRET_KEY', DEFAULT_SECRET_KEY)
if app.secret_key == DEFAULT_SECRET_KEY and not DEBUG_MODE:
    app.logger.warning('SECRET_KEY не задано: використовується ключ за замовчуванням. '
                       'Для публічного розгортання задайте власний ключ.')

# Cookie сесії: недоступна для JavaScript, не надсилається з чужих сайтів,
# а за COOKIE_SECURE=1 (сайт працює по HTTPS) передається лише захищеним з'єднанням.
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE') == '1',
    # Браузер кешує картинки та інші файли зі static на 7 днів (у режимі розробки кеш вимкнено)
    SEND_FILE_MAX_AGE_DEFAULT=None if DEBUG_MODE else timedelta(days=7),
)

# JSON з кирилицею без \uXXXX і з полями в тому порядку, в якому ми їх склали.
app.json.ensure_ascii = False
app.json.sort_keys = False

# Після кожного запиту закриваємо з'єднання з БД (див. models.close_db).
app.teardown_appcontext(models.close_db)

# Папка для файлу БД має існувати до першого підключення.
os.makedirs(os.path.dirname(os.path.abspath(app.config['DATABASE'])), exist_ok=True)

# Таблиці створюємо на рівні модуля, а не в блоці __main__: тоді вони з'являються і при
# python app.py, і при запуску через Gunicorn / PythonAnywhere (WSGI), і в тестах (import app).
with app.app_context():
    models.init_db()

# У хмарі з тимчасовою файловою системою (Render) база після кожного перезапуску порожня.
# AUTO_SEED=1 додає демо-дані, якщо в базі ще немає автомобілів (повторно дані не дублюються).
if os.environ.get('AUTO_SEED') == '1':
    import seed_data
    with app.app_context():
        seed_data.seed()

# Реєструємо групи маршрутів.
app.register_blueprint(feedback_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(export_bp)   # /admin/export/...
app.register_blueprint(shop_bp)
app.register_blueprint(test_drive_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(api_v1_bp)   # /api/v1/...
app.register_blueprint(api_v2_bp)   # /api/v2/...

# Swagger UI: /apidocs/ (дві специфікації: v1 і v2).
swagger = Swagger(app, config=SWAGGER_CONFIG, template=SWAGGER_TEMPLATE)

# Перед кожним запитом визначаємо, хто увійшов (g.user).
app.before_request(load_current_user)


@app.after_request
def add_security_headers(response):
    """Прості заголовки безпеки для кожної відповіді."""
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')          # браузер не «вгадує» тип файлу
    response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')              # сайт не можна вставити в чужий iframe
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    return response


@app.template_filter('money')
def money(value):
    """Форматує ціну: 32500 -> '$32 500'."""
    return '$' + f'{value:,.0f}'.replace(',', ' ')


@app.template_filter('car_image')
def car_image(path):
    """Повертає адресу фото авто: зовнішнє посилання або файл із папки static."""
    if not path:
        return ''
    if path.startswith(('http://', 'https://')):
        return path
    return url_for('static', filename=path)


@app.context_processor
def inject_globals():
    """Змінні, доступні в усіх шаблонах."""
    return {
        'current_year': datetime.now().year,
        # Кількість авто в кошику для значка в меню
        'cart_count': sum(session.get('cart', {}).values()),
    }


# ------------------------------------------------------ обробка помилок
# Один набір обробників на весь застосунок. Рішення «JSON чи HTML» залежить від адреси:
# /api/... -> JSON {"error": ..., "status_code": ...}; решта сайту -> сторінка error.html.
# Користувач ніколи не бачить технічних подробиць: деталі збоїв пишуться лише в лог сервера.

API_ERROR_MESSAGES = {
    400: 'Некоректний запит',
    403: 'Доступ заборонено',
    404: 'Ресурс не знайдено',
    405: 'Метод не дозволений для цієї адреси',
    500: 'Внутрішня помилка сервера',
}


def handle_http_error(error):
    """Помилки Flask/Werkzeug з кодом (400, 403, 404, 405, 500 ...)."""
    code = error.code or 500
    if is_api_request():
        return error_response(code, API_ERROR_MESSAGES.get(code, error.name))
    if code == 403:
        return render_template('error.html', code=403, title='Доступ заборонено',
                               message='Ця сторінка доступна лише адміністраторам.'), 403
    if code == 404:
        return render_template('error.html', code=404, title='Сторінку не знайдено',
                               message='Можливо, посилання застаріло або містить помилку.'), 404
    if code == 500:
        return render_template('error.html', code=500, title='Щось пішло не так',
                               message='На сервері сталася помилка. Спробуйте пізніше.'), 500
    return error   # решта кодів на сайті — стандартна відповідь Werkzeug


for status_code in (400, 403, 404, 405, 500):
    app.register_error_handler(status_code, handle_http_error)


@app.errorhandler(ApiError)
def handle_api_error(error):
    """Наші власні помилки API (валідація, 404 за id, 409)."""
    return error_response(error.status_code, error.message, error.details)


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    """Усе інше: HTTP-помилки без власного обробника і непередбачені винятки."""
    if isinstance(error, HTTPException):
        return handle_http_error(error)
    if is_api_request():
        app.logger.exception('Необроблена помилка в API')
        return error_response(500, API_ERROR_MESSAGES[500])
    # Для сайту передаємо помилку Flask: він запише її в лог і покаже обробнику 500 (сторінка без подробиць);
    # у режимі FLASK_DEBUG=1 розробник бачить налагоджувач.
    raise error


@app.route('/')
def home():
    # Блок «Популярне в каталозі» наповнюється з БД
    return render_template('home.html', cars=models.get_latest_cars(3))


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/api-demo')
def api_demo():
    return render_template('api-demo.html')


@app.route('/health')
def health():
    """Для Docker HEALTHCHECK і Render: 200, якщо застосунок живий і БД відповідає на SELECT 1."""
    try:
        models.get_db().execute('SELECT 1').fetchone()
    except sqlite3.Error as error:
        app.logger.error('Перевірка БД не пройшла: %s', error)   # подробиці лише в лозі, не у відповіді
        return jsonify(status='unhealthy', database='error'), 503
    return jsonify(status='healthy', database='connected'), 200


if __name__ == '__main__':
    # host='0.0.0.0': приймати з'єднання ззовні контейнера (127.0.0.1 бачить лише сам контейнер).
    # debug вмикається тільки змінною FLASK_DEBUG=1 (у робочому режимі вона 0).
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=DEBUG_MODE)
