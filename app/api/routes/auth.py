from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.application.schemas import (
    LoginIn,
    LogoutIn,
    MeOut,
    RefreshIn,
    TenantOut,
    TenantRegistrationIn,
    TokenPairOut,
    UserOut,
)
from app.application.services import authenticate, register_tenant, revoke_refresh_token, rotate_refresh_token
from app.infrastructure.models import Tenant, User

router = APIRouter(prefix="/auth", tags=["Authentication"])


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/register-tenant", response_model=TokenPairOut, status_code=status.HTTP_201_CREATED)
def register_company(payload: TenantRegistrationIn, request: Request, db: Session = Depends(get_db)) -> TokenPairOut:
    return register_tenant(db, payload, request.app.state.settings, client_ip(request))


@router.post("/login", response_model=TokenPairOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenPairOut:
    return authenticate(
        db,
        tenant_slug=payload.tenant_slug,
        email=str(payload.email),
        password=payload.password,
        settings=request.app.state.settings,
        ip_address=client_ip(request),
    )


@router.post("/refresh", response_model=TokenPairOut)
def refresh(payload: RefreshIn, request: Request, db: Session = Depends(get_db)) -> TokenPairOut:
    return rotate_refresh_token(
        db,
        raw_token=payload.refresh_token,
        settings=request.app.state.settings,
        ip_address=client_ip(request),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: LogoutIn, db: Session = Depends(get_db)) -> None:
    revoke_refresh_token(db, raw_token=payload.refresh_token)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> MeOut:
    tenant = db.query(Tenant).filter(Tenant.id == user.tenant_id).one()
    return MeOut(user=UserOut.model_validate(user), tenant=TenantOut.model_validate(tenant))
