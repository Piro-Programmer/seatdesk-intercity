"""Read models behind the role dashboards in the browser client."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.database import get_db
from app.core.security import require_roles
from app.models import User
from app.schemas import CompleteOut, DeskBookingPage, DeskTripList, ManifestOut
from app.services import desk as desk_service

router = APIRouter(prefix="/desk", tags=["desk"])


@router.get("/bookings", response_model=DeskBookingPage)
def desk_bookings(
    status_filter: str | None = Query(None, alias="status"),
    stale: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
    user: User = Depends(require_roles("passenger", "operator")),
    db: Session = Depends(get_db),
):
    return desk_service.list_desk_bookings(db, user, status_filter, stale, page, limit)


@router.get("/trips", response_model=DeskTripList)
def desk_trips(
    user: User = Depends(require_roles("operator", "conductor")),
    db: Session = Depends(get_db),
):
    return desk_service.list_desk_trips(db)


@router.get("/trips/{trip_id}/manifest", response_model=ManifestOut)
def trip_manifest(
    trip_id: int,
    user: User = Depends(require_roles("operator", "conductor")),
    db: Session = Depends(get_db),
):
    return desk_service.build_manifest(db, trip_id)


@router.post("/trips/{trip_id}/complete", response_model=CompleteOut)
def complete_trip(
    trip_id: int,
    user: User = Depends(require_roles("operator", "conductor")),
    db: Session = Depends(get_db),
):
    return desk_service.complete_trip(db, trip_id)
