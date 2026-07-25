from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.dependencies import get_db
from app.application.schemas import (
    AvailabilityOut,
    PublicCustomerRegistrationIn,
    PublicProfessionalOut,
    PublicTenantOut,
    ServiceOut,
    UserOut,
)
from app.application.services import get_availability, professional_to_out
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import hash_password
from app.domain.enums import UserRole
from app.infrastructure.models import ProfessionalProfile, ProfessionalService, Service, Tenant, User

router = APIRouter(prefix="/public", tags=["Public booking"])


def get_public_tenant(db: Session, slug: str) -> Tenant:
    tenant = db.query(Tenant).filter(Tenant.slug == slug, Tenant.active.is_(True)).first()
    if tenant is None:
        raise NotFoundError("Company not found")
    return tenant


@router.get("/{tenant_slug}", response_model=PublicTenantOut)
def public_tenant(tenant_slug: str, db: Session = Depends(get_db)) -> PublicTenantOut:
    tenant = get_public_tenant(db, tenant_slug)
    services = (
        db.query(Service).filter(Service.tenant_id == tenant.id, Service.active.is_(True)).order_by(Service.name).all()
    )
    profiles = (
        db.query(ProfessionalProfile)
        .options(
            joinedload(ProfessionalProfile.user),
            joinedload(ProfessionalProfile.services).joinedload(ProfessionalService.service),
            joinedload(ProfessionalProfile.working_hours),
        )
        .filter(ProfessionalProfile.tenant_id == tenant.id, ProfessionalProfile.active.is_(True))
        .all()
    )
    return PublicTenantOut(
        name=tenant.name,
        slug=tenant.slug,
        timezone=tenant.timezone,
        services=[ServiceOut.model_validate(item) for item in services],
        professionals=[
            PublicProfessionalOut(
                id=public_profile.id,
                full_name=public_profile.full_name,
                bio=public_profile.bio,
                services=public_profile.services,
                working_hours=public_profile.working_hours,
            )
            for item in profiles
            if item.user.active
            for public_profile in [professional_to_out(item)]
        ],
    )


@router.get("/{tenant_slug}/availability", response_model=AvailabilityOut)
def public_availability(
    tenant_slug: str,
    professional_id: str,
    service_id: str,
    target_date: date = Query(alias="date"),
    db: Session = Depends(get_db),
) -> AvailabilityOut:
    tenant = get_public_tenant(db, tenant_slug)
    return get_availability(
        db,
        tenant=tenant,
        professional_id=professional_id,
        service_id=service_id,
        target_date=target_date,
    )


@router.post("/{tenant_slug}/customers", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_customer(
    tenant_slug: str,
    payload: PublicCustomerRegistrationIn,
    db: Session = Depends(get_db),
) -> User:
    tenant = get_public_tenant(db, tenant_slug)
    email = str(payload.email).strip().lower()
    if db.query(User.id).filter(User.tenant_id == tenant.id, User.email == email).first():
        raise ConflictError("Email is already registered in this company", "email_taken")
    user = User(
        tenant_id=tenant.id,
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.CUSTOMER.value,
        email_verified=True,
    )
    db.add(user)
    db.commit()
    return user
