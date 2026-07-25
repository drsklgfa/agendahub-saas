from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.application.schemas import (
    AppointmentCreateIn,
    AppointmentOut,
    AvailabilityOut,
    AvailabilitySlotOut,
    ProfessionalCreateIn,
    ProfessionalOut,
    ServiceOut,
    TenantRegistrationIn,
    TokenPairOut,
    UserCreateIn,
    WorkingHourOut,
)
from app.core.config import Settings
from app.core.exceptions import ConflictError, DomainError, ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.domain.enums import ACTIVE_APPOINTMENT_STATUSES, AppointmentStatus, UserRole
from app.infrastructure.models import (
    Appointment,
    AuditLog,
    OutboxEvent,
    ProfessionalProfile,
    ProfessionalService,
    RefreshToken,
    ScheduleBlock,
    Service,
    Tenant,
    User,
    WorkingHour,
)


def normalize_email(value: str) -> str:
    return value.strip().lower()


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def resolve_timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise DomainError("Invalid IANA timezone", code="invalid_timezone") from exc


def add_audit(
    db: Session,
    *,
    tenant_id: str,
    actor_user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata_json=json.dumps(metadata, ensure_ascii=False, default=str) if metadata else None,
        )
    )


def add_outbox(db: Session, *, tenant_id: str, event_type: str, payload: dict) -> None:
    db.add(
        OutboxEvent(
            tenant_id=tenant_id,
            event_type=event_type,
            payload_json=json.dumps(payload, ensure_ascii=False, default=str),
        )
    )


def issue_token_pair(
    db: Session,
    *,
    user: User,
    settings: Settings,
    ip_address: str | None,
) -> TokenPairOut:
    access_token, expires_at = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        secret=settings.jwt_secret,
        issuer=settings.jwt_issuer,
        lifetime_minutes=settings.access_token_minutes,
    )
    raw_refresh = generate_refresh_token()
    refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
        created_by_ip=ip_address,
    )
    db.add(refresh_record)
    db.flush()
    return TokenPairOut(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_at=expires_at,
    )


def register_tenant(
    db: Session,
    payload: TenantRegistrationIn,
    settings: Settings,
    ip_address: str | None,
) -> TokenPairOut:
    resolve_timezone(payload.timezone)
    if db.query(Tenant.id).filter(Tenant.slug == payload.slug).first():
        raise ConflictError("This company slug is already in use", "tenant_slug_taken")

    tenant = Tenant(name=payload.company_name, slug=payload.slug, timezone=payload.timezone)
    db.add(tenant)
    db.flush()

    user = User(
        tenant_id=tenant.id,
        email=normalize_email(str(payload.email)),
        password_hash=hash_password(payload.password),
        full_name=payload.owner_name,
        phone=payload.phone,
        role=UserRole.OWNER.value,
        email_verified=True,
    )
    db.add(user)
    db.flush()
    add_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=user.id,
        action="tenant.created",
        entity_type="tenant",
        entity_id=tenant.id,
    )
    tokens = issue_token_pair(db, user=user, settings=settings, ip_address=ip_address)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Company or owner already exists", "registration_conflict") from exc
    return tokens


def authenticate(
    db: Session,
    *,
    tenant_slug: str,
    email: str,
    password: str,
    settings: Settings,
    ip_address: str | None,
) -> TokenPairOut:
    user = (
        db.query(User)
        .join(Tenant, Tenant.id == User.tenant_id)
        .filter(
            Tenant.slug == tenant_slug,
            Tenant.active.is_(True),
            User.email == normalize_email(email),
            User.active.is_(True),
        )
        .first()
    )
    if user is None or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid company, email, or password")
    tokens = issue_token_pair(db, user=user, settings=settings, ip_address=ip_address)
    add_audit(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    return tokens


def rotate_refresh_token(
    db: Session,
    *,
    raw_token: str,
    settings: Settings,
    ip_address: str | None,
) -> TokenPairOut:
    token_hash = hash_refresh_token(raw_token)
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).with_for_update().first()
    now = datetime.now(UTC)
    if record is None or record.revoked_at is not None or ensure_utc(record.expires_at) <= now:
        raise UnauthorizedError("Invalid or expired refresh token")

    user = (
        db.query(User)
        .join(Tenant, Tenant.id == User.tenant_id)
        .filter(User.id == record.user_id, User.active.is_(True), Tenant.active.is_(True))
        .first()
    )
    if user is None:
        raise UnauthorizedError("User or tenant is inactive")

    record.revoked_at = now
    new_pair = issue_token_pair(db, user=user, settings=settings, ip_address=ip_address)
    replacement = (
        db.query(RefreshToken).filter(RefreshToken.token_hash == hash_refresh_token(new_pair.refresh_token)).first()
    )
    if replacement:
        record.replaced_by_token_id = replacement.id
    add_audit(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="auth.refresh_rotated",
        entity_type="refresh_token",
        entity_id=record.id,
    )
    db.commit()
    return new_pair


