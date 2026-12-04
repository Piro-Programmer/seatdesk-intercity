from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas import TimetableItem
from app.services.timetable import build_timetable

router = APIRouter(prefix="/routes", tags=["timetable"])


@router.get("/{route_id}/timetable", response_model=list[TimetableItem])
def route_timetable(
    route_id: int,
    operator_a: str = Query(...),
    operator_b: str = Query(...),
    db: Session = Depends(get_db),
):
    return build_timetable(db, route_id, operator_a, operator_b)
