"""Unit-тести логіки магазину (ЛР7), яку ми ВИНЕСЛИ з маршрутів у окремі функції:
clamp_quantity, validate_checkout, is_safe_redirect (див. крок рефакторингу в TESTING.md).

Якщо рефакторинг ще не зроблено, файл просто пропускається (skip), а не ламає pytest.
"""
import pytest

import routes.shop as shop

pytestmark = [
    pytest.mark.unit,
    pytest.mark.skipif(
        not all(hasattr(shop, name) for name in ('clamp_quantity', 'validate_checkout', 'is_safe_redirect')),
        reason='у routes/shop.py ще немає clamp_quantity / validate_checkout / is_safe_redirect',
    ),
]

VALID_CHECKOUT = {'customer_name': 'Покупець', 'email': 'buyer@example.com',
                  'phone': '+380 67 000 00 00', 'comment': ''}


# ------------------------------------------------------------- clamp_quantity (кількість у кошику)

@pytest.mark.parametrize('raw, expected', [
    ('3', 3), (3, 3), ('1', 1), (' 4 ', 4),
    ('0', 0), ('-5', 0), (-1, 0),
    ('5', 5), ('6', 5), ('999999999999', 5), (10 ** 12, 5),
    ('abc', 1), ('', 1), (None, 1), ('2.5', 1),
])
def test_clamp_quantity(raw, expected):
    # Arrange: raw з параметрів, максимум = 5
    # Act
    result = shop.clamp_quantity(raw)
    # Assert
    assert result == expected


def test_clamp_quantity_respects_custom_maximum():
    # Arrange / Act
    result = shop.clamp_quantity(10, maximum=3)
    # Assert
    assert result == 3


# ----------------------------------------------------------- validate_checkout (оформлення замовлення)

def test_checkout_valid_form_has_no_errors():
    # Arrange
    form = dict(VALID_CHECKOUT)
    # Act
    errors = shop.validate_checkout(form, cart_is_empty=False)
    # Assert
    assert errors == []


def test_checkout_empty_cart_is_an_error():
    # Arrange
    form = dict(VALID_CHECKOUT)
    # Act
    errors = shop.validate_checkout(form, cart_is_empty=True)
    # Assert
    assert errors == ['Кошик порожній.']


def test_checkout_everything_wrong_gives_four_errors():
    # Arrange
    form = {'customer_name': '', 'email': 'bad', 'phone': '123', 'comment': ''}
    # Act
    errors = shop.validate_checkout(form, cart_is_empty=True)
    # Assert
    assert len(errors) == 4


@pytest.mark.parametrize('phone, ok', [
    ('+380 67 000 00 00', True), ('0670000000', True), ('1' * 10, True), ('1' * 20, True),
    ('1' * 9, False), ('1' * 21, False), ('', False), ('телефон', False),
])
def test_checkout_phone_boundaries(phone, ok):
    # Arrange
    form = {**VALID_CHECKOUT, 'phone': phone}
    # Act
    errors = shop.validate_checkout(form, cart_is_empty=False)
    # Assert
    assert (errors == []) is ok


# ---------------------------------------------------------- is_safe_redirect (захист від open redirect)

@pytest.mark.parametrize('url, expected', [
    ('/', True), ('/shop', True), ('/shop?fuel=Електро&sort=price_asc', True),
    ('', False), (None, False), ('shop', False), (' /shop', False),
    ('//evil.com', False), ('https://evil.com', False), ('http://evil.com/shop', False),
    ('javascript:alert(1)', False), ('/\\evil.com', False),
])
def test_is_safe_redirect(url, expected):
    # Arrange: url з параметрів
    # Act
    result = shop.is_safe_redirect(url)
    # Assert
    assert result is expected
