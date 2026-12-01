"""Unit-тести валідаторів (ЛР7).

Усі функції тут «чисті»: приймають дані й повертають результат (або кидають ApiError).
Тому тести не потребують ні бази даних, ні Flask-запиту, ні мережі й виконуються миттєво.
Кожен тест оформлено за схемою AAA: Arrange (підготовка), Act (виклик), Assert (перевірка).
"""
import pytest

from routes.api_common import ApiError, validate_car, validate_order, validate_status
from routes.api_common import validate_feedback as validate_api_feedback
from routes.feedback import validate_feedback as validate_feedback_form

pytestmark = pytest.mark.unit

VALID_FORM = {'name': 'Олена', 'email': 'olena@example.com', 'message': 'Чудовий сайт!'}
VALID_CAR = {'brand': 'Toyota', 'name': 'Corolla', 'body_type': 'Седан', 'fuel': 'Бензин',
             'transmission': 'Автомат', 'year': 2022, 'price': 24500}
VALID_ORDER = {'customer_name': 'Іван Петренко', 'email': 'ivan@example.com',
               'phone': '+380 67 123 45 67', 'items': [{'car_id': 1, 'quantity': 2}]}


def error_fields(excinfo):
    """Імена полів, які API назвав у details помилки 400."""
    return {item['field'] for item in excinfo.value.details}


# ============================================================ форма «Зворотний зв'язок»
# routes/feedback.py::validate_feedback(form) -> список текстів помилок


def test_form_valid_data_has_no_errors():
    # Arrange
    form = dict(VALID_FORM)
    # Act
    errors = validate_feedback_form(form)
    # Assert
    assert errors == []


def test_form_empty_fields_give_three_errors():
    # Arrange
    form = {'name': '', 'email': '', 'message': ''}
    # Act
    errors = validate_feedback_form(form)
    # Assert
    assert errors == ["Вкажіть ім'я.", 'Вкажіть коректний email.',
                      'Повідомлення має містити щонайменше 5 символів.']


@pytest.mark.parametrize('name, expected', [
    pytest.param('', ["Вкажіть ім'я."], id='порожнє'),
    pytest.param('А', [], id='1 символ'),
    pytest.param('А' * 100, [], id='рівно 100'),
    pytest.param('А' * 101, ["Ім'я задовге (до 100 символів)."], id='101 символ'),
])
def test_form_name_boundaries(name, expected):
    # Arrange
    form = {**VALID_FORM, 'name': name}
    # Act
    errors = validate_feedback_form(form)
    # Assert
    assert errors == expected


@pytest.mark.parametrize('email', [
    '', 'plain', 'a@b', '@b.c', 'a@.c', 'a b@c.d', 'a@b.', 'a@@b.c',
])
def test_form_invalid_email_is_rejected(email):
    # Arrange
    form = {**VALID_FORM, 'email': email}
    # Act
    errors = validate_feedback_form(form)
    # Assert
    assert errors == ['Вкажіть коректний email.']


@pytest.mark.parametrize('email', ['a@b.c', 'user.name+tag@mail.example.com'])
def test_form_valid_email_is_accepted(email):
    # Arrange
    form = {**VALID_FORM, 'email': email}
    # Act
    errors = validate_feedback_form(form)
    # Assert
    assert errors == []


@pytest.mark.parametrize('length, expected_errors', [
    (0, 1), (4, 1), (5, 0), (6, 0), (2000, 0), (2001, 1),
])
def test_form_message_length_boundaries(length, expected_errors):
    # Arrange
    form = {**VALID_FORM, 'message': 'x' * length}
    # Act
    errors = validate_feedback_form(form)
    # Assert
    assert len(errors) == expected_errors


# ====================================================== API: відгуки (api_common)
# validate_feedback(data) -> очищені дані або ApiError(400) з details


def test_api_feedback_returns_stripped_values():
    # Arrange
    data = {'name': '  Олена ', 'email': ' olena@example.com ', 'message': '  Чудовий сайт!  '}
    # Act
    clean = validate_api_feedback(data)
    # Assert
    assert clean == {'name': 'Олена', 'email': 'olena@example.com', 'message': 'Чудовий сайт!'}


@pytest.mark.parametrize('payload, bad_fields', [
    pytest.param({}, {'name', 'email', 'message'}, id='порожній об\'єкт'),
    pytest.param({**VALID_FORM, 'name': None}, {'name'}, id='name=None'),
    pytest.param({**VALID_FORM, 'name': 123}, {'name'}, id='name не рядок'),
    pytest.param({**VALID_FORM, 'name': '   '}, {'name'}, id='name з пробілів'),
    pytest.param({**VALID_FORM, 'name': 'А' * 101}, {'name'}, id='name 101 символ'),
    pytest.param({**VALID_FORM, 'email': None}, {'email'}, id='email=None'),
    pytest.param({**VALID_FORM, 'email': 'no-at-sign'}, {'email'}, id='email без @'),
    pytest.param({**VALID_FORM, 'message': 'abcd'}, {'message'}, id='message 4 символи'),
    pytest.param({**VALID_FORM, 'message': '  abcd  '}, {'message'}, id='message 4 після trim'),
    pytest.param({**VALID_FORM, 'message': 'a' * 2001}, {'message'}, id='message 2001'),
    pytest.param({**VALID_FORM, 'message': None}, {'message'}, id='message=None'),
    pytest.param({**VALID_FORM, 'hack': 1}, {'hack'}, id='невідоме поле'),
])
def test_api_feedback_invalid_payload_raises_400(payload, bad_fields):
    # Arrange: payload з параметрів
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_api_feedback(payload)
    # Assert
    assert excinfo.value.status_code == 400
    assert error_fields(excinfo) == bad_fields


