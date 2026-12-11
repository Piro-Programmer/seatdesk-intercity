"""Role dashboards: bookings with their trip details, trip loads, and the boarding manifest."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.clock import DESK_NOW, hours_until, minutes_before_now
from app.core.config import ACTIVE_STATUSES, HOLD_MINUTES
from app.models import Booking, Ledger, Route, Trip, User
from app.schemas import (CompleteOut, DeskBooking, DeskBookingPage, DeskTrip, DeskTripList,
                         ManifestOut, ManifestRow)
from app.services.bookings import refund_percent
from app.services.pagination import paginate
from app.services.trips import get_trip_or_404

PAID_STATUSES = ("confirmed", "boarded", "completed")
ON_BOARD_STATUSES = ("boarded", "completed")


# ---------------------------------------------------------------- bookings

def _to_desk_booking(booking: Booking, name: str, refunded: int, cutoff: str) -> DeskBooking:
    trip, route = booking.trip, booking.trip.route
    # The same rule as cancel_booking: only a confirmed booking was charged.
    percent = 0
    if booking.status == "confirmed":
        percent = refund_percent(hours_until(trip.departure_at, DESK_NOW))
    return DeskBooking(
        id=booking.id, trip_id=trip.id, passenger_id=booking.passenger_id, passenger_name=name,
        seats=booking.seats, amount_inr=booking.amount_inr, status=booking.status,
        created_at=booking.created_at, origin=route.origin, destination=route.destination,
        distance_km=route.distance_km, operator=trip.operator, bus_type=trip.bus_type,
        departure_at=trip.departure_at,
        is_stale=booking.status == "held" and booking.created_at < cutoff,
        refund_percent=percent, refund_inr=booking.amount_inr * percent // 100,
        refunded_inr=refunded)


def list_desk_bookings(db: Session, user: User, status: str | None, stale: bool,
                       page: int, limit: int) -> DeskBookingPage:
    """Newest bookings first. Passengers see only their own."""
    cutoff = minutes_before_now(HOLD_MINUTES)
    stmt = select(Booking)
    if user.role == "passenger":
        stmt = stmt.where(Booking.passenger_id == user.id)
    if status:
        stmt = stmt.where(Booking.status == status)
    if stale:
        stmt = stmt.where(Booking.status == "held", Booking.created_at < cutoff)
    stmt = stmt.options(joinedload(Booking.trip).joinedload(Trip.route))
    bookings, total = paginate(db, stmt, Booking.id.desc(), page, limit)

    names = dict(db.execute(select(User.id, User.full_name).where(
        User.id.in_({b.passenger_id for b in bookings}))).all())
    refunds = dict(db.execute(
        select(Ledger.booking_id, func.sum(Ledger.amount_inr))
        .where(Ledger.entry_type == "refund", Ledger.booking_id.in_([b.id for b in bookings]))
        .group_by(Ledger.booking_id)).all())
    items = [_to_desk_booking(b, names.get(b.passenger_id, "Unknown"), refunds.get(b.id, 0), cutoff)
             for b in bookings]
    return DeskBookingPage(desk_now=DESK_NOW, items=items, total=total, page=page, limit=limit)


# ---------------------------------------------------------------- trips

def _seats_by_status(db: Session, trip_ids) -> dict[int, dict[str, int]]:
    rows = db.execute(
        select(Booking.trip_id, Booking.status, func.sum(Booking.seats))
        .where(Booking.trip_id.in_(trip_ids))
        .group_by(Booking.trip_id, Booking.status)).all()
    result: dict[int, dict[str, int]] = {}
    for trip_id, status, seats in rows:
        result.setdefault(trip_id, {})[status] = seats
    return result


def _to_desk_trips(db: Session, trips) -> list[DeskTrip]:
    seats = _seats_by_status(db, [t.id for t in trips])

    def total(trip: Trip, statuses) -> int:
        counts = seats.get(trip.id, {})
        return sum(counts.get(s, 0) for s in statuses)

    return [DeskTrip(id=t.id, origin=t.route.origin, destination=t.route.destination,
                     operator=t.operator, bus_type=t.bus_type, departure_at=t.departure_at,
                     total_seats=t.total_seats, seats_taken=total(t, ACTIVE_STATUSES),
                     seats_paid=total(t, PAID_STATUSES),
                     seats_boarded=total(t, ON_BOARD_STATUSES),
                     departed=t.departure_at < DESK_NOW)
            for t in trips]


def list_desk_trips(db: Session) -> DeskTripList:
    """Every trip, departed ones included, in departure order."""
    trips = db.scalars(select(Trip).join(Trip.route).options(joinedload(Trip.route))
                       .order_by(Trip.departure_at, Route.origin, Route.destination)).all()
    return DeskTripList(desk_now=DESK_NOW, items=_to_desk_trips(db, trips))


def build_manifest(db: Session, trip_id: int) -> ManifestOut:
    """Everyone holding a seat on the trip, by name. Cancelled bookings are left out."""
    trip = get_trip_or_404(db, trip_id)
    rows = db.execute(
        select(Booking, User.full_name).join(User, User.id == Booking.passenger_id)
        .where(Booking.trip_id == trip.id, Booking.status.in_(ACTIVE_STATUSES))
        .order_by(User.full_name, Booking.id)).all()
    return ManifestOut(
        trip=_to_desk_trips(db, [trip])[0],
        rows=[ManifestRow(booking_id=b.id, passenger_name=name, seats=b.seats,
                          amount_inr=b.amount_inr, status=b.status) for b, name in rows])


def complete_trip(db: Session, trip_id: int) -> CompleteOut:
    """Move every boarded booking on the trip to completed."""
    trip = get_trip_or_404(db, trip_id)
    boarded = db.scalars(select(Booking)
                         .where(Booking.trip_id == trip.id, Booking.status == "boarded")
                         .order_by(Booking.id)).all()
    for booking in boarded:
        booking.status = "completed"
    db.commit()
    ids = [b.id for b in boarded]
    return CompleteOut(completed=len(ids), booking_ids=ids)
