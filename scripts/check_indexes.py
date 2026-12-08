"""Показує плани виконання запитів (EXPLAIN QUERY PLAN): чи використовує SQLite індекси.

Запуск у контейнері:  docker compose exec web python scripts/check_indexes.py
Локально:             python scripts/check_indexes.py
Слова «USING INDEX» у плані означають, що база не перебирає всю таблицю.
"""
import os
import sqlite3

DB_PATH = os.environ.get('DATABASE_PATH') or os.environ.get('DATABASE') or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'db.sqlite')

QUERIES = [
    ('Фільтр за маркою', "SELECT * FROM cars WHERE brand = 'BMW'"),
    ('Фільтр за кузовом', "SELECT * FROM cars WHERE body_type = 'Седан'"),
    ('Діапазон цін із сортуванням', 'SELECT * FROM cars WHERE price BETWEEN 20000 AND 40000 ORDER BY price'),
    ('Замовлення за статусом', "SELECT * FROM orders WHERE status = 'Нове'"),
    ('Позиції замовлення', 'SELECT * FROM order_items WHERE order_id = 1'),
]

with sqlite3.connect(DB_PATH) as db:
    print(f'База: {DB_PATH}')
    for title, sql in QUERIES:
        print(f'\n{title}:\n  {sql}')
        for row in db.execute('EXPLAIN QUERY PLAN ' + sql):
            print('  ->', row[-1])
