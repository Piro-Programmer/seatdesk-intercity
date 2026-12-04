from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.database import get_db
from app.models import Trip
from app.schemas import TripItem, TripPage
from app.services.pagination import paginate
from app.services.trips import get_trip_or_404, to_trip_items, upcoming_trips_query

router = APIRouter(prefix="/trips", tags=["trips"])


@router.get("", response_model=TripPage)
def list_trips(
    origin: str | None = None,
    destination: str | None = None,
    bus_type: str | None = None,
    max_fare: int | None = Query(None, gt=0),
    page: int = Query(1, ge=1),
    limit: int = Query(DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
    db: Session = Depends(get_db),
):
    stmt = upcoming_trips_query(origin, destination, bus_type, max_fare)
    trips, total = paginate(db, stmt, Trip.id, page, limit)
    return TripPage(items=to_trip_items(db, trips), total=total, page=page, limit=limit)


@router.get("/{trip_id}", response_model=TripItem)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    return to_trip_items(db, [get_trip_or_404(db, trip_id)])[0]
