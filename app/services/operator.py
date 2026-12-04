"""Operator desk: revenue summary and stale-hold release."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import minutes_before_now
from app.core.config import HOLD_MINUTES
from app.models import Booking, Ledger, Route, Trip
from app.schemas import ReleaseOut, SummaryOut


def _ledger_total(db: Session, entry_type: str) -> int:
    return db.scalar(select(func.coalesce(func.sum(Ledger.amount_inr), 0))
                     .where(Ledger.entry_type == entry_type))


def build_summary(db: Session) -> SummaryOut:
    revenue = _ledger_total(db, "charge") - _ledger_total(db, "refund")

    # Only statuses that actually occur appear in the result.
    by_status = dict(db.execute(
        select(Booking.status, func.count(Booking.id)).group_by(Booking.status)).all())

    # Most seats in non-cancelled bookings; on a tie the lower route id wins.
    seats = func.sum(Booking.seats)
    busiest = db.execute(
        select(Route.origin, Route.destination, seats)
        .join(Trip, Trip.route_id == Route.id)
        .join(Booking, Booking.trip_id == Trip.id)
        .where(Booking.status != "cancelled")
        .group_by(Route.id, Route.origin, Route.destination)
        .order_by(seats.desc(), Route.id.asc())
        .limit(1)
    ).first()

    return SummaryOut(
        revenue_inr=revenue,
        bookings_by_status=by_status,
        busiest_route=f"{busiest.origin} to {busiest.destination}" if busiest else None,
        busiest_route_seats=busiest[2] if busiest else 0,
    )


def release_stale_holds(db: Session) -> ReleaseOut:
    """Cancel every held booking older than HOLD_MINUTES at the desk clock (no ledger row)."""
    cutoff = minutes_before_now(HOLD_MINUTES)
    stale = db.scalars(
        select(Booking)
        .where(Booking.status == "held", Booking.created_at < cutoff)
        .order_by(Booking.id)
    ).all()
    for booking in stale:
        booking.status = "cancelled"
    db.commit()
    ids = [b.id for b in stale]
    return ReleaseOut(released=len(ids), booking_ids=ids)
