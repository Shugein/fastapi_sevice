"""
Юнит-тесты для src/links/service.py

generate_code — хороший кандидат для юнит-теста:
у неё чёткий контракт (длина, алфавит, случайность),
и её легко проверить без каких-либо зависимостей.
"""

import string

from src.links.service import generate_code


def test_generate_code_default_length():
    """По умолчанию длина кода — 6 символов."""
    code = generate_code()
    assert len(code) == 6


def test_generate_code_custom_length():
    """Кастомная длина передаётся через параметр length."""
    assert len(generate_code(length=4)) == 4
    assert len(generate_code(length=12)) == 12


def test_generate_code_only_alphanumeric():
    """
    Код должен содержать только буквы (a-z, A-Z) и цифры (0-9).

    Это важно: короткий код будет частью URL,
    значит спецсимволы вроде '/' или '?' недопустимы.
    """
    allowed = set(string.ascii_letters + string.digits)
    for _ in range(50):
        code = generate_code()
        assert set(code).issubset(allowed), f"Недопустимые символы в коде: {code}"


def test_generate_code_produces_different_values():
    """
    Генератор должен давать разные коды при каждом вызове.

    Строгой гарантии нет (коды случайные), но при 100 вызовах
    вероятность получить одинаковые все коды практически нулевая.
    Если тест упадёт — значит генератор явно сломан.
    """
    codes = {generate_code() for _ in range(100)}
    assert len(codes) > 1
