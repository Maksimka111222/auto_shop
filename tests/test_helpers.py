"""Unit-тести допоміжних функцій (ЛР7): розбір параметрів, пагінація, формат ціни, дати.

Тут теж немає БД і HTTP-запитів: у функції передаємо звичайні словники й числа.
"""
import re
from datetime import date

import pytest

import models
from app import money
from routes.api_common import (ApiError, is_int, is_number, paginate, parse_bool_arg, parse_choice_arg,
                               parse_float_arg, parse_int_arg, parse_pagination, problem)
from routes.shop import parse_price

pytestmark = pytest.mark.unit


# ------------------------------------------------------------------ parse_price (фільтр ціни)

@pytest.mark.parametrize('raw, expected', [
    ('25000', 25000.0), ('0', 0.0), ('12.5', 12.5), ('1e3', 1000.0), (' 15 ', 15.0),
    ('99999999999999999999', 1e20),
    ('-1', None), ('-0.01', None),
    ('', None), (None, None), ('abc', None), ('1,5', None), ('nan', None),
])
def test_parse_price(raw, expected):
    # Arrange: raw з параметрів
    # Act
    result = parse_price(raw)
    # Assert
    assert result == expected


# ----------------------------------------------------------------- parse_int_arg (query-параметри)

@pytest.mark.parametrize('args, expected', [
    ({}, 7), ({'page': ''}, 7), ({'page': '5'}, 5), ({'page': '1'}, 1), ({'page': '100'}, 100),
])
def test_parse_int_arg_valid_values_and_default(args, expected):
    # Arrange: default = 7, межі 1..100
    # Act
    result = parse_int_arg(args, 'page', 7, 1, 100)
    # Assert
    assert result == expected


@pytest.mark.parametrize('raw', ['0', '101', '-3', 'abc', '1.5', ' ', '1e2'])
def test_parse_int_arg_invalid_values_raise_400(raw):
    # Arrange
    args = {'page': raw}
    # Act
    with pytest.raises(ApiError) as excinfo:
        parse_int_arg(args, 'page', 1, 1, 100)
    # Assert
    assert excinfo.value.status_code == 400
    assert excinfo.value.details[0]['field'] == 'page'


@pytest.mark.parametrize('args, expected', [
    ({}, None), ({'price_min': ''}, None), ({'price_min': '0'}, 0.0), ({'price_min': '12.5'}, 12.5),
])
def test_parse_float_arg_valid(args, expected):
    # Arrange / Act
    result = parse_float_arg(args, 'price_min')
    # Assert
    assert result == expected


@pytest.mark.parametrize('raw', ['-1', 'abc', 'nan', 'inf', '-inf'])
def test_parse_float_arg_invalid_raises_400(raw):
    # Arrange
    args = {'price_min': raw}
    # Act
    with pytest.raises(ApiError) as excinfo:
        parse_float_arg(args, 'price_min')
    # Assert
    assert excinfo.value.status_code == 400


@pytest.mark.parametrize('raw, expected', [
    ('true', True), ('TRUE', True), ('1', True), ('false', False), ('False', False), ('0', False),
    (None, None), ('', None),
])
def test_parse_bool_arg_valid(raw, expected):
    # Arrange
    args = {} if raw is None else {'flag': raw}
    # Act
    result = parse_bool_arg(args, 'flag')
    # Assert
    assert result == expected


@pytest.mark.parametrize('raw', ['yes', 'no', '2', 'tru'])
def test_parse_bool_arg_invalid_raises_400(raw):
    # Arrange
    args = {'flag': raw}
    # Act
    with pytest.raises(ApiError) as excinfo:
        parse_bool_arg(args, 'flag')
    # Assert
    assert excinfo.value.status_code == 400


@pytest.mark.parametrize('args, expected', [({}, ''), ({'sort': ''}, ''), ({'sort': 'new'}, 'new'), ({'sort': 'price_asc'}, 'price_asc')])
def test_parse_choice_arg_accepts_allowed_or_empty(args, expected):
    # Arrange
    allowed = ['new', 'price_asc']
    # Act
    result = parse_choice_arg(args, 'sort', allowed)
    # Assert
    assert result == expected


