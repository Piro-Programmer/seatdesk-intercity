"""Trip queries and seat counting."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import DESK_NOW
from app.core.config import ACTIVE_STATUSES
from app.models import Booking, Route, Trip
from app.schemas import TripItem


def seats_taken(db: Session, trip_ids) -> dict[int, int]:
    """Seats occupied per trip by held, confirmed, boarded or completed bookings (one query)."""
    rows = db.execute(
        select(Booking.trip_id, func.sum(Booking.seats))
        .where(Booking.trip_id.in_(trip_ids), Booking.status.in_(ACTIVE_STATUSES))
        .group_by(Booking.trip_id)
    ).all()
    return {trip_id: taken for trip_id, taken in rows}


def seats_left(db: Session, trip: Trip) -> int:
    return trip.total_seats - seats_taken(db, [trip.id]).get(trip.id, 0)


def to_trip_items(db: Session, trips) -> list[TripItem]:
    taken = seats_taken(db, [t.id for t in trips])
    return [TripItem(id=t.id, origin=t.route.origin, destination=t.route.destination,
                     operator=t.operator, departure_at=t.departure_at, bus_type=t.bus_type,
                     fare_inr=t.fare_inr, seats_left=t.total_seats - taken.get(t.id, 0))
            for t in trips]


def upcoming_trips_query(origin=None, destination=None, bus_type=None, max_fare=None):
    """Trips departing at or after DESK_NOW, with optional case-insensitive exact filters.
    Shared by GET /trips and POST /ai/search."""
    stmt = select(Trip).join(Trip.route).where(Trip.departure_at >= DESK_NOW)
    if origin:
        stmt = stmt.where(func.lower(Route.origin) == origin.lower())
    if destination:
        stmt = stmt.where(func.lower(Route.destination) == destination.lower())
    if bus_type:
        stmt = stmt.where(func.lower(Trip.bus_type) == bus_type.lower())
    if max_fare is not None:
        stmt = stmt.where(Trip.fare_inr <= max_fare)
    return stmt


def get_trip_or_404(db: Session, trip_id: int) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip
