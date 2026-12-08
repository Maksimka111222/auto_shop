"""Точка входу WSGI для PythonAnywhere (і будь-якого WSGI-сервера): змінна application.

У файлі /var/www/<імя>_pythonanywhere_com_wsgi.py достатньо рядків:
    import sys
    sys.path.insert(0, '/home/<імя>/auto_shop')
    from wsgi import application
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def load_env_file(path):
    """Читає файл .env (рядки KEY=VALUE) без додаткових бібліотек. Уже задані змінні не перезаписує."""
    if not os.path.isfile(path):
        return
    with open(path, encoding='utf-8') as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, _, value = line.partition('=')
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file(os.path.join(BASE_DIR, '.env'))

# Значення за замовчуванням для хмари: база лежить у папці проєкту, а при порожній базі
# автоматично додаються демонстраційні дані (AUTO_SEED=1, повторно дані не дублюються).
os.environ.setdefault('DATABASE_PATH', os.path.join(BASE_DIR, 'data', 'database.db'))
os.environ.setdefault('AUTO_SEED', '1')
os.environ.setdefault('FLASK_DEBUG', '0')

from app import app as application  # noqa: E402  (імпорт після налаштування змінних середовища)
