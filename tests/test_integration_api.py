"""Integration-тести REST API (ЛР7): запит -> маршрут -> валідація -> SQLite -> JSON-відповідь.

Кожен тест працює з окремою тимчасовою БД (fixtures client / seeded_client з conftest.py).
Перевіряємо і успішні сценарії (200, 201, 204), і помилкові (400, 404, 405, 409).
Усе оформлено за схемою AAA.
"""
import math
import os

import pytest

import seed_data

pytestmark = pytest.mark.integration

FEEDBACK = {'name': 'Олена', 'email': 'olena@example.com', 'message': 'Чудовий сайт!'}
CAR = {'brand': 'Toyota', 'name': 'Corolla', 'body_type': 'Седан', 'fuel': 'Бензин',
       'transmission': 'Автомат', 'year': 2022, 'price': 24500}
ORDER = {'customer_name': 'Іван Петренко', 'email': 'ivan@example.com', 'phone': '+380 67 123 45 67',
         'comment': '', 'items': [{'car_id': 1, 'quantity': 2}]}


def assert_json_error(response, status):
    """Помилки API мають бути JSON у єдиному форматі, а не HTML-сторінкою."""
    assert response.status_code == status
    assert response.is_json
    body = response.get_json()
    assert body['status_code'] == status
    assert 'error' in body
    return body


# ==================================================================== відгуки (порожня БД)

def test_feedback_list_is_empty_on_fresh_database(client):
    # Arrange: fixture client дає порожню БД
    # Act
    response = client.get('/api/v1/feedback')
    # Assert
    assert response.status_code == 200
    assert response.get_json() == []


def test_feedback_create_returns_201_and_location(client):
    # Arrange
    payload = dict(FEEDBACK)
    # Act
    response = client.post('/api/v1/feedback', json=payload)
    # Assert
    body = response.get_json()
    assert response.status_code == 201
    assert response.headers['Location'].endswith(f'/api/v1/feedback/{body["id"]}')
    assert (body['name'], body['email'], body['message']) == (payload['name'], payload['email'], payload['message'])
    assert body['is_processed'] is False


def test_feedback_create_then_list_and_get(client):
    # Arrange
    created = client.post('/api/v1/feedback', json=FEEDBACK).get_json()
    # Act
    listing = client.get('/api/v1/feedback')
    single = client.get(f'/api/v1/feedback/{created["id"]}')
    # Assert
    assert listing.status_code == 200 and len(listing.get_json()) == 1
    assert single.status_code == 200
    assert single.get_json()['message'] == FEEDBACK['message']


@pytest.mark.parametrize('payload, bad_field', [
    pytest.param({}, 'name', id='порожній об\'єкт'),
    pytest.param({**FEEDBACK, 'name': ''}, 'name', id='порожнє ім\'я'),
    pytest.param({**FEEDBACK, 'email': 'not-an-email'}, 'email', id='некоректний email'),
    pytest.param({**FEEDBACK, 'message': 'abcd'}, 'message', id='повідомлення 4 символи'),
    pytest.param({**FEEDBACK, 'message': 'x' * 2001}, 'message', id='повідомлення 2001 символ'),
    pytest.param({**FEEDBACK, 'hack': 1}, 'hack', id='невідоме поле'),
])
def test_feedback_invalid_payload_returns_400_with_details(client, payload, bad_field):
    # Arrange: payload з параметрів
    # Act
    response = client.post('/api/v1/feedback', json=payload)
    # Assert
    body = assert_json_error(response, 400)
    assert bad_field in [item['field'] for item in body['details']]
    assert client.get('/api/v1/feedback').get_json() == []   # некоректний запис не збережено


def test_feedback_non_json_body_returns_400(client):
    # Arrange: тіло не JSON
    # Act
    response = client.post('/api/v1/feedback', data='це не json', headers={'Content-Type': 'text/plain'})
    # Assert
    assert_json_error(response, 400)


def test_feedback_unknown_id_returns_404(client):
    # Arrange: у порожній БД відгуку з id=999 немає
    # Act
    response = client.get('/api/v1/feedback/999')
    # Assert
    assert_json_error(response, 404)


@pytest.mark.parametrize('run', [1, 2])
def test_database_is_isolated_between_tests(client, run):
    # Arrange: цей тест запускається двічі. Якби база була спільною, у другому запуску
    # було б уже 2 відгуки.
    client.post('/api/v1/feedback', json=FEEDBACK)
    # Act
    listing = client.get('/api/v1/feedback').get_json()
    # Assert
    assert len(listing) == 1


def test_tests_never_use_the_working_database(client, app, tmp_path):
    # Arrange / Act
    db_path = app.config['DATABASE']
    # Assert
    assert db_path.startswith(str(tmp_path))
    assert os.path.basename(db_path) != 'db.sqlite'


