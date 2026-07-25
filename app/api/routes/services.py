from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db, require_roles
from app.application.schemas import ServiceCreateIn, ServiceOut, ServiceUpdateIn
from app.application.services import add_audit
from app.core.exceptions import ConflictError, NotFoundError
from app.domain.enums import UserRole
from app.infrastructure.models import Service, User

router = APIRouter(prefix="/services", tags=["Services"])


@router.get("", response_model=list[ServiceOut])
def list_services(
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> list[Service]:
    query = db.query(Service).filter(Service.tenant_id == actor.tenant_id)
    if not include_inactive or actor.role == UserRole.CUSTOMER.value:
        query = query.filter(Service.active.is_(True))
    return query.order_by(Service.name).all()


@router.post("", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
) -> Service:
    service = Service(tenant_id=actor.tenant_id, **payload.model_dump())
    db.add(service)
    db.flush()
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="service.created",
        entity_type="service",
        entity_id=service.id,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A service with this name already exists", "service_name_taken") from exc
    return service


@router.get("/{service_id}", response_model=ServiceOut)
def get_service(
    service_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> Service:
    service = db.query(Service).filter(Service.id == service_id, Service.tenant_id == actor.tenant_id).first()
    if service is None:
        raise NotFoundError("Service not found")
    return service


@router.patch("/{service_id}", response_model=ServiceOut)
def update_service(
    service_id: str,
    payload: ServiceUpdateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
) -> Service:
    service = db.query(Service).filter(Service.id == service_id, Service.tenant_id == actor.tenant_id).first()
    if service is None:
        raise NotFoundError("Service not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(service, field, value)
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="service.updated",
        entity_type="service",
        entity_id=service.id,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A service with this name already exists", "service_name_taken") from exc
    return service


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_service(
    service_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
) -> None:
    service = db.query(Service).filter(Service.id == service_id, Service.tenant_id == actor.tenant_id).first()
    if service is None:
        raise NotFoundError("Service not found")
    service.active = False
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="service.deactivated",
        entity_type="service",
        entity_id=service.id,
    )
    db.commit()
