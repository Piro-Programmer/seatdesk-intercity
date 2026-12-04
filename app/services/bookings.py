"""Booking lifecycle: create, pay, change status, cancel with refund."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.clock import DESK_NOW, hours_until
from app.core.config import ALLOWED_MOVES, CANCELLABLE_STATUSES, NOTIFICATIONS_LOG
from app.models import Booking, Ledger, User
from app.services.trips import get_trip_or_404, seats_left


# ---------------------------------------------------------------- helpers

def get_booking_or_404(db: Session, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    return booking


def ensure_owner(booking: Booking, user: User) -> None:
    if booking.passenger_id != user.id:
        raise HTTPException(status_code=403, detail="This booking belongs to another passenger")


def refund_percent(hours: float) -> int:
    """90% at least 24 h before departure, 50% between 12 and 24 h, otherwise nothing."""
    if hours >= 24:
        return 90
    if hours >= 12:
        return 50
    return 0


def write_notification(line: str) -> None:
    """Append one line to notifications.log (run as a background task)."""
    with open(NOTIFICATIONS_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def notification_line(booking: Booking) -> str:
    return (f"booking {booking.id}: passenger {booking.passenger_id} held {booking.seats} "
            f"seat(s) on trip {booking.trip_id} for INR {booking.amount_inr}")


# ---------------------------------------------------------------- actions

def create_booking(db: Session, user: User, trip_id: int, seats: int) -> Booking:
    trip = get_trip_or_404(db, trip_id)
    if trip.departure_at < DESK_NOW:
        raise HTTPException(status_code=400, detail="This trip has already departed")
    left = seats_left(db, trip)
    if seats > left:
        raise HTTPException(status_code=400, detail=f"Only {left} seats left on this trip")
    booking = Booking(trip_id=trip.id, passenger_id=user.id, seats=seats,
                      amount_inr=seats * trip.fare_inr, status="held", created_at=DESK_NOW)
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def pay_booking(db: Session, user: User, booking_id: int) -> Booking:
    booking = get_booking_or_404(db, booking_id)
    ensure_owner(booking, user)
    if booking.status != "held":
        raise HTTPException(status_code=400, detail="Only a held booking can be paid")
    booking.status = "confirmed"
    db.add(Ledger(booking_id=booking.id, entry_type="charge", amount_inr=booking.amount_inr))
    db.commit()  # status change and charge are saved together
    db.refresh(booking)
    return booking


def change_status(db: Session, booking_id: int, new_status: str) -> Booking:
    booking = get_booking_or_404(db, booking_id)
    if (booking.status, new_status) not in ALLOWED_MOVES:
        raise HTTPException(status_code=400,
                            detail=f"Cannot move a booking from {booking.status} to {new_status}")
    booking.status = new_status
    db.commit()
    db.refresh(booking)
    return booking


def cancel_booking(db: Session, user: User, booking_id: int) -> tuple[Booking, int]:
    """Cancel the booking and return it with the refund amount."""
    booking = get_booking_or_404(db, booking_id)
    ensure_owner(booking, user)
    if booking.status not in CANCELLABLE_STATUSES:
        raise HTTPException(status_code=400,
                            detail=f"A {booking.status} booking cannot be cancelled")
    refund = 0
    if booking.status == "confirmed":  # a held booking was never charged: refund 0, no ledger row
        hours = hours_until(booking.trip.departure_at, DESK_NOW)
        refund = booking.amount_inr * refund_percent(hours) // 100
        if refund > 0:
            db.add(Ledger(booking_id=booking.id, entry_type="refund", amount_inr=refund))
    booking.status = "cancelled"
    db.commit()
    return booking, refund
