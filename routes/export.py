"""Експорт даних з адмін-панелі (ЛР9): автомобілі та замовлення у CSV (для Excel) і JSON.

Адреси: /admin/export/cars/csv, /admin/export/cars/json, /admin/export/orders/csv, /admin/export/orders/json.
Доступ лише для адміністратора (та сама перевірка, що й в інших сторінках адмінки).
"""
import csv
import io
import json
from datetime import datetime

from flask import Blueprint, Response, abort

import models
from routes.admin import require_admin

export_bp = Blueprint('export', __name__, url_prefix='/admin/export')
export_bp.before_request(require_admin)

CAR_COLUMNS = ['id', 'brand', 'name', 'body_type', 'fuel', 'transmission', 'year', 'price',
               'in_stock', 'image', 'description']
ORDER_COLUMNS = ['id', 'created_at', 'customer_name', 'email', 'phone', 'status',
                 'items_count', 'total_price', 'comment']


def safe_cell(value):
    """Захист від CSV-ін'єкції: текст, що починається з = + - @, Excel сприйняв би як формулу."""
    if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + value
    return value


def to_csv(rows, columns):
    """Рядок CSV з роздільником «;» (так Excel в українській локалі розкладає колонки) і BOM для кирилиці."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=';')
    writer.writerow(columns)
    for row in rows:
        writer.writerow([safe_cell(row.get(column)) for column in columns])
    return '\ufeff' + buffer.getvalue()


def to_json(rows):
    return json.dumps(rows, ensure_ascii=False, indent=2)


def cars_rows():
    return [{column: row[column] for column in CAR_COLUMNS} for row in models.get_cars()]


def orders_rows(with_items=False):
    result = []
    for row in models.get_orders():
        item = {column: row[column] for column in ORDER_COLUMNS}
        if with_items:
            _, items = models.get_order_details(row['id'])
            item['items'] = [{'car': f"{line['brand']} {line['name']}", 'quantity': line['quantity'],
                              'unit_price': line['unit_price']} for line in items]
        result.append(item)
    return result


@export_bp.route('/<dataset>/<fmt>')
def export(dataset, fmt):
    if dataset not in ('cars', 'orders') or fmt not in ('csv', 'json'):
        abort(404)
    columns = CAR_COLUMNS if dataset == 'cars' else ORDER_COLUMNS
    rows = cars_rows() if dataset == 'cars' else orders_rows(with_items=(fmt == 'json'))
    filename = f"motorex_{dataset}_{datetime.now().strftime('%Y%m%d-%H%M')}.{fmt}"
    body = to_csv(rows, columns) if fmt == 'csv' else to_json(rows)
    mimetype = 'text/csv' if fmt == 'csv' else 'application/json'
    return Response(body, mimetype=mimetype, headers={'Content-Disposition': f'attachment; filename={filename}'})