@pytest.mark.parametrize('raw', ['bad', 'NEW', 'price_asc; DROP TABLE cars'])
def test_parse_choice_arg_rejects_unknown_value(raw):
    # Arrange
    args = {'sort': raw}
    # Act
    with pytest.raises(ApiError) as excinfo:
        parse_choice_arg(args, 'sort', ['new', 'price_asc'])
    # Assert
    assert excinfo.value.status_code == 400


@pytest.mark.parametrize('args, expected', [
    ({}, (1, 10)), ({'page': '3', 'per_page': '4'}, (3, 4)), ({'per_page': '50'}, (1, 50)), ({'per_page': '1'}, (1, 1)),
])
def test_parse_pagination_defaults_and_limits(args, expected):
    # Arrange / Act
    result = parse_pagination(args)
    # Assert
    assert result == expected


@pytest.mark.parametrize('args', [{'per_page': '51'}, {'per_page': '0'}, {'page': '0'}, {'page': '1000001'}])
def test_parse_pagination_out_of_range_raises_400(args):
    # Arrange / Act
    with pytest.raises(ApiError) as excinfo:
        parse_pagination(args)
    # Assert
    assert excinfo.value.status_code == 400


# ------------------------------------------------------------------------------- paginate

@pytest.mark.parametrize('total, page, per_page, expected_len, expected_pages', [
    (25, 1, 10, 10, 3), (25, 3, 10, 5, 3), (25, 4, 10, 0, 3),
    (20, 2, 10, 10, 2), (0, 1, 10, 0, 1), (3, 1, 50, 3, 1), (1, 1, 1, 1, 1),
])
def test_paginate(total, page, per_page, expected_len, expected_pages):
    # Arrange
    items = list(range(total))
    # Act
    result = paginate(items, page, per_page)
    # Assert
    assert len(result['items']) == expected_len
    assert result['total'] == total
    assert result['pages'] == expected_pages
    assert (result['page'], result['per_page']) == (page, per_page)


def test_paginate_returns_the_right_slice():
    # Arrange
    items = list(range(10))
    # Act
    result = paginate(items, page=2, per_page=3)
    # Assert
    assert result['items'] == [3, 4, 5]


# ---------------------------------------------------------------------- is_int / is_number

@pytest.mark.parametrize('value, expected', [
    (1, True), (0, True), (-5, True), (10 ** 30, True),
    (True, False), (False, False), (1.0, False), ('1', False), (None, False), ([], False),
])
def test_is_int_rejects_bool_and_non_integers(value, expected):
    # Arrange / Act
    result = is_int(value)
    # Assert
    assert result is expected


@pytest.mark.parametrize('value, expected', [
    (1, True), (0, True), (-1.5, True), (1e300, True),
    (True, False), (float('nan'), False), (float('inf'), False), ('1', False), (None, False),
])
def test_is_number_rejects_bool_nan_inf_and_strings(value, expected):
    # Arrange / Act
    result = is_number(value)
    # Assert
    assert result is expected


# ----------------------------------------------------------------- problem / ApiError

def test_problem_builds_detail_item():
    # Arrange / Act
    item = problem('email', 'потрібен коректний email')
    # Assert
    assert item == {'field': 'email', 'message': 'потрібен коректний email'}


def test_api_error_keeps_status_message_and_defaults_details():
    # Arrange / Act
    error = ApiError(404, 'Не знайдено')
    # Assert
    assert (error.status_code, error.message, error.details) == (404, 'Не знайдено', [])
    assert str(error) == 'Не знайдено'


# ------------------------------------------------------------- money (фільтр шаблонів)

@pytest.mark.parametrize('value, expected', [
    (0, '$0'), (999, '$999'), (1000, '$1 000'), (32500, '$32 500'),
    (1234567.89, '$1 234 568'), (10 ** 9, '$1 000 000 000'),
])
def test_money_formats_price_with_spaces(value, expected):
    # Arrange / Act
    result = money(value)
    # Assert
    assert result == expected


def test_money_none_is_not_supported():
    # Arrange / Act / Assert: фіксуємо поточну поведінку - None не форматується
    with pytest.raises(TypeError):
        money(None)


# --------------------------------------------------------------------- дата й час (models)

def test_today_returns_iso_date_of_today():
    # Arrange / Act
    result = models.today()
    # Assert
    assert re.fullmatch(r'\d{4}-\d{2}-\d{2}', result)
    assert result == date.today().isoformat()


def test_now_has_sortable_format():
    # Arrange / Act
    result = models.now()
    # Assert
    assert re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', result)
