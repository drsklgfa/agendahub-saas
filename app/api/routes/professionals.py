from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.dependencies import get_current_user, get_db, require_roles
from app.application.schemas import (
    ProfessionalCreateIn,
    ProfessionalOut,
    ProfessionalUpdateIn,
    ScheduleBlockCreateIn,
    ScheduleBlockOut,
    SetWorkingHoursIn,
    WorkingHourOut,
)
from app.application.services import add_audit, create_professional, professional_to_out
from app.core.exceptions import NotFoundError
from app.domain.enums import UserRole
from app.infrastructure.models import (
    ProfessionalProfile,
    ProfessionalService,
    ScheduleBlock,
    Service,
    User,
    WorkingHour,
)

router = APIRouter(prefix="/professionals", tags=["Professionals"])


def load_profile(db: Session, tenant_id: str, professional_id: str) -> ProfessionalProfile:
    profile = (
        db.query(ProfessionalProfile)
        .options(
            joinedload(ProfessionalProfile.user),
            joinedload(ProfessionalProfile.services).joinedload(ProfessionalService.service),
            joinedload(ProfessionalProfile.working_hours),
        )
        .filter(ProfessionalProfile.id == professional_id, ProfessionalProfile.tenant_id == tenant_id)
        .first()
    )
    if profile is None:
        raise NotFoundError("Professional not found")
    return profile


@router.get("", response_model=list[ProfessionalOut])
def list_professionals(
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> list[ProfessionalOut]:
    query = (
        db.query(ProfessionalProfile)
        .options(
            joinedload(ProfessionalProfile.user),
            joinedload(ProfessionalProfile.services).joinedload(ProfessionalService.service),
            joinedload(ProfessionalProfile.working_hours),
        )
        .filter(ProfessionalProfile.tenant_id == actor.tenant_id)
    )
    if not include_inactive or actor.role == UserRole.CUSTOMER.value:
        query = query.filter(ProfessionalProfile.active.is_(True))
    return [professional_to_out(item) for item in query.order_by(ProfessionalProfile.created_at).all()]


@router.post("", response_model=ProfessionalOut, status_code=status.HTTP_201_CREATED)
def add_professional(
    payload: ProfessionalCreateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
) -> ProfessionalOut:
    profile = create_professional(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        payload=payload,
    )
    return professional_to_out(profile)


@router.get("/{professional_id}", response_model=ProfessionalOut)
def get_professional(
    professional_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> ProfessionalOut:
    return professional_to_out(load_profile(db, actor.tenant_id, professional_id))


@router.patch("/{professional_id}", response_model=ProfessionalOut)
def update_professional(
    professional_id: str,
    payload: ProfessionalUpdateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
) -> ProfessionalOut:
    profile = load_profile(db, actor.tenant_id, professional_id)
    data = payload.model_dump(exclude_unset=True)
    if "full_name" in data:
        profile.user.full_name = data.pop("full_name")
    if "phone" in data:
        profile.user.phone = data.pop("phone")
    if "bio" in data:
        profile.bio = data.pop("bio")
    if "active" in data:
        active = data.pop("active")
        profile.active = active
        profile.user.active = active
    if "service_ids" in data:
        service_ids = set(data.pop("service_ids") or [])
        services = (
            db.query(Service)
            .filter(Service.tenant_id == actor.tenant_id, Service.id.in_(service_ids), Service.active.is_(True))
            .all()
            if service_ids
            else []
        )
        if len(services) != len(service_ids):
            raise NotFoundError("One or more services were not found")
        db.query(ProfessionalService).filter(ProfessionalService.professional_id == profile.id).delete()
        for service in services:
            db.add(ProfessionalService(professional_id=profile.id, service_id=service.id))
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="professional.updated",
        entity_type="professional",
        entity_id=profile.id,
    )
    db.commit()
    db.expire_all()
    return professional_to_out(load_profile(db, actor.tenant_id, professional_id))


@router.put("/{professional_id}/working-hours", response_model=list[WorkingHourOut])
def replace_working_hours(
    professional_id: str,
    payload: SetWorkingHoursIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value, UserRole.PROFESSIONAL.value)),
) -> list[WorkingHour]:
    profile = load_profile(db, actor.tenant_id, professional_id)
    if actor.role == UserRole.PROFESSIONAL.value and profile.user_id != actor.id:
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError()
    db.query(WorkingHour).filter(WorkingHour.professional_id == profile.id).delete()
    rows = [
        WorkingHour(
            professional_id=profile.id,
            day_of_week=item.day_of_week,
            start_time=item.start_time,
            end_time=item.end_time,
        )
        for item in payload.working_hours
    ]
    db.add_all(rows)
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="professional.working_hours_replaced",
        entity_type="professional",
        entity_id=profile.id,
    )
    db.commit()
    return (
        db.query(WorkingHour)
        .filter(WorkingHour.professional_id == profile.id)
        .order_by(WorkingHour.day_of_week, WorkingHour.start_time)
        .all()
    )


@router.post("/{professional_id}/blocks", response_model=ScheduleBlockOut, status_code=status.HTTP_201_CREATED)
def create_schedule_block(
    professional_id: str,
    payload: ScheduleBlockCreateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value, UserRole.PROFESSIONAL.value)),
) -> ScheduleBlock:
    profile = load_profile(db, actor.tenant_id, professional_id)
    if actor.role == UserRole.PROFESSIONAL.value and profile.user_id != actor.id:
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError()
    block = ScheduleBlock(
        tenant_id=actor.tenant_id,
        professional_id=profile.id,
        start_at=payload.start_at,
        end_at=payload.end_at,
        reason=payload.reason,
    )
    db.add(block)
    db.flush()
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="schedule_block.created",
        entity_type="schedule_block",
        entity_id=block.id,
    )
    db.commit()
    return block


@router.get("/{professional_id}/blocks", response_model=list[ScheduleBlockOut])
def list_schedule_blocks(
    professional_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value, UserRole.PROFESSIONAL.value)),
) -> list[ScheduleBlock]:
    profile = load_profile(db, actor.tenant_id, professional_id)
    if actor.role == UserRole.PROFESSIONAL.value and profile.user_id != actor.id:
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError()
    return (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.tenant_id == actor.tenant_id, ScheduleBlock.professional_id == profile.id)
        .order_by(ScheduleBlock.start_at.desc())
        .all()
    )


@router.delete("/{professional_id}/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule_block(
    professional_id: str,
    block_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value, UserRole.PROFESSIONAL.value)),
) -> None:
    profile = load_profile(db, actor.tenant_id, professional_id)
    if actor.role == UserRole.PROFESSIONAL.value and profile.user_id != actor.id:
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError()
    block = (
        db.query(ScheduleBlock)
        .filter(
            ScheduleBlock.id == block_id,
            ScheduleBlock.tenant_id == actor.tenant_id,
            ScheduleBlock.professional_id == profile.id,
        )
        .first()
    )
    if block is None:
        raise NotFoundError("Schedule block not found")
    db.delete(block)
    db.commit()
