"""Юнит-тесты для src/links/service.py — генерация short_code."""

import string

from src.links.service import generate_code


def test_generate_code_default_length():
    assert len(generate_code()) == 6


def test_generate_code_custom_length():
    assert len(generate_code(length=4)) == 4
    assert len(generate_code(length=12)) == 12


def test_generate_code_only_alphanumeric():
    """Код используется в URL — спецсимволы недопустимы."""
    allowed = set(string.ascii_letters + string.digits)
    for _ in range(50):
        assert set(generate_code()).issubset(allowed)


def test_generate_code_produces_different_values():
    """100 вызовов должны дать больше одного уникального значения."""
    codes = {generate_code() for _ in range(100)}
    assert len(codes) > 1
