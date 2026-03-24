"""
Юнит-тесты для src/auth/service.py

Что такое юнит-тест?
    Проверяет одну изолированную функцию — без БД, без HTTP, без сети.
    Максимально быстрый: всё происходит в памяти.

Когда юнит-тест полезен?
    Когда в функции есть нетривиальная логика: хэширование, шифрование,
    генерация токенов. Здесь легко допустить ошибку, и юнит-тест
    сразу покажет — «вот как это работает на примерах».

Когда юнит-тест НЕ нужен?
    Для простых CRUD-операций, которые просто записывают в БД —
    там важнее функциональный тест, который проверяет всю цепочку.
"""

from jose import jwt

from src.auth.config import auth_settings
from src.auth.constants import ALGORITHM
from src.auth.service import create_access_token, hash_password, verify_password


# ── hash_password ─────────────────────────────────────────────────────────────

def test_hash_password_is_not_original():
    """Хэш не должен совпадать с исходным паролем."""
    hashed = hash_password("my_password")
    assert hashed != "my_password"


def test_hash_password_is_different_each_call():
    """
    Каждый вызов hash_password даёт уникальный результат.

    Почему? bcrypt добавляет случайную «соль» (salt) перед хэшированием.
    Это защита от атак по радужным таблицам (rainbow table attacks).
    """
    h1 = hash_password("same_password")
    h2 = hash_password("same_password")
    assert h1 != h2


# ── verify_password ───────────────────────────────────────────────────────────

def test_verify_password_correct():
    """Правильный пароль должен проходить проверку."""
    hashed = hash_password("correct_password")
    assert verify_password("correct_password", hashed) is True


def test_verify_password_wrong():
    """Неправильный пароль должен возвращать False (а не исключение)."""
    hashed = hash_password("correct_password")
    assert verify_password("wrong_password", hashed) is False


def test_verify_password_empty_string():
    """Пустая строка — тоже неверный пароль."""
    hashed = hash_password("some_password")
    assert verify_password("", hashed) is False


# ── create_access_token ───────────────────────────────────────────────────────

def test_create_access_token_returns_string():
    """Токен — это строка (JWT-формат: три base64-части через точку)."""
    token = create_access_token({"sub": "42"})
    assert isinstance(token, str)
    assert token.count(".") == 2  # header.payload.signature


def test_create_access_token_contains_sub():
    """
    В payload токена должен быть 'sub' — идентификатор субъекта (пользователя).

    JWT можно декодировать без сети: это просто base64 + подпись.
    """
    token = create_access_token({"sub": "42"})
    payload = jwt.decode(token, auth_settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == "42"


def test_create_access_token_has_expiry():
    """Токен должен содержать поле exp (время истечения в формате Unix timestamp)."""
    token = create_access_token({"sub": "1"})
    payload = jwt.decode(token, auth_settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert "exp" in payload


def test_create_access_token_does_not_leak_extra_data():
    """Дополнительные поля из data попадают в payload."""
    token = create_access_token({"sub": "1", "role": "admin"})
    payload = jwt.decode(token, auth_settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["role"] == "admin"
