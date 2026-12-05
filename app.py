"""Точка входу вебзастосунку MOTOREX.

Тут створюється Flask-застосунок, задається конфігурація,
реєструються Blueprint-и (групи маршрутів), загальні для всіх
шаблонів змінні та фільтри, документація Swagger і обробники помилок.

ЛР5: додано REST API (routes/api_v1.py, routes/api_v2.py), Swagger UI (/apidocs/)
і централізовану обробку помилок: для адрес /api/... завжди JSON, для сайту — HTML-сторінки.

ЛР8: конфігурація зі змінних середовища (DATABASE_PATH, SECRET_KEY, FLASK_DEBUG),
маршрут /health для Docker HEALTHCHECK, запуск через Gunicorn або python app.py.
"""
import os
import sqlite3
from datetime import datetime

from flasgger import Swagger
from flask import Flask, jsonify, render_template, session, url_for
from werkzeug.exceptions import HTTPException

import models
from routes import (admin_bp, api_v1_bp, api_v2_bp, auth_bp, feedback_bp,
                    shop_bp, test_drive_bp)
from routes.api_common import ApiError, error_response, is_api_request
from routes.auth import load_current_user
from swagger_config import SWAGGER_CONFIG, SWAGGER_TEMPLATE

app = Flask(__name__)

# Шлях до файлу БД беремо зі змінної середовища DATABASE_PATH (у Docker це /app/data/database.db,
# тобто папка з volume). Без змінної працюємо як раніше: db.sqlite поруч з app.py.
# Стару назву змінної DATABASE теж підтримуємо, щоб нічого не зламати.
app.config['DATABASE'] = (os.environ.get('DATABASE_PATH')
                          or os.environ.get('DATABASE')
                          or os.path.join(app.root_path, 'db.sqlite'))

# Секретний ключ підписує cookie сесії (кошик, повідомлення, вхід користувача).
# Для навчання є значення за замовчуванням; для реального сайту його задають
# через змінну середовища SECRET_KEY (у Docker це файл .env).
app.secret_key = os.environ.get('SECRET_KEY', 'motorex-dev-key-change-me')

# JSON з кирилицею без \uXXXX і з полями в тому порядку, в якому ми їх склали.
app.json.ensure_ascii = False
app.json.sort_keys = False

# Після кожного запиту закриваємо з'єднання з БД (див. models.close_db).
app.teardown_appcontext(models.close_db)

# Папка для файлу БД має існувати до першого підключення.
os.makedirs(os.path.dirname(os.path.abspath(app.config['DATABASE'])), exist_ok=True)

# Таблиці створюємо на рівні модуля, а не в блоці __main__: тоді вони з'являються і при
# python app.py, і при запуску через Gunicorn (app:app), і в тестах (import app).
with app.app_context():
    models.init_db()

# Реєструємо групи маршрутів.
app.register_blueprint(feedback_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(shop_bp)
app.register_blueprint(test_drive_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(api_v1_bp)   # /api/v1/...
app.register_blueprint(api_v2_bp)   # /api/v2/...

# Swagger UI: /apidocs/ (дві специфікації: v1 і v2).
swagger = Swagger(app, config=SWAGGER_CONFIG, template=SWAGGER_TEMPLATE)

# Перед кожним запитом визначаємо, хто увійшов (g.user).
app.before_request(load_current_user)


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
    raise error   # для сайту лишається стандартна поведінка Flask (сторінка 500 / дебагер)


@app.route('/')
def home():
    # Блок «Популярне в каталозі» тепер наповнюється з БД
    return render_template('home.html', cars=models.get_latest_cars(3))


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/api-demo')
def api_demo():
    return render_template('api-demo.html')


@app.route('/health')
def health():
    """Для Docker HEALTHCHECK: 200, якщо застосунок живий і БД відповідає на SELECT 1."""
    try:
        models.get_db().execute('SELECT 1').fetchone()
    except sqlite3.Error as error:
        return jsonify(status='unhealthy', database='error', error=str(error)), 503
    return jsonify(status='healthy', database='connected'), 200


if __name__ == '__main__':
    # host='0.0.0.0': приймати з'єднання ззовні контейнера (127.0.0.1 бачить лише сам контейнер).
    # debug вмикається тільки змінною FLASK_DEBUG=1 (у робочому режимі вона 0).
    # Таблиці вже створено вище, на рівні модуля.
    app.run(host='0.0.0.0', port=5000, debug=os.environ.get('FLASK_DEBUG') == '1')