# ====================================================================== автомобілі

def test_cars_list_is_empty_on_fresh_database(client):
    # Arrange / Act
    response = client.get('/api/v1/cars')
    # Assert
    assert response.status_code == 200
    assert response.get_json() == []


def test_car_full_lifecycle_post_get_patch_delete(client):
    # Arrange / Act: створення
    created = client.post('/api/v1/cars', json=CAR)
    car = created.get_json()
    # Assert: 201 + Location + значення за замовчуванням
    assert created.status_code == 201
    assert created.headers['Location'].endswith(f'/api/v1/cars/{car["id"]}')
    assert car['in_stock'] is True

    # Act / Assert: читання
    assert client.get(f'/api/v1/cars/{car["id"]}').status_code == 200

    # Act / Assert: часткове оновлення не чіпає інші поля
    patched = client.patch(f'/api/v1/cars/{car["id"]}', json={'price': 23900})
    assert patched.status_code == 200
    assert patched.get_json()['price'] == 23900
    assert patched.get_json()['brand'] == 'Toyota'

    # Act / Assert: видалення, а потім 404
    assert client.delete(f'/api/v1/cars/{car["id"]}').status_code == 204
    assert_json_error(client.get(f'/api/v1/cars/{car["id"]}'), 404)


@pytest.mark.parametrize('year', [1950, 2100])
def test_car_year_boundary_values_are_accepted(client, year):
    # Arrange
    payload = {**CAR, 'year': year}
    # Act
    response = client.post('/api/v1/cars', json=payload)
    # Assert
    assert response.status_code == 201
    assert response.get_json()['year'] == year


@pytest.mark.parametrize('payload', [
    pytest.param({**CAR, 'price': 0}, id='ціна 0'),
    pytest.param({**CAR, 'price': -1}, id='ціна від\'ємна'),
    pytest.param({**CAR, 'year': 1949}, id='рік 1949'),
    pytest.param({**CAR, 'year': 2101}, id='рік 2101'),
    pytest.param({**CAR, 'year': '2022'}, id='рік рядком'),
    pytest.param({**CAR, 'fuel': 'Вода'}, id='невідоме пальне'),
    pytest.param({**CAR, 'color': 'red'}, id='невідоме поле'),
    pytest.param({key: value for key, value in CAR.items() if key != 'price'}, id='немає price'),
])
def test_car_invalid_payload_returns_400_and_saves_nothing(client, payload):
    # Arrange: payload з параметрів
    # Act
    response = client.post('/api/v1/cars', json=payload)
    # Assert
    assert_json_error(response, 400)
    assert client.get('/api/v1/cars').get_json() == []


def test_car_patch_with_empty_body_returns_400(seeded_client):
    # Arrange / Act
    response = seeded_client.patch('/api/v1/cars/1', json={})
    # Assert
    assert_json_error(response, 400)


def test_unknown_car_returns_404(client):
    # Arrange / Act
    response = client.get('/api/v1/cars/9999')
    # Assert
    assert_json_error(response, 404)


# ==================================================================== замовлення (seed)

@pytest.mark.parametrize('quantity', [1, 2, 5])
def test_order_total_is_price_times_quantity(seeded_client, quantity):
    # Arrange: ціну авто №1 беремо з API, а не з голови
    price = seeded_client.get('/api/v1/cars/1').get_json()['price']
    payload = {**ORDER, 'items': [{'car_id': 1, 'quantity': quantity}]}
    # Act
    response = seeded_client.post('/api/v1/orders', json=payload)
    # Assert
    order = response.get_json()
    assert response.status_code == 201
    assert order['status'] == 'Нове'
    assert order['total_price'] == pytest.approx(price * quantity)
    assert order['items_count'] == quantity


@pytest.mark.parametrize('quantity', [0, 6, -1])
def test_order_with_invalid_quantity_returns_400(seeded_client, quantity):
    # Arrange
    payload = {**ORDER, 'items': [{'car_id': 1, 'quantity': quantity}]}
    # Act
    response = seeded_client.post('/api/v1/orders', json=payload)
    # Assert
    assert_json_error(response, 400)


def test_order_for_unknown_car_returns_400(seeded_client):
    # Arrange
    payload = {**ORDER, 'items': [{'car_id': 9999, 'quantity': 1}]}
    # Act
    response = seeded_client.post('/api/v1/orders', json=payload)
    # Assert
    assert_json_error(response, 400)


def test_order_for_out_of_stock_car_returns_409(seeded_client):
    # Arrange: знімаємо авто з наявності
    assert seeded_client.patch('/api/v1/cars/1', json={'in_stock': False}).status_code == 200
    # Act
    response = seeded_client.post('/api/v1/orders', json=ORDER)
    # Assert
    assert_json_error(response, 409)


