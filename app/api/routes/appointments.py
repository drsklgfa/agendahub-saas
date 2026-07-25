from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.dependencies import get_current_user, get_db, require_roles
from app.application.schemas import (
    AppointmentCancelIn,
    AppointmentCreateIn,
    AppointmentOut,
    AppointmentStatusUpdateIn,
    AvailabilityOut,
    PaginatedAppointmentsOut,
)
from app.application.services import (
    appointment_to_out,
    cancel_appointment,
    create_appointment,
    get_availability,
    update_appointment_status,
)
from app.core.exceptions import ForbiddenError, NotFoundError
from app.domain.enums import AppointmentStatus, UserRole
from app.infrastructure.models import Appointment, ProfessionalProfile, Tenant, User

router = APIRouter(prefix="/appointments", tags=["Appointments"])


def appointment_query(db: Session, tenant_id: str):
    return (
        db.query(Appointment)
        .options(
            joinedload(Appointment.customer),
            joinedload(Appointment.professional).joinedload(ProfessionalProfile.user),
            joinedload(Appointment.service),
        )
        .filter(Appointment.tenant_id == tenant_id)
    )


@router.get("/availability", response_model=AvailabilityOut)
def availability(
    professional_id: str,
    service_id: str,
    target_date: date = Query(alias="date"),
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> AvailabilityOut:
    tenant = db.query(Tenant).filter(Tenant.id == actor.tenant_id).one()
    return get_availability(
        db,
        tenant=tenant,
        professional_id=professional_id,
        service_id=service_id,
        target_date=target_date,
    )


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def add_appointment(
    payload: AppointmentCreateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> AppointmentOut:
    return appointment_to_out(create_appointment(db, actor=actor, payload=payload))


@router.get("", response_model=PaginatedAppointmentsOut)
def list_appointments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    appointment_status: AppointmentStatus | None = Query(default=None, alias="status"),
    professional_id: str | None = None,
    customer_id: str | None = None,
    start_from: datetime | None = None,
    start_to: datetime | None = None,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> PaginatedAppointmentsOut:
    query = appointment_query(db, actor.tenant_id)
    if actor.role == UserRole.CUSTOMER.value:
        query = query.filter(Appointment.customer_id == actor.id)
    elif actor.role == UserRole.PROFESSIONAL.value:
        profile = db.query(ProfessionalProfile).filter(ProfessionalProfile.user_id == actor.id).first()
        if profile is None:
            raise ForbiddenError("Professional profile not found")
        query = query.filter(Appointment.professional_id == profile.id)
    if appointment_status:
        query = query.filter(Appointment.status == appointment_status.value)
    if professional_id:
        query = query.filter(Appointment.professional_id == professional_id)
    if customer_id:
        query = query.filter(Appointment.customer_id == customer_id)
    if start_from:
        query = query.filter(Appointment.start_at >= start_from)
    if start_to:
        query = query.filter(Appointment.start_at < start_to)

    total = query.count()
    items = query.order_by(Appointment.start_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedAppointmentsOut(
        items=[appointment_to_out(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/{appointment_id}", response_model=AppointmentOut)
def get_appointment(
    appointment_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> AppointmentOut:
    appointment = appointment_query(db, actor.tenant_id).filter(Appointment.id == appointment_id).first()
    if appointment is None:
        raise NotFoundError("Appointment not found")
    if actor.role == UserRole.CUSTOMER.value and appointment.customer_id != actor.id:
        raise NotFoundError("Appointment not found")
    if actor.role == UserRole.PROFESSIONAL.value and appointment.professional.user_id != actor.id:
        raise NotFoundError("Appointment not found")
    return appointment_to_out(appointment)


@router.post("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel(
    appointment_id: str,
    payload: AppointmentCancelIn,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> AppointmentOut:
    return appointment_to_out(cancel_appointment(db, actor=actor, appointment_id=appointment_id, reason=payload.reason))


@router.patch("/{appointment_id}/status", response_model=AppointmentOut)
def change_status(
    appointment_id: str,
    payload: AppointmentStatusUpdateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value, UserRole.PROFESSIONAL.value)),
) -> AppointmentOut:
    return appointment_to_out(
        update_appointment_status(
            db,
            actor=actor,
            appointment_id=appointment_id,
            new_status=payload.status,
        )
    )
