"""Combined two-operator timetable, built with merge_sorted."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms import merge_sorted
from app.core.clock import DESK_NOW
from app.models import Route, Trip
from app.schemas import TimetableItem


def _operator_trips(db: Session, route_id: int, operator: str) -> list[TimetableItem]:
    """Upcoming trips of one operator on the route, sorted by departure time."""
    trips = db.scalars(
        select(Trip)
        .where(Trip.route_id == route_id, Trip.operator == operator,
               Trip.departure_at >= DESK_NOW)
        .order_by(Trip.departure_at)
    ).all()
    return [TimetableItem(trip_id=t.id, operator=t.operator, departure_at=t.departure_at)
            for t in trips]


def build_timetable(db: Session, route_id: int, operator_a: str, operator_b: str):
    if db.get(Route, route_id) is None:
        raise HTTPException(status_code=404, detail="Route not found")
    # Each list is already sorted by departure time; merge them in one pass.
    return merge_sorted(_operator_trips(db, route_id, operator_a),
                        _operator_trips(db, route_id, operator_b),
                        key=lambda item: item.departure_at)
