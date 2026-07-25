from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, require_roles
from app.application.schemas import UserCreateIn, UserOut
from app.application.services import create_user
from app.domain.enums import UserRole
from app.infrastructure.models import User

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserOut])
def list_users(
    role: UserRole | None = Query(default=None),
    active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
) -> list[User]:
    query = db.query(User).filter(User.tenant_id == actor.tenant_id)
    if role:
        query = query.filter(User.role == role.value)
    if active is not None:
        query = query.filter(User.active == active)
    return query.order_by(User.full_name).all()


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def add_user(
    payload: UserCreateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
) -> User:
    return create_user(db, tenant_id=actor.tenant_id, actor_user_id=actor.id, payload=payload)
