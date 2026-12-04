from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.models import User
from app.schemas import ReleaseOut, SummaryOut
from app.services import operator as operator_service

router = APIRouter(prefix="/operator", tags=["operator"])


@router.get("/summary", response_model=SummaryOut)
def operator_summary(
    user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    return operator_service.build_summary(db)


@router.post("/release-stale-holds", response_model=ReleaseOut)
def release_stale_holds(
    user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    return operator_service.release_stale_holds(db)
