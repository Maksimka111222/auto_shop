"""Резервні копії SQLite для контейнера MOTOREX.

Запуск (з папки проєкту):
    docker compose exec web python scripts/db_tool.py backup
    docker compose exec web python scripts/db_tool.py list
    docker compose exec web python scripts/db_tool.py restore backups/database-20261205-214500.db

Копії лежать у volume, у папці /app/data/backups. Використовується вбудований механізм
sqlite3 backup(): він копіює базу цілісно, навіть коли застосунок працює.
Зберігаються останні BACKUP_KEEP копій (за замовчуванням 7).
"""
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime

DB_PATH = os.environ.get('DATABASE_PATH', 'data/database.db')
DATA_DIR = os.path.dirname(os.path.abspath(DB_PATH))
BACKUP_DIR = os.path.join(DATA_DIR, 'backups')
KEEP = int(os.environ.get('BACKUP_KEEP', '7'))


def _copy(source_path, target_path):
    """Цілісно копіює одну SQLite-базу в іншу."""
    with closing(sqlite3.connect(source_path)) as source, closing(sqlite3.connect(target_path)) as target:
        source.backup(target)


def list_backups():
    if not os.path.isdir(BACKUP_DIR):
        return []
    return sorted(name for name in os.listdir(BACKUP_DIR) if name.endswith('.db'))


def backup():
    if not os.path.exists(DB_PATH):
        sys.exit(f'Бази даних немає: {DB_PATH}')
    os.makedirs(BACKUP_DIR, exist_ok=True)
    target = os.path.join(BACKUP_DIR, datetime.now().strftime('database-%Y%m%d-%H%M%S.db'))
    _copy(DB_PATH, target)
    # Ротація: лишаємо останні KEEP звичайних копій (копії before-restore не чіпаємо)
    regular = [name for name in list_backups() if name.startswith('database-')]
    for old in regular[:-KEEP]:
        os.remove(os.path.join(BACKUP_DIR, old))
    print(f'Копію створено: {target}')
    return target


def restore(path):
    source = path if os.path.isabs(path) else os.path.join(DATA_DIR, path)
    if not os.path.isfile(source):
        sys.exit(f'Файл не знайдено: {source}')
    with closing(sqlite3.connect(source)) as check:
        result = check.execute('PRAGMA integrity_check').fetchone()[0]
    if result != 'ok':
        sys.exit(f'Копія пошкоджена (integrity_check: {result}). Відновлення скасовано.')
    if os.path.exists(DB_PATH):  # страховка: зберігаємо поточну базу перед заміною
        os.makedirs(BACKUP_DIR, exist_ok=True)
        safety = os.path.join(BACKUP_DIR, datetime.now().strftime('before-restore-%Y%m%d-%H%M%S.db'))
        _copy(DB_PATH, safety)
        print(f'Поточну базу збережено: {safety}')
    _copy(source, DB_PATH)
    print(f'Базу відновлено з: {source}')


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    if command == 'backup':
        backup()
    elif command == 'list':
        print('\n'.join(list_backups()) or 'Копій ще немає.')
    elif command == 'restore' and len(sys.argv) > 2:
        restore(sys.argv[2])
    else:
        sys.exit('Використання: db_tool.py backup | list | restore <файл>')