@pytest.mark.parametrize('name_len, message_len', [(1, 5), (100, 2000)])
def test_api_feedback_boundary_lengths_are_valid(name_len, message_len):
    # Arrange
    data = {**VALID_FORM, 'name': 'А' * name_len, 'message': 'x' * message_len}
    # Act
    clean = validate_api_feedback(data)
    # Assert
    assert len(clean['name']) == name_len
    assert len(clean['message']) == message_len


# ============================================================== API: автомобілі


def test_car_valid_data_is_returned_clean():
    # Arrange
    data = {**VALID_CAR, 'brand': '  Toyota  '}
    # Act
    clean = validate_car(data)
    # Assert
    assert clean == VALID_CAR


@pytest.mark.parametrize('year, ok', [
    (1950, True), (2100, True), (2022, True),
    (1949, False), (2101, False), (0, False), (-2022, False),
    ('2022', False), (2022.0, False), (True, False), (None, False),
])
def test_car_year_boundaries(year, ok):
    # Arrange
    data = {**VALID_CAR, 'year': year}
    # Act / Assert
    if ok:
        assert validate_car(data)['year'] == year
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_car(data)
        assert error_fields(excinfo) == {'year'}


@pytest.mark.parametrize('price, ok', [
    (0.01, True), (1, True), (24500.5, True), (10 ** 12, True),
    (0, False), (-1, False), (-0.01, False), ('100', False), (None, False),
    (True, False), (float('nan'), False), (float('inf'), False),
])
def test_car_price_boundaries(price, ok):
    # Arrange
    data = {**VALID_CAR, 'price': price}
    # Act / Assert
    if ok:
        assert validate_car(data)['price'] == pytest.approx(price)
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_car(data)
        assert error_fields(excinfo) == {'price'}


@pytest.mark.parametrize('brand, ok', [
    ('A', True), ('A' * 100, True), ('A' * 101, False),
    ('', False), ('   ', False), (None, False), (5, False),
])
def test_car_brand_length_and_type(brand, ok):
    # Arrange
    data = {**VALID_CAR, 'brand': brand}
    # Act / Assert
    if ok:
        assert validate_car(data)['brand'] == brand
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_car(data)
        assert error_fields(excinfo) == {'brand'}


@pytest.mark.parametrize('field, bad_value', [
    ('fuel', 'Вода'), ('fuel', 'бензин'), ('fuel', None),
    ('body_type', 'Танк'), ('transmission', 'Робот'),
])
def test_car_value_outside_allowed_list_is_rejected(field, bad_value):
    # Arrange
    data = {**VALID_CAR, field: bad_value}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_car(data)
    # Assert
    assert error_fields(excinfo) == {field}


@pytest.mark.parametrize('field', ['brand', 'name', 'body_type', 'fuel', 'transmission', 'year', 'price'])
def test_car_missing_required_field_is_reported(field):
    # Arrange
    data = {key: value for key, value in VALID_CAR.items() if key != field}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_car(data)
    # Assert
    assert error_fields(excinfo) == {field}


@pytest.mark.parametrize('value, ok', [(True, True), (False, True), (1, False), (0, False), ('true', False), (None, False)])
def test_car_in_stock_must_be_real_boolean(value, ok):
    # Arrange
    data = {**VALID_CAR, 'in_stock': value}
    # Act / Assert
    if ok:
        assert validate_car(data)['in_stock'] is value
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_car(data)
        assert error_fields(excinfo) == {'in_stock'}


def test_car_unknown_field_is_rejected():
    # Arrange
    data = {**VALID_CAR, 'color': 'red'}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_car(data)
    # Assert
    assert error_fields(excinfo) == {'color'}


def test_car_partial_update_accepts_single_field():
    # Arrange
    data = {'price': 100}
    # Act
    clean = validate_car(data, partial=True)
    # Assert
    assert clean == {'price': 100.0}


def test_car_partial_update_with_empty_body_is_error():
    # Arrange
    data = {}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_car(data, partial=True)
    # Assert
    assert error_fields(excinfo) == {'body'}


def test_car_error_collects_all_problems_at_once():
    # Arrange: одразу три помилки
    data = {**VALID_CAR, 'year': 1900, 'price': -5, 'fuel': 'Вода'}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_car(data)
    # Assert
    assert error_fields(excinfo) == {'year', 'price', 'fuel'}


# ============================================================= API: замовлення


