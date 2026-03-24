"""Юнит-тесты для src/auth/service.py — хэширование паролей и генерация JWT."""

from jose import jwt

from src.auth.config import auth_settings
from src.auth.constants import ALGORITHM
from src.auth.service import create_access_token, hash_password, verify_password


def test_hash_password_is_not_original():
    assert hash_password("my_password") != "my_password"


def test_hash_password_different_each_call():
    """bcrypt добавляет случайный salt при каждом вызове."""
    assert hash_password("password") != hash_password("password")


def test_verify_password_correct():
    assert verify_password("correct_password", hash_password("correct_password")) is True


def test_verify_password_wrong():
    assert verify_password("wrong", hash_password("correct_password")) is False


def test_verify_password_empty_string():
    assert verify_password("", hash_password("some_password")) is False


def test_create_access_token_returns_jwt_format():
    """JWT состоит из трёх частей, разделённых точкой: header.payload.signature."""
    token = create_access_token({"sub": "42"})
    assert isinstance(token, str)
    assert token.count(".") == 2


def test_create_access_token_contains_sub():
    token = create_access_token({"sub": "42"})
    payload = jwt.decode(token, auth_settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == "42"


def test_create_access_token_has_expiry():
    token = create_access_token({"sub": "1"})
    payload = jwt.decode(token, auth_settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert "exp" in payload


def test_create_access_token_preserves_extra_fields():
    token = create_access_token({"sub": "1", "role": "admin"})
    payload = jwt.decode(token, auth_settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["role"] == "admin"
