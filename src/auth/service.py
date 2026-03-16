from datetime import UTC, datetime, timedelta

from jose import jwt
from passlib.context import CryptContext

from src.auth.config import auth_settings
from src.auth.constants import ALGORITHM

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict) -> str:
    payload = data.copy()
    payload["exp"] = datetime.now(UTC) + timedelta(minutes=auth_settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode(payload, auth_settings.SECRET_KEY, algorithm=ALGORITHM)
