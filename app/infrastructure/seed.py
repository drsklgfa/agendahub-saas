from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.domain.enums import AppointmentStatus, UserRole
from app.infrastructure.models import (
    Appointment,
    ProfessionalProfile,
    ProfessionalService,
    Service,
    Tenant,
    User,
    WorkingHour,
)

DEMO_PASSWORD = "Demo@123"


def _business_day(base: date, offset: int) -> date:
    direction = 1 if offset >= 0 else -1
    current = base
    for _ in range(abs(offset)):
        current += timedelta(days=direction)
        while current.weekday() >= 5:
            current += timedelta(days=direction)
    if offset == 0:
        while current.weekday() >= 5:
            current += timedelta(days=1)
    return current


def _demo_customer(tenant_id: str, email: str, name: str, phone: str) -> User:
    return User(
        tenant_id=tenant_id,
        email=email,
        password_hash=hash_password(DEMO_PASSWORD),
        full_name=name,
        phone=phone,
        role=UserRole.CUSTOMER.value,
        email_verified=True,
    )


def seed_demo_data(session_factory) -> None:
    db: Session = session_factory()
    try:
        if db.query(Tenant.id).filter(Tenant.slug == "clinica-demo").first():
            return

        tenant = Tenant(
            name="Clínica AgendaHub Demo",
            slug="clinica-demo",
            timezone="America/Sao_Paulo",
        )
        db.add(tenant)
        db.flush()

        owner = User(
            tenant_id=tenant.id,
            email="owner@demo.com",
            password_hash=hash_password(DEMO_PASSWORD),
            full_name="Proprietário Demo",
            role=UserRole.OWNER.value,
            email_verified=True,
        )
        admin = User(
            tenant_id=tenant.id,
            email="admin@demo.com",
            password_hash=hash_password(DEMO_PASSWORD),
            full_name="Administrador Demo",
            role=UserRole.ADMIN.value,
            email_verified=True,
        )
        professional_user = User(
            tenant_id=tenant.id,
            email="professional@demo.com",
            password_hash=hash_password(DEMO_PASSWORD),
            full_name="Dra. Marina Costa",
            role=UserRole.PROFESSIONAL.value,
            email_verified=True,
        )
        professional_user_2 = User(
            tenant_id=tenant.id,
            email="professional2@demo.com",
            password_hash=hash_password(DEMO_PASSWORD),
            full_name="Dr. Rafael Martins",
            role=UserRole.PROFESSIONAL.value,
            email_verified=True,
        )
        customers = [
            _demo_customer(
                tenant.id,
                "customer@demo.com",
                "Cliente Demo",
                "(11) 99999-9999",
            ),
            _demo_customer(
                tenant.id,
                "ana.silva@example.com",
                "Ana Silva",
                "(11) 98888-1020",
            ),
            _demo_customer(
                tenant.id,
                "bruno.lima@example.com",
                "Bruno Lima",
                "(11) 97777-2030",
            ),
            _demo_customer(
                tenant.id,
                "camila.rocha@example.com",
                "Camila Rocha",
                "(11) 96666-3040",
            ),
            _demo_customer(
                tenant.id,
                "diego.alves@example.com",
                "Diego Alves",
                "(11) 95555-4050",
            ),
        ]
        db.add_all([owner, admin, professional_user, professional_user_2, *customers])
        db.flush()

        consultation = Service(
            tenant_id=tenant.id,
            name="Consulta inicial",
            description="Avaliação completa e definição do plano de atendimento.",
            duration_minutes=60,
            buffer_minutes=15,
            price_cents=15000,
            cancellation_window_hours=24,
        )
        follow_up = Service(
            tenant_id=tenant.id,
            name="Retorno",
            description="Acompanhamento e ajustes do atendimento.",
            duration_minutes=30,
            buffer_minutes=10,
            price_cents=8000,
            cancellation_window_hours=12,
        )
        express = Service(
            tenant_id=tenant.id,
            name="Avaliação express",
            description="Atendimento objetivo para demandas pontuais.",
            duration_minutes=45,
            buffer_minutes=10,
            price_cents=12000,
            cancellation_window_hours=12,
        )
        online = Service(
            tenant_id=tenant.id,
            name="Teleatendimento",
            description="Consulta remota com confirmação imediata.",
            duration_minutes=40,
            buffer_minutes=5,
            price_cents=10000,
            cancellation_window_hours=6,
        )
        db.add_all([consultation, follow_up, express, online])
        db.flush()

        profile = ProfessionalProfile(
            tenant_id=tenant.id,
            user_id=professional_user.id,
            bio="Especialista em avaliações e acompanhamento continuado.",
        )
        profile_2 = ProfessionalProfile(
            tenant_id=tenant.id,
            user_id=professional_user_2.id,
            bio="Atendimentos presenciais e remotos com foco em agilidade.",
        )
        db.add_all([profile, profile_2])
        db.flush()

        db.add_all(
            [
                ProfessionalService(
                    professional_id=profile.id,
                    service_id=consultation.id,
                ),
                ProfessionalService(
                    professional_id=profile.id,
                    service_id=follow_up.id,
                ),
                ProfessionalService(
                    professional_id=profile_2.id,
                    service_id=consultation.id,
                ),
                ProfessionalService(
                    professional_id=profile_2.id,
                    service_id=express.id,
                ),
                ProfessionalService(
                    professional_id=profile_2.id,
                    service_id=online.id,
                ),
            ]
        )
        for weekday in range(5):
            db.add_all(
                [
                    WorkingHour(
                        professional_id=profile.id,
                        day_of_week=weekday,
                        start_time=time(8, 0),
                        end_time=time(18, 0),
                    ),
                    WorkingHour(
                        professional_id=profile_2.id,
                        day_of_week=weekday,
                        start_time=time(9, 0),
                        end_time=time(19, 0),
                    ),
                ]
            )

        zone = ZoneInfo(tenant.timezone)
        today = datetime.now(zone).date()
        appointment_specs = [
            (
                -4,
                time(9, 0),
                customers[1],
                profile,
                consultation,
                AppointmentStatus.COMPLETED.value,
            ),
            (
                -2,
                time(11, 0),
                customers[2],
                profile_2,
                express,
                AppointmentStatus.COMPLETED.value,
            ),
            (
                -1,
                time(15, 0),
                customers[3],
                profile,
                follow_up,
                AppointmentStatus.CANCELLED.value,
            ),
            (
                1,
                time(9, 0),
                customers[0],
                profile,
                consultation,
                AppointmentStatus.CONFIRMED.value,
            ),
            (
                1,
                time(10, 30),
                customers[1],
                profile_2,
                express,
                AppointmentStatus.CONFIRMED.value,
            ),
            (
                1,
                time(14, 0),
                customers[2],
                profile,
                follow_up,
                AppointmentStatus.PENDING.value,
            ),
            (
                2,
                time(9, 30),
                customers[3],
                profile_2,
                online,
                AppointmentStatus.CONFIRMED.value,
            ),
            (
                2,
                time(13, 30),
                customers[4],
                profile,
                consultation,
                AppointmentStatus.PENDING.value,
            ),
            (
                3,
                time(11, 0),
                customers[1],
                profile_2,
                consultation,
                AppointmentStatus.CONFIRMED.value,
            ),
            (
                4,
                time(16, 0),
                customers[2],
                profile,
                follow_up,
                AppointmentStatus.PENDING.value,
            ),
        ]
        for index, spec in enumerate(appointment_specs, start=1):
            offset, start_time, customer, professional, service, status = spec
            local_start = datetime.combine(
                _business_day(today, offset),
                start_time,
                tzinfo=zone,
            )
            start_at = local_start.astimezone(UTC)
            end_at = start_at + timedelta(minutes=service.duration_minutes)
            appointment = Appointment(
                tenant_id=tenant.id,
                customer_id=customer.id,
                professional_id=professional.id,
                service_id=service.id,
                start_at=start_at,
                end_at=end_at,
                reserved_until_at=end_at + timedelta(minutes=service.buffer_minutes),
                status=status,
                notes="Registro demonstrativo para apresentação do portfólio.",
                idempotency_key=f"seed-demo-appointment-{index}",
            )
            if status == AppointmentStatus.CANCELLED.value:
                appointment.cancelled_at = datetime.now(UTC)
                appointment.cancellation_reason = "Reagendado pelo cliente"
            db.add(appointment)

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> None:
    from app.core.config import get_settings
    from app.infrastructure.database import create_database

    settings = get_settings()
    database = create_database(settings.database_url)
    try:
        if settings.auto_create_db:
            database.create_all()
        seed_demo_data(database.session_factory)
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
