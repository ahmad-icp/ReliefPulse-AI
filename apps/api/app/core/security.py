from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_token(user_id: UUID, roles: list[str]) -> str:
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode(
        {"sub": str(user_id), "roles": roles, "exp": expires},
        settings.secret_key,
        algorithm="HS256",
    )


def decode_token(token: str) -> dict[str, object]:
    return jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