def test_car_that_is_in_an_order_cannot_be_deleted(seeded_client):
    # Arrange: авто із замовлення, яке створив seed
    first_order = seeded_client.get('/api/v1/orders').get_json()[0]
    car_id = first_order['items'][0]['car_id']
    # Act
    response = seeded_client.delete(f'/api/v1/cars/{car_id}')
    # Assert
    assert_json_error(response, 409)


def test_order_status_can_be_changed_to_a_valid_value(seeded_client):
    # Arrange
    order_id = seeded_client.get('/api/v1/orders').get_json()[0]['id']
    # Act
    response = seeded_client.patch(f'/api/v1/orders/{order_id}/status', json={'status': 'Виконане'})
    # Assert
    assert response.status_code == 200
    assert response.get_json()['status'] == 'Виконане'


@pytest.mark.parametrize('order_id, status, expected_code', [
    (None, 'Невідомий', 400),   # None означає «існуючий id із seed»
    (9999, 'Нове', 404),
])
def test_order_status_errors(seeded_client, order_id, status, expected_code):
    # Arrange
    if order_id is None:
        order_id = seeded_client.get('/api/v1/orders').get_json()[0]['id']
    # Act
    response = seeded_client.patch(f'/api/v1/orders/{order_id}/status', json={'status': status})
    # Assert
    assert_json_error(response, expected_code)


# ========================================================= API v2: пошук і пагінація

@pytest.mark.parametrize('page, per_page', [(1, 10), (1, 4), (3, 4), (4, 4), (1, 50), (2, 9)])
def test_v2_pagination_metadata(seeded_client, page, per_page):
    # Arrange
    total = len(seed_data.CARS)
    expected_items = max(0, min(per_page, total - (page - 1) * per_page))
    # Act
    response = seeded_client.get(f'/api/v2/cars?page={page}&per_page={per_page}')
    # Assert
    body = response.get_json()
    assert response.status_code == 200
    assert body['total'] == total
    assert body['pages'] == max(1, math.ceil(total / per_page))
    assert len(body['items']) == expected_items


def test_v2_search_by_brand_finds_two_toyotas(seeded_client):
    # Arrange / Act
    response = seeded_client.get('/api/v2/cars?q=toyota&sort=price_desc')
    # Assert
    prices = [car['price'] for car in response.get_json()['items']]
    assert response.status_code == 200
    assert len(prices) == 2
    assert prices == sorted(prices, reverse=True)


def test_v2_search_without_matches_returns_empty_page_not_404(seeded_client):
    # Arrange / Act
    response = seeded_client.get('/api/v2/cars?q=zzzzzz')
    # Assert
    assert response.status_code == 200
    assert response.get_json()['total'] == 0
    assert response.get_json()['items'] == []


@pytest.mark.parametrize('query', [
    'per_page=abc', 'per_page=0', 'per_page=51', 'page=0', 'sort=bad',
    'price_min=10&price_max=5', 'fuel=Вода', 'in_stock=maybe',
])
def test_v2_bad_query_parameters_return_400(seeded_client, query):
    # Arrange / Act
    response = seeded_client.get(f'/api/v2/cars?{query}')
    # Assert
    assert_json_error(response, 400)


# ================================================================ формат помилок і сайт

def test_unknown_api_path_returns_json_404(client):
    # Arrange / Act
    response = client.get('/api/v1/nothing')
    # Assert
    assert_json_error(response, 404)


def test_wrong_http_method_returns_json_405(client):
    # Arrange / Act
    response = client.delete('/api/v1/orders/1')
    # Assert
    assert_json_error(response, 405)


def test_unknown_site_page_returns_html_404(client):
    # Arrange / Act
    response = client.get('/no-such-page')
    # Assert: для сайту помилка - HTML-сторінка, а не JSON
    assert response.status_code == 404
    assert 'text/html' in response.content_type


# ===================================================== форма сайту -> БД -> API (наскрізно)

def test_contact_form_saves_feedback_that_api_returns(client):
    # Arrange
    form = {'name': 'Тест', 'email': 'test@example.com', 'message': 'Перевірка форми'}
    # Act
    response = client.post('/contact', data=form)
    listing = client.get('/api/v1/feedback').get_json()
    # Assert: PRG-redirect і запис видно через API
    assert response.status_code == 302
    assert [item['name'] for item in listing] == ['Тест']


def test_contact_form_with_invalid_data_saves_nothing(client):
    # Arrange
    form = {'name': '', 'email': 'bad', 'message': ''}
    # Act
    response = client.post('/contact', data=form)
    # Assert
    assert response.status_code == 400
    assert client.get('/api/v1/feedback').get_json() == []