def revoke_refresh_token(db: Session, *, raw_token: str) -> None:
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == hash_refresh_token(raw_token)).first()
    if record and record.revoked_at is None:
        record.revoked_at = datetime.now(UTC)
        db.commit()


def create_user(db: Session, *, tenant_id: str, actor_user_id: str, payload: UserCreateIn) -> User:
    if payload.role == UserRole.OWNER:
        raise ForbiddenError("Only one owner is supported per tenant")
    if payload.role == UserRole.PROFESSIONAL:
        raise DomainError(
            "Create professionals through the professional endpoint so the schedule profile is also created",
            code="use_professional_endpoint",
        )
    email = normalize_email(str(payload.email))
    if db.query(User.id).filter(User.tenant_id == tenant_id, User.email == email).first():
        raise ConflictError("Email is already registered in this company", "email_taken")
    user = User(
        tenant_id=tenant_id,
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=payload.role.value,
        email_verified=True,
    )
    db.add(user)
    db.flush()
    add_audit(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        metadata={"role": user.role},
    )
    db.commit()
    return user


def service_to_out(service: Service) -> ServiceOut:
    return ServiceOut.model_validate(service)


def professional_to_out(profile: ProfessionalProfile) -> ProfessionalOut:
    services = [service_to_out(link.service) for link in profile.services if link.service.active]
    working_hours = [
        WorkingHourOut.model_validate(item)
        for item in sorted(profile.working_hours, key=lambda x: (x.day_of_week, x.start_time))
    ]
    return ProfessionalOut(
        id=profile.id,
        user_id=profile.user_id,
        tenant_id=profile.tenant_id,
        full_name=profile.user.full_name,
        email=profile.user.email,
        phone=profile.user.phone,
        bio=profile.bio,
        active=profile.active and profile.user.active,
        services=services,
        working_hours=working_hours,
    )