def test_order_valid_data_is_normalized():
    # Arrange
    data = {**VALID_ORDER, 'email': '  Ivan@Example.COM ', 'customer_name': ' Іван '}
    # Act
    clean = validate_order(data)
    # Assert
    assert clean['email'] == 'ivan@example.com'
    assert clean['customer_name'] == 'Іван'
    assert clean['comment'] == ''
    assert clean['cart'] == {1: 2}


@pytest.mark.parametrize('phone, ok', [
    ('+380 67 123 45 67', True), ('0671234567', True), ('+380 (67) 123-45-67', True),
    ('1' * 10, True), ('1' * 20, True),
    ('1' * 9, False), ('1' * 21, False), ('12345', False), ('', False), ('abc', False), (None, False),
])
def test_order_phone_boundaries(phone, ok):
    # Arrange
    data = {**VALID_ORDER, 'phone': phone}
    # Act / Assert
    if ok:
        assert validate_order(data)['phone'] == phone
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_order(data)
        assert error_fields(excinfo) == {'phone'}


@pytest.mark.parametrize('quantity, ok', [
    (1, True), (5, True),
    (0, False), (6, False), (-1, False), (10 ** 9, False),
    ('1', False), (None, False), (True, False), (1.0, False),
])
def test_order_quantity_boundaries(quantity, ok):
    # Arrange
    data = {**VALID_ORDER, 'items': [{'car_id': 1, 'quantity': quantity}]}
    # Act / Assert
    if ok:
        assert validate_order(data)['cart'] == {1: quantity}
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_order(data)
        assert error_fields(excinfo) == {'items[0].quantity'}


@pytest.mark.parametrize('car_id', [0, -1, '1', None, True, 1.5])
def test_order_invalid_car_id_is_rejected(car_id):
    # Arrange
    data = {**VALID_ORDER, 'items': [{'car_id': car_id, 'quantity': 1}]}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_order(data)
    # Assert
    assert error_fields(excinfo) == {'items[0].car_id'}


@pytest.mark.parametrize('items', [None, [], 'x', {}, 0])
def test_order_items_must_be_non_empty_list(items):
    # Arrange
    data = {**VALID_ORDER, 'items': items}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_order(data)
    # Assert
    assert error_fields(excinfo) == {'items'}


@pytest.mark.parametrize('count, ok', [(20, True), (21, False)])
def test_order_maximum_number_of_positions(count, ok):
    # Arrange: різні авто, по одній штуці
    data = {**VALID_ORDER, 'items': [{'car_id': i, 'quantity': 1} for i in range(1, count + 1)]}
    # Act / Assert
    if ok:
        assert len(validate_order(data)['cart']) == count
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_order(data)
        assert error_fields(excinfo) == {'items'}


def test_order_same_car_twice_sums_quantities():
    # Arrange
    data = {**VALID_ORDER, 'items': [{'car_id': 1, 'quantity': 2}, {'car_id': 1, 'quantity': 3}]}
    # Act
    clean = validate_order(data)
    # Assert: 2 + 3 = 5 - рівно межа
    assert clean['cart'] == {1: 5}


def test_order_same_car_over_limit_is_rejected():
    # Arrange: 3 + 3 = 6 > 5
    data = {**VALID_ORDER, 'items': [{'car_id': 1, 'quantity': 3}, {'car_id': 1, 'quantity': 3}]}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_order(data)
    # Assert
    assert error_fields(excinfo) == {'items'}


def test_order_item_must_be_object():
    # Arrange
    data = {**VALID_ORDER, 'items': ['not-an-object']}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_order(data)
    # Assert
    assert error_fields(excinfo) == {'items[0]'}


@pytest.mark.parametrize('comment, ok', [(None, True), ('', True), ('x' * 1000, True), ('x' * 1001, False), (5, False)])
def test_order_comment_boundaries(comment, ok):
    # Arrange
    data = {**VALID_ORDER, 'comment': comment}
    # Act / Assert
    if ok:
        assert validate_order(data)['comment'] == (comment or '')
    else:
        with pytest.raises(ApiError) as excinfo:
            validate_order(data)
        assert error_fields(excinfo) == {'comment'}


def test_order_empty_body_reports_all_required_fields():
    # Arrange
    data = {}
    # Act
    with pytest.raises(ApiError) as excinfo:
        validate_order(data)
    # Assert
    assert error_fields(excinfo) == {'customer_name', 'email', 'phone', 'items'}


# ================================================================ статус замовлення


@pytest.mark.parametrize('status', ['Нове', 'В обробці', 'Підтверджене', 'Виконане', 'Скасоване'])
def test_status_known_values_pass(status):
    # Arrange / Act
    result = validate_status(status)
    # Assert
    assert result == status


@pytest.mark.parametrize('status', ['Невідомий', '', 'нове', None, 1])
def test_status_unknown_values_raise_400(status):
    # Arrange / Act
    with pytest.raises(ApiError) as excinfo:
        validate_status(status)
    # Assert
    assert excinfo.value.status_code == 400
    assert error_fields(excinfo) == {'status'}
