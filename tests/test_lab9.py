"""Тести ЛР9: пагінація, експорт, аналітика, індекси, наявність авто, безпека відповідей.

Запуск:  pytest tests/test_lab9.py -v
"""
import pytest

import analytics
import models
from routes.export import safe_cell, to_csv, to_json
from routes.shop import page_window, parse_page


def login_admin(client):
    return client.post('/login', data={'email': 'admin@motorex.ua', 'password': 'admin123'})


# ====================================================================== unit

@pytest.mark.unit
@pytest.mark.parametrize('raw, expected', [
    ('3', 3), ('1', 1), ('', 1), (None, 1), ('abc', 1), ('0', 1), ('-5', 1), ('2.5', 1),
])
def test_parse_page(raw, expected):
    assert parse_page(raw) == expected


@pytest.mark.unit
@pytest.mark.parametrize('page, pages, expected', [
    (1, 1, [1]),
    (1, 2, [1, 2]),
    (4, 7, [1, 2, 3, 4, 5, 6, 7]),
    (1, 10, [1, 2, 3, None, 10]),
    (5, 10, [1, None, 3, 4, 5, 6, 7, None, 10]),
    (10, 10, [1, None, 8, 9, 10]),
])
def test_page_window(page, pages, expected):
    assert page_window(page, pages) == expected


@pytest.mark.unit
@pytest.mark.parametrize('value, expected', [
    ('=SUM(A1:A9)', "'=SUM(A1:A9)"),
    ('+380501234567', "'+380501234567"),
    ('-1', "'-1"),
    ('@cmd', "'@cmd"),
    ('BMW', 'BMW'),
    (-1, -1),
    (None, None),
])
def test_safe_cell_blocks_formulas(value, expected):
    assert safe_cell(value) == expected


@pytest.mark.unit
def test_to_csv_has_bom_semicolons_and_escaped_formula():
    text = to_csv([{'id': 1, 'name': '=1+1', 'price': 100.5}], ['id', 'name', 'price'])
    lines = text.lstrip('\ufeff').splitlines()
    assert text.startswith('\ufeff')
    assert lines[0] == 'id;name;price'
    assert lines[1] == "1;'=1+1;100.5"


@pytest.mark.unit
def test_to_json_keeps_cyrillic():
    assert 'Ліфтбек' in to_json([{'body_type': 'Ліфтбек'}])


# ============================================================== integration

@pytest.mark.integration
def test_catalog_is_paginated(seeded_client):
    first = seeded_client.get('/shop').get_data(as_text=True)
    second = seeded_client.get('/shop?page=2').get_data(as_text=True)
    assert 'Сторінка 1 з 2' in first and 'Sportage' in first and 'Camry' not in first
    assert 'Сторінка 2 з 2' in second and 'Camry' in second and 'Sportage' not in second


@pytest.mark.integration
@pytest.mark.parametrize('query, expected', [
    ('page=999', 'Сторінка 2 з 2'),
    ('page=abc', 'Сторінка 1 з 2'),
    ('page=-3', 'Сторінка 1 з 2'),
    ('page=0', 'Сторінка 1 з 2'),
])
def test_bad_page_numbers_do_not_break_catalog(seeded_client, query, expected):
    response = seeded_client.get(f'/shop?{query}')
    assert response.status_code == 200
    assert expected in response.get_data(as_text=True)


@pytest.mark.integration
def test_pagination_links_keep_sorting(seeded_client):
    html = seeded_client.get('/shop?sort=price_asc').get_data(as_text=True)
    assert 'page=2' in html and 'sort=price_asc' in html


@pytest.mark.integration
def test_empty_search_shows_message_without_pagination(seeded_client):
    html = seeded_client.get('/shop?q=zzzzzz').get_data(as_text=True)
    assert 'не знайдено' in html and 'Сторінка' not in html


@pytest.mark.integration
def test_like_wildcards_are_escaped(seeded_client, app):
    with app.app_context():
        assert models.count_cars(q='%') == 0
        assert models.count_cars(q='_') == 0
        assert models.count_cars(q='golf') == 1


