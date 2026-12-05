"""Спільні fixtures для pytest (ЛР7). pytest підключає цей файл автоматично.

Ідея: кожен integration-тест отримує СВОЮ порожню тимчасову базу SQLite,
тому тести не залежать один від одного й ніколи не чіпають робочу db.sqlite.
"""
import contextlib
import io
import os
import tempfile

# 1) ДО імпорту app: app.py під час імпорту викликає models.init_db() для бази з
#    os.environ['DATABASE']. Без цього рядка імпорт створював би/міняв робочу db.sqlite.
os.environ['DATABASE_PATH'] = os.path.join(tempfile.mkdtemp(prefix='motorex-import-'), 'import.sqlite')

import pytest  # noqa: E402

import models  # noqa: E402
import seed_data  # noqa: E402
# 2) app імпортуємо тут, у conftest, першим: так пакет routes ініціалізується повністю
#    до того, як unit-тести імпортуватимуть із нього окремі модулі.
from app import app as flask_app  # noqa: E402


@pytest.fixture
def app():
    """Сам Flask-застосунок (для тестів, яким потрібен app_context)."""
    return flask_app


@pytest.fixture
def client(tmp_path):
    """Тестовий клієнт з порожньою БД: таблиці створено, даних немає."""
    # Arrange: тимчасова БД у тимчасовій папці цього тесту
    flask_app.config.update(TESTING=True, DATABASE=str(tmp_path / 'test.sqlite'))
    with flask_app.app_context():
        models.init_db()
    with flask_app.test_client() as test_client:
        yield test_client


@pytest.fixture
def seeded_client(client):
    """Той самий клієнт, але БД заповнена демо-даними (9 авто, 1 замовлення, 1 відгук...)."""
    with flask_app.app_context(), contextlib.redirect_stdout(io.StringIO()):
        seed_data.seed()   # повідомлення скрипта в тестах не показуємо
    return client
