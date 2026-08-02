from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.errors import DomainError
from app.core.security import decode_token
from app.models import User

bearer = HTTPBearer(auto_error=False)
Session = Annotated[AsyncSession, Depends(get_session)]


async def current_user(
    session: Session, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    if credentials is None:
        raise DomainError("AUTHENTICATION_REQUIRED", "Authentication is required", 401)
    try:
        payload = decode_token(credentials.credentials)
        user_id = UUID(str(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise DomainError(
            "INVALID_TOKEN", "Authentication token is invalid or expired", 401
        ) from exc
    user = await session.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise DomainError("INVALID_TOKEN", "Authentication token is invalid or expired", 401)
    return user


def require_roles(*allowed: str):
    async def check(user: Annotated[User, Depends(current_user)]) -> User:
        if not ({role.name for role in user.roles} & set(allowed)):
            raise DomainError("FORBIDDEN", "You do not have permission for this operation", 403)
        return user

    return check


Coordinator = Annotated[User, Depends(require_roles("administrator", "coordinator"))]
OperationsUser = Annotated[
    User, Depends(require_roles("administrator", "coordinator", "field_responder"))
]
