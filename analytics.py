"""Статистика для адмін-панелі (ЛР9): виручка, середній чек, топ марок, розподіл за статусами.

Усі розрахунки робить сама база даних (SUM, COUNT, AVG, GROUP BY), тому це швидко
навіть для великої кількості замовлень. Скасовані замовлення в грошових показниках не враховуються.
"""
import models

CANCELLED = 'Скасоване'


def _with_share(rows, key):
    """Додає до кожного рядка поле share (0-100): частка від найбільшого значення, для смужок на графіках."""
    top = max((row[key] for row in rows), default=0)
    return [{**dict(row), 'share': round(row[key] * 100 / top) if top else 0} for row in rows]


def get_dashboard_stats():
    """Повертає словник зі статистикою для сторінки /admin/."""
    db = models.get_db()

    orders = db.execute(
        'SELECT COUNT(*) AS n, COALESCE(SUM(total_price), 0) AS revenue FROM orders WHERE status != ?',
        (CANCELLED,),
    ).fetchone()
    cars = db.execute(
        'SELECT COUNT(*) AS total, COALESCE(SUM(in_stock), 0) AS in_stock, COALESCE(AVG(price), 0) AS avg_price FROM cars'
    ).fetchone()

    top_brands = db.execute(
        'SELECT c.brand AS label, SUM(oi.quantity) AS units, SUM(oi.quantity * oi.unit_price) AS revenue '
        'FROM order_items oi JOIN cars c ON c.id = oi.car_id JOIN orders o ON o.id = oi.order_id '
        'WHERE o.status != ? GROUP BY c.brand ORDER BY units DESC, revenue DESC LIMIT 5',
        (CANCELLED,),
    ).fetchall()
    top_cars = db.execute(
        "SELECT c.brand || ' ' || c.name AS label, SUM(oi.quantity) AS units "
        'FROM order_items oi JOIN cars c ON c.id = oi.car_id JOIN orders o ON o.id = oi.order_id '
        'WHERE o.status != ? GROUP BY c.id ORDER BY units DESC, label LIMIT 5',
        (CANCELLED,),
    ).fetchall()

    counts = {row['status']: row['n'] for row in db.execute('SELECT status, COUNT(*) AS n FROM orders GROUP BY status')}
    by_status = [{'label': status, 'n': counts.get(status, 0)} for status in models.ORDER_STATUSES]
    by_body = db.execute(
        'SELECT body_type AS label, COUNT(*) AS n FROM cars GROUP BY body_type ORDER BY n DESC, body_type'
    ).fetchall()

    return {
        'revenue': orders['revenue'],
        'orders_count': orders['n'],
        'avg_order': orders['revenue'] / orders['n'] if orders['n'] else 0,
        'cars_total': cars['total'],
        'cars_in_stock': cars['in_stock'],
        'avg_price': cars['avg_price'],
        'top_brands': _with_share(top_brands, 'units'),
        'top_cars': _with_share(top_cars, 'units'),
        'by_status': _with_share(by_status, 'n'),
        'by_body': _with_share(by_body, 'n'),
        # Що потребує уваги менеджера
        'new_orders': counts.get(models.ORDER_STATUSES[0], 0),
        'new_test_drives': db.execute("SELECT COUNT(*) FROM test_drives WHERE status = 'Нова'").fetchone()[0],
        'new_feedback': db.execute('SELECT COUNT(*) FROM feedback WHERE is_processed = 0').fetchone()[0],
    }
