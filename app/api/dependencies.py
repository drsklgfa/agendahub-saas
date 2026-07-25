from __future__ import annotations

from collections.abc import Callable, Generator

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.infrastructure.models import Tenant, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_db(request: Request) -> Generator[Session]:
    session = request.app.state.database.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Bearer token was not provided")

    settings = request.app.state.settings
    try:
        payload = decode_access_token(
            credentials.credentials,
            secret=settings.jwt_secret,
            issuer=settings.jwt_issuer,
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired access token") from exc

    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type")

    user = (
        db.query(User)
        .join(Tenant, Tenant.id == User.tenant_id)
        .filter(
            User.id == payload.get("sub"),
            User.tenant_id == payload.get("tenant_id"),
            User.active.is_(True),
            Tenant.active.is_(True),
        )
        .first()
    )
    if user is None:
        raise UnauthorizedError("User or tenant is inactive")
    return user


def require_roles(*roles: str) -> Callable:
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError()
        return user

    return dependency