@pytest.mark.integration
def test_indexes_are_created(seeded_client, app):
    with app.app_context():
        names = {row['name'] for row in models.get_db().execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert {'idx_cars_price', 'idx_cars_brand_name', 'idx_order_items_order', 'idx_orders_status'} <= names


@pytest.mark.integration
def test_init_db_can_run_twice(seeded_client, app):
    with app.app_context():
        models.init_db()
        models.init_db()
        assert models.count_cars() == 9


@pytest.mark.integration
def test_analytics_numbers(seeded_client, app):
    with app.app_context():
        order = models.get_orders()[0]
        stats = analytics.get_dashboard_stats()
        assert stats['orders_count'] == 1
        assert stats['revenue'] == pytest.approx(order['total_price'])
        assert stats['cars_total'] == 9 and stats['cars_in_stock'] == 9
        assert stats['top_brands'][0]['units'] == 1 and stats['top_brands'][0]['share'] == 100
        assert stats['new_orders'] == 1 and stats['new_test_drives'] == 1 and stats['new_feedback'] == 1


@pytest.mark.integration
def test_cancelled_orders_are_not_counted_in_revenue(seeded_client, app):
    with app.app_context():
        models.update_order_status(models.get_orders()[0]['id'], 'Скасоване')
        stats = analytics.get_dashboard_stats()
        assert stats['orders_count'] == 0 and stats['revenue'] == 0 and stats['avg_order'] == 0


@pytest.mark.integration
def test_dashboard_shows_analytics_and_export_links(seeded_client):
    login_admin(seeded_client)
    html = seeded_client.get('/admin/').get_data(as_text=True)
    assert 'Виручка' in html and 'Експорт даних' in html and '/admin/export/cars/csv' in html


@pytest.mark.integration
def test_export_requires_admin(seeded_client):
    anonymous = seeded_client.get('/admin/export/cars/csv')
    assert anonymous.status_code == 302 and '/login' in anonymous.headers['Location']
    seeded_client.post('/login', data={'email': 'client@motorex.ua', 'password': 'client123'})
    assert seeded_client.get('/admin/export/cars/csv').status_code == 403


@pytest.mark.integration
def test_export_cars_csv(seeded_client):
    login_admin(seeded_client)
    response = seeded_client.get('/admin/export/cars/csv')
    assert response.status_code == 200
    assert response.mimetype == 'text/csv'
    assert 'attachment' in response.headers['Content-Disposition']
    assert response.data.startswith(b'\xef\xbb\xbf')
    text = response.get_data(as_text=True)
    assert 'Tesla' in text and len(text.strip().splitlines()) == 10   # заголовок + 9 авто


@pytest.mark.integration
def test_export_cars_json(seeded_client):
    login_admin(seeded_client)
    data = seeded_client.get('/admin/export/cars/json').get_json()
    assert len(data) == 9 and {'brand', 'price', 'in_stock'} <= set(data[0])


@pytest.mark.integration
def test_export_orders_json_contains_items(seeded_client):
    login_admin(seeded_client)
    data = seeded_client.get('/admin/export/orders/json').get_json()
    assert len(data) == 1 and data[0]['items'][0]['quantity'] == 1


@pytest.mark.integration
def test_export_orders_csv(seeded_client):
    login_admin(seeded_client)
    text = seeded_client.get('/admin/export/orders/csv').get_data(as_text=True)
    assert 'Іван Петренко' in text


@pytest.mark.integration
@pytest.mark.parametrize('path', ['/admin/export/users/csv', '/admin/export/cars/xml', '/admin/export/cars'])
def test_export_unknown_dataset_or_format_is_404(seeded_client, path):
    login_admin(seeded_client)
    assert seeded_client.get(path).status_code == 404


@pytest.mark.integration
def test_out_of_stock_car_cannot_be_added_to_cart(seeded_client, app):
    with app.app_context():
        models.patch_car(1, {'in_stock': 0})
    assert seeded_client.post('/cart/add/1').status_code == 302
    with seeded_client.session_transaction() as session:
        assert not session.get('cart')
    assert 'Немає в наявності' in seeded_client.get('/shop?q=Mercedes').get_data(as_text=True)


@pytest.mark.integration
def test_checkout_rejects_car_that_went_out_of_stock(seeded_client, app):
    seeded_client.post('/cart/add/2')
    with app.app_context():
        models.patch_car(2, {'in_stock': 0})
    response = seeded_client.post('/checkout', data={
        'customer_name': 'Покупець', 'email': 'buyer@example.com',
        'phone': '+380 67 000 00 00', 'comment': ''})
    assert response.status_code == 400
    with app.app_context():
        assert len(models.get_orders()) == 1   # нове замовлення не створено


@pytest.mark.integration
def test_security_headers_are_present(client):
    response = client.get('/health')
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['X-Frame-Options'] == 'SAMEORIGIN'
    assert 'Referrer-Policy' in response.headers


@pytest.mark.integration
def test_health_reports_database_status(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.get_json() == {'status': 'healthy', 'database': 'connected'}


@pytest.mark.integration
def test_404_page_has_no_technical_details(client):
    response = client.get('/no-such-page')
    body = response.get_data(as_text=True)
    assert response.status_code == 404
    assert 'Traceback' not in body and 'Werkzeug' not in body
