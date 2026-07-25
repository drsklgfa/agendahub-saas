from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, require_roles
from app.application.schemas import DashboardSummaryOut
from app.application.services import count_dashboard
from app.domain.enums import UserRole
from app.infrastructure.models import User

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
def summary(
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value, UserRole.PROFESSIONAL.value)),
) -> DashboardSummaryOut:
    return DashboardSummaryOut(**count_dashboard(db, actor.tenant_id))
