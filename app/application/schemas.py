from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator, model_validator

from app.domain.enums import AppointmentStatus, UserRole

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", min_length=3, max_length=80)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


class TenantRegistrationIn(ApiModel):
    company_name: str = Field(min_length=2, max_length=150)
    slug: Slug
    timezone: str = Field(default="America/Sao_Paulo", min_length=3, max_length=80)
    owner_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: Password
    phone: str | None = Field(default=None, max_length=30)


class LoginIn(ApiModel):
    tenant_slug: Slug
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(ApiModel):
    refresh_token: str = Field(min_length=40, max_length=500)


class LogoutIn(RefreshIn):
    pass


class TokenPairOut(ApiModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_at: datetime


class UserCreateIn(ApiModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: Password
    phone: str | None = Field(default=None, max_length=30)
    role: UserRole


class PublicCustomerRegistrationIn(ApiModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: Password
    phone: str | None = Field(default=None, max_length=30)


class UserOut(ApiModel):
    id: str
    tenant_id: str
    email: EmailStr
    full_name: str
    phone: str | None
    role: UserRole
    active: bool
    email_verified: bool
    created_at: datetime


class TenantOut(ApiModel):
    id: str
    name: str
    slug: str
    timezone: str
    active: bool


class MeOut(ApiModel):
    user: UserOut
    tenant: TenantOut


class ServiceBase(ApiModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int = Field(ge=5, le=720)
    buffer_minutes: int = Field(default=0, ge=0, le=240)
    price_cents: int = Field(default=0, ge=0, le=100_000_000)
    cancellation_window_hours: int = Field(default=24, ge=0, le=720)


class ServiceCreateIn(ServiceBase):
    pass


class ServiceUpdateIn(ApiModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int | None = Field(default=None, ge=5, le=720)
    buffer_minutes: int | None = Field(default=None, ge=0, le=240)
    price_cents: int | None = Field(default=None, ge=0, le=100_000_000)
    cancellation_window_hours: int | None = Field(default=None, ge=0, le=720)
    active: bool | None = None


class ServiceOut(ServiceBase):
    id: str
    tenant_id: str
    active: bool
    created_at: datetime
    updated_at: datetime

    @property
    def price(self) -> Decimal:
        return Decimal(self.price_cents) / Decimal(100)


class WorkingHourIn(ApiModel):
    day_of_week: int = Field(ge=0, le=6, description="Monday=0, Sunday=6")
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def validate_range(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class WorkingHourOut(WorkingHourIn):
    id: str


class ProfessionalCreateIn(ApiModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: Password
    phone: str | None = Field(default=None, max_length=30)
    bio: str | None = Field(default=None, max_length=2000)
    service_ids: list[str] = Field(default_factory=list, max_length=100)
    working_hours: list[WorkingHourIn] = Field(default_factory=list, max_length=50)


class ProfessionalUpdateIn(ApiModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    bio: str | None = Field(default=None, max_length=2000)
    active: bool | None = None
    service_ids: list[str] | None = Field(default=None, max_length=100)


class ProfessionalOut(ApiModel):
    id: str
    user_id: str
    tenant_id: str
    full_name: str
    email: EmailStr
    phone: str | None
    bio: str | None
    active: bool
    services: list[ServiceOut] = Field(default_factory=list)
    working_hours: list[WorkingHourOut] = Field(default_factory=list)


class SetWorkingHoursIn(ApiModel):
    working_hours: list[WorkingHourIn] = Field(max_length=50)


class ScheduleBlockCreateIn(ApiModel):
    start_at: datetime
    end_at: datetime
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_range(self):
        if self.start_at.tzinfo is None or self.start_at.utcoffset() is None:
            raise ValueError("start_at must include a timezone offset")
        if self.end_at.tzinfo is None or self.end_at.utcoffset() is None:
            raise ValueError("end_at must include a timezone offset")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be later than start_at")
        return self


class ScheduleBlockOut(ScheduleBlockCreateIn):
    id: str
    professional_id: str
    tenant_id: str
    created_at: datetime


class AvailabilitySlotOut(ApiModel):
    start_at: datetime
    end_at: datetime


class AvailabilityOut(ApiModel):
    date: date
    timezone: str
    professional_id: str
    service_id: str
    slots: list[AvailabilitySlotOut]


class AppointmentCreateIn(ApiModel):
    professional_id: str
    service_id: str
    start_at: datetime
    customer_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    idempotency_key: str = Field(min_length=8, max_length=100)

    @field_validator("start_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("start_at must include a timezone offset")
        return value


class AppointmentOut(ApiModel):
    id: str
    tenant_id: str
    customer_id: str
    customer_name: str
    professional_id: str
    professional_name: str
    service_id: str
    service_name: str
    start_at: datetime
    end_at: datetime
    reserved_until_at: datetime
    status: AppointmentStatus
    notes: str | None
    cancellation_reason: str | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AppointmentCancelIn(ApiModel):
    reason: str | None = Field(default=None, max_length=255)


class AppointmentStatusUpdateIn(ApiModel):
    status: AppointmentStatus


class DashboardSummaryOut(ApiModel):
    total_services: int
    total_professionals: int
    total_customers: int
    appointments_today: int
    upcoming_appointments: int
    completed_appointments: int
    cancelled_appointments: int


class PublicProfessionalOut(ApiModel):
    id: str
    full_name: str
    bio: str | None
    services: list[ServiceOut] = Field(default_factory=list)
    working_hours: list[WorkingHourOut] = Field(default_factory=list)


class PublicTenantOut(ApiModel):
    name: str
    slug: str
    timezone: str
    services: list[ServiceOut]
    professionals: list[PublicProfessionalOut]


class PaginatedAppointmentsOut(ApiModel):
    items: list[AppointmentOut]
    page: int
    page_size: int
    total: int