def create_professional(
    db: Session,
    *,
    tenant_id: str,
    actor_user_id: str,
    payload: ProfessionalCreateIn,
) -> ProfessionalProfile:
    email = normalize_email(str(payload.email))
    if db.query(User.id).filter(User.tenant_id == tenant_id, User.email == email).first():
        raise ConflictError("Email is already registered in this company", "email_taken")

    service_ids = set(payload.service_ids)
    services = (
        db.query(Service)
        .filter(Service.tenant_id == tenant_id, Service.id.in_(service_ids), Service.active.is_(True))
        .all()
        if service_ids
        else []
    )
    if len(services) != len(service_ids):
        raise NotFoundError("One or more services were not found")

    user = User(
        tenant_id=tenant_id,
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.PROFESSIONAL.value,
        email_verified=True,
    )
    db.add(user)
    db.flush()
    profile = ProfessionalProfile(tenant_id=tenant_id, user_id=user.id, bio=payload.bio)
    db.add(profile)
    db.flush()

    for service in services:
        db.add(ProfessionalService(professional_id=profile.id, service_id=service.id))
    for item in payload.working_hours:
        db.add(
            WorkingHour(
                professional_id=profile.id,
                day_of_week=item.day_of_week,
                start_time=item.start_time,
                end_time=item.end_time,
            )
        )
    add_audit(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="professional.created",
        entity_type="professional",
        entity_id=profile.id,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Professional could not be created due to duplicate data") from exc
    return (
        db.query(ProfessionalProfile)
        .options(
            joinedload(ProfessionalProfile.user),
            joinedload(ProfessionalProfile.services).joinedload(ProfessionalService.service),
            joinedload(ProfessionalProfile.working_hours),
        )
        .filter(ProfessionalProfile.id == profile.id)
        .one()
    )


def _load_professional_and_service(
    db: Session,
    *,
    tenant_id: str,
    professional_id: str,
    service_id: str,
    lock_professional: bool = False,
) -> tuple[ProfessionalProfile, Service]:
    query = db.query(ProfessionalProfile).filter(
        ProfessionalProfile.id == professional_id,
        ProfessionalProfile.tenant_id == tenant_id,
        ProfessionalProfile.active.is_(True),
    )
    if lock_professional:
        query = query.with_for_update()
    profile = query.first()
    if profile is None or not profile.user.active:
        raise NotFoundError("Professional not found or inactive")

    service = (
        db.query(Service)
        .filter(Service.id == service_id, Service.tenant_id == tenant_id, Service.active.is_(True))
        .first()
    )
    if service is None:
        raise NotFoundError("Service not found or inactive")

    assignment = (
        db.query(ProfessionalService)
        .filter(
            ProfessionalService.professional_id == professional_id,
            ProfessionalService.service_id == service_id,
        )
        .first()
    )
    if assignment is None:
        raise DomainError("This professional does not perform the selected service", code="service_not_assigned")
    return profile, service


def _working_interval_for_start(
    db: Session,
    *,
    profile_id: str,
    start_at_utc: datetime,
    reserved_until_utc: datetime,
    timezone_name: str,
) -> bool:
    zone = resolve_timezone(timezone_name)
    local_start = ensure_utc(start_at_utc).astimezone(zone)
    local_end = ensure_utc(reserved_until_utc).astimezone(zone)
    if local_start.date() != local_end.date():
        return False
    rows = (
        db.query(WorkingHour)
        .filter(
            WorkingHour.professional_id == profile_id,
            WorkingHour.day_of_week == local_start.weekday(),
        )
        .all()
    )
    for row in rows:
        interval_start = datetime.combine(local_start.date(), row.start_time, tzinfo=zone)
        interval_end = datetime.combine(local_start.date(), row.end_time, tzinfo=zone)
        if local_start >= interval_start and local_end <= interval_end:
            return True
    return False


def _has_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a < end_b and end_a > start_b


def get_availability(
    db: Session,
    *,
    tenant: Tenant,
    professional_id: str,
    service_id: str,
    target_date: date,
    step_minutes: int = 15,
) -> AvailabilityOut:
    profile, service = _load_professional_and_service(
        db,
        tenant_id=tenant.id,
        professional_id=professional_id,
        service_id=service_id,
    )
    zone = resolve_timezone(tenant.timezone)
    intervals = (
        db.query(WorkingHour)
        .filter(
            WorkingHour.professional_id == profile.id,
            WorkingHour.day_of_week == target_date.weekday(),
        )
        .order_by(WorkingHour.start_time)
        .all()
    )
    if not intervals:
        return AvailabilityOut(
            date=target_date,
            timezone=tenant.timezone,
            professional_id=professional_id,
            service_id=service_id,
            slots=[],
        )

    day_start_local = datetime.combine(target_date, time.min, tzinfo=zone)
    day_end_local = day_start_local + timedelta(days=1)
    day_start_utc = day_start_local.astimezone(UTC)
    day_end_utc = day_end_local.astimezone(UTC)

    blocks = (
        db.query(ScheduleBlock)
        .filter(
            ScheduleBlock.tenant_id == tenant.id,
            ScheduleBlock.professional_id == professional_id,
            ScheduleBlock.start_at < day_end_utc,
            ScheduleBlock.end_at > day_start_utc,
        )
        .all()
    )
    appointments = (
        db.query(Appointment)
        .filter(
            Appointment.tenant_id == tenant.id,
            Appointment.professional_id == professional_id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            Appointment.start_at < day_end_utc,
            Appointment.reserved_until_at > day_start_utc,
        )
        .all()
    )

    now_utc = datetime.now(UTC)
    duration = timedelta(minutes=service.duration_minutes)
    reserved_duration = duration + timedelta(minutes=service.buffer_minutes)
    step = timedelta(minutes=step_minutes)
    slots: list[AvailabilitySlotOut] = []

    for interval in intervals:
        cursor = datetime.combine(target_date, interval.start_time, tzinfo=zone)
        interval_end = datetime.combine(target_date, interval.end_time, tzinfo=zone)
        while cursor + reserved_duration <= interval_end:
            start_utc = cursor.astimezone(UTC)
            end_utc = (cursor + duration).astimezone(UTC)
            reserved_end_utc = (cursor + reserved_duration).astimezone(UTC)
            busy = any(
                _has_overlap(start_utc, reserved_end_utc, ensure_utc(item.start_at), ensure_utc(item.end_at))
                for item in blocks
            ) or any(
                _has_overlap(start_utc, reserved_end_utc, ensure_utc(item.start_at), ensure_utc(item.reserved_until_at))
                for item in appointments
            )
            if start_utc > now_utc and not busy:
                slots.append(AvailabilitySlotOut(start_at=start_utc, end_at=end_utc))
            cursor += step

    return AvailabilityOut(
        date=target_date,
        timezone=tenant.timezone,
        professional_id=professional_id,
        service_id=service_id,
        slots=slots,
    )


def appointment_to_out(appointment: Appointment) -> AppointmentOut:
    return AppointmentOut(
        id=appointment.id,
        tenant_id=appointment.tenant_id,
        customer_id=appointment.customer_id,
        customer_name=appointment.customer.full_name,
        professional_id=appointment.professional_id,
        professional_name=appointment.professional.user.full_name,
        service_id=appointment.service_id,
        service_name=appointment.service.name,
        start_at=ensure_utc(appointment.start_at),
        end_at=ensure_utc(appointment.end_at),
        reserved_until_at=ensure_utc(appointment.reserved_until_at),
        status=appointment.status,
        notes=appointment.notes,
        cancellation_reason=appointment.cancellation_reason,
        cancelled_at=ensure_utc(appointment.cancelled_at) if appointment.cancelled_at else None,
        created_at=ensure_utc(appointment.created_at),
        updated_at=ensure_utc(appointment.updated_at),
    )


def create_appointment(
    db: Session,
    *,
    actor: User,
    payload: AppointmentCreateIn,
) -> Appointment:
    tenant = db.query(Tenant).filter(Tenant.id == actor.tenant_id, Tenant.active.is_(True)).one()
    customer_id = payload.customer_id
    if actor.role == UserRole.CUSTOMER.value:
        if customer_id and customer_id != actor.id:
            raise ForbiddenError("Customers can only create appointments for themselves")
        customer_id = actor.id
    elif customer_id is None:
        raise DomainError("customer_id is required for staff-created appointments", code="customer_required")

    existing = (
        db.query(Appointment)
        .filter(
            Appointment.tenant_id == actor.tenant_id,
            Appointment.customer_id == customer_id,
            Appointment.idempotency_key == payload.idempotency_key,
        )
        .first()
    )
    if existing:
        return _reload_appointment(db, existing.id, actor.tenant_id)

    customer = (
        db.query(User)
        .filter(
            User.id == customer_id,
            User.tenant_id == actor.tenant_id,
            User.role == UserRole.CUSTOMER.value,
            User.active.is_(True),
        )
        .first()
    )
    if customer is None:
        raise NotFoundError("Customer not found or inactive")

    profile, service = _load_professional_and_service(
        db,
        tenant_id=actor.tenant_id,
        professional_id=payload.professional_id,
        service_id=payload.service_id,
        lock_professional=True,
    )
    start_at = ensure_utc(payload.start_at)
    if start_at <= datetime.now(UTC):
        raise DomainError("Appointments must be scheduled in the future", code="appointment_in_past")
    end_at = start_at + timedelta(minutes=service.duration_minutes)
    reserved_until = end_at + timedelta(minutes=service.buffer_minutes)

    if not _working_interval_for_start(
        db,
        profile_id=profile.id,
        start_at_utc=start_at,
        reserved_until_utc=reserved_until,
        timezone_name=tenant.timezone,
    ):
        raise DomainError("Selected time is outside the professional's working hours", code="outside_working_hours")

    block = (
        db.query(ScheduleBlock.id)
        .filter(
            ScheduleBlock.tenant_id == actor.tenant_id,
            ScheduleBlock.professional_id == profile.id,
            ScheduleBlock.start_at < reserved_until,
            ScheduleBlock.end_at > start_at,
        )
        .first()
    )
    if block:
        raise ConflictError("Selected time is blocked", "schedule_blocked")

    conflict = (
        db.query(Appointment.id)
        .filter(
            Appointment.tenant_id == actor.tenant_id,
            Appointment.professional_id == profile.id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            Appointment.start_at < reserved_until,
            Appointment.reserved_until_at > start_at,
        )
        .first()
    )
    if conflict:
        raise ConflictError("This time has just been reserved", "schedule_conflict")

    customer_conflict = (
        db.query(Appointment.id)
        .filter(
            Appointment.tenant_id == actor.tenant_id,
            Appointment.customer_id == customer.id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            Appointment.start_at < end_at,
            Appointment.end_at > start_at,
        )
        .first()
    )
    if customer_conflict:
        raise ConflictError("Customer already has a conflicting appointment", "customer_schedule_conflict")

    appointment = Appointment(
        tenant_id=actor.tenant_id,
        customer_id=customer.id,
        professional_id=profile.id,
        service_id=service.id,
        start_at=start_at,
        end_at=end_at,
        reserved_until_at=reserved_until,
        status=AppointmentStatus.PENDING.value,
        notes=payload.notes,
        idempotency_key=payload.idempotency_key,
    )
    db.add(appointment)
    db.flush()
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="appointment.created",
        entity_type="appointment",
        entity_id=appointment.id,
    )
    add_outbox(
        db,
        tenant_id=actor.tenant_id,
        event_type="appointment.created",
        payload={
            "appointment_id": appointment.id,
            "customer_email": customer.email,
            "start_at": start_at.isoformat(),
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        repeated = (
            db.query(Appointment)
            .filter(
                Appointment.tenant_id == actor.tenant_id,
                Appointment.customer_id == customer.id,
                Appointment.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if repeated:
            return _reload_appointment(db, repeated.id, actor.tenant_id)
        raise ConflictError(
            "Appointment could not be created due to a concurrent change", "concurrent_conflict"
        ) from exc
    return _reload_appointment(db, appointment.id, actor.tenant_id)


def _reload_appointment(db: Session, appointment_id: str, tenant_id: str) -> Appointment:
    appointment = (
        db.query(Appointment)
        .options(
            joinedload(Appointment.customer),
            joinedload(Appointment.professional).joinedload(ProfessionalProfile.user),
            joinedload(Appointment.service),
        )
        .filter(Appointment.id == appointment_id, Appointment.tenant_id == tenant_id)
        .first()
    )
    if appointment is None:
        raise NotFoundError("Appointment not found")
    return appointment


def cancel_appointment(
    db: Session,
    *,
    actor: User,
    appointment_id: str,
    reason: str | None,
) -> Appointment:
    appointment = _reload_appointment(db, appointment_id, actor.tenant_id)
    if actor.role == UserRole.CUSTOMER.value and appointment.customer_id != actor.id:
        raise ForbiddenError()
    if actor.role == UserRole.PROFESSIONAL.value and appointment.professional.user_id != actor.id:
        raise ForbiddenError()
    if appointment.status in {
        AppointmentStatus.CANCELLED.value,
        AppointmentStatus.COMPLETED.value,
        AppointmentStatus.NO_SHOW.value,
    }:
        raise DomainError("This appointment can no longer be cancelled", code="invalid_appointment_state")

    if actor.role == UserRole.CUSTOMER.value:
        deadline = ensure_utc(appointment.start_at) - timedelta(hours=appointment.service.cancellation_window_hours)
        if datetime.now(UTC) > deadline:
            raise DomainError(
                "Cancellation deadline has passed; contact the company",
                status_code=422,
                code="cancellation_window_passed",
            )

    appointment.status = AppointmentStatus.CANCELLED.value
    appointment.cancellation_reason = reason
    appointment.cancelled_at = datetime.now(UTC)
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="appointment.cancelled",
        entity_type="appointment",
        entity_id=appointment.id,
        metadata={"reason": reason},
    )
    add_outbox(
        db,
        tenant_id=actor.tenant_id,
        event_type="appointment.cancelled",
        payload={"appointment_id": appointment.id, "customer_email": appointment.customer.email},
    )
    db.commit()
    return _reload_appointment(db, appointment.id, actor.tenant_id)


def update_appointment_status(
    db: Session,
    *,
    actor: User,
    appointment_id: str,
    new_status: AppointmentStatus,
) -> Appointment:
    appointment = _reload_appointment(db, appointment_id, actor.tenant_id)
    if actor.role == UserRole.PROFESSIONAL.value and appointment.professional.user_id != actor.id:
        raise ForbiddenError()
    if actor.role == UserRole.CUSTOMER.value:
        raise ForbiddenError()

    allowed: dict[str, set[str]] = {
        AppointmentStatus.PENDING.value: {AppointmentStatus.CONFIRMED.value, AppointmentStatus.CANCELLED.value},
        AppointmentStatus.CONFIRMED.value: {
            AppointmentStatus.COMPLETED.value,
            AppointmentStatus.NO_SHOW.value,
            AppointmentStatus.CANCELLED.value,
        },
    }
    if new_status.value not in allowed.get(appointment.status, set()):
        raise DomainError("Invalid appointment status transition", code="invalid_status_transition")

    appointment.status = new_status.value
    if new_status == AppointmentStatus.CANCELLED:
        appointment.cancelled_at = datetime.now(UTC)
    add_audit(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.id,
        action="appointment.status_changed",
        entity_type="appointment",
        entity_id=appointment.id,
        metadata={"status": new_status.value},
    )
    db.commit()
    return _reload_appointment(db, appointment.id, actor.tenant_id)


def count_dashboard(db: Session, tenant_id: str) -> dict[str, int]:
    today = datetime.now(UTC).date()
    day_start = datetime.combine(today, time.min, tzinfo=UTC)
    day_end = day_start + timedelta(days=1)
    return {
        "total_services": db.query(func.count(Service.id))
        .filter(Service.tenant_id == tenant_id, Service.active.is_(True))
        .scalar()
        or 0,
        "total_professionals": db.query(func.count(ProfessionalProfile.id))
        .filter(ProfessionalProfile.tenant_id == tenant_id, ProfessionalProfile.active.is_(True))
        .scalar()
        or 0,
        "total_customers": db.query(func.count(User.id))
        .filter(User.tenant_id == tenant_id, User.role == UserRole.CUSTOMER.value, User.active.is_(True))
        .scalar()
        or 0,
        "appointments_today": db.query(func.count(Appointment.id))
        .filter(Appointment.tenant_id == tenant_id, Appointment.start_at >= day_start, Appointment.start_at < day_end)
        .scalar()
        or 0,
        "upcoming_appointments": db.query(func.count(Appointment.id))
        .filter(
            Appointment.tenant_id == tenant_id,
            Appointment.start_at >= datetime.now(UTC),
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
        )
        .scalar()
        or 0,
        "completed_appointments": db.query(func.count(Appointment.id))
        .filter(Appointment.tenant_id == tenant_id, Appointment.status == AppointmentStatus.COMPLETED.value)
        .scalar()
        or 0,
        "cancelled_appointments": db.query(func.count(Appointment.id))
        .filter(Appointment.tenant_id == tenant_id, Appointment.status == AppointmentStatus.CANCELLED.value)
        .scalar()
        or 0,
    }
