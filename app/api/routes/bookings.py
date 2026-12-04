from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.database import get_db
from app.core.security import require_roles
from app.models import Booking, User
from app.schemas import BookingIn, BookingOut, BookingPage, CancelOut, StatusIn
from app.services import bookings as booking_service
from app.services.pagination import paginate

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    body: BookingIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking = booking_service.create_booking(db, user, body.trip_id, body.seats)
    # Runs after the response has been sent.
    background_tasks.add_task(booking_service.write_notification,
                              booking_service.notification_line(booking))
    return booking


@router.get("", response_model=BookingPage)
def list_bookings(
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
    user: User = Depends(require_roles("passenger", "operator")),
    db: Session = Depends(get_db),
):
    stmt = select(Booking)
    if user.role == "passenger":
        stmt = stmt.where(Booking.passenger_id == user.id)  # passengers see only their own
    if status_filter:
        stmt = stmt.where(Booking.status == status_filter)
    items, total = paginate(db, stmt, Booking.id, page, limit)
    return BookingPage(items=items, total=total, page=page, limit=limit)


@router.post("/{booking_id}/pay", response_model=BookingOut)
def pay_booking(
    booking_id: int,
    user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    return booking_service.pay_booking(db, user, booking_id)


@router.patch("/{booking_id}/status", response_model=BookingOut)
def change_booking_status(
    booking_id: int,
    body: StatusIn,
    user: User = Depends(require_roles("operator", "conductor")),
    db: Session = Depends(get_db),
):
    return booking_service.change_status(db, booking_id, body.status)


@router.post("/{booking_id}/cancel", response_model=CancelOut)
def cancel_booking(
    booking_id: int,
    user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking, refund = booking_service.cancel_booking(db, user, booking_id)
    return CancelOut(id=booking.id, status=booking.status, refund_inr=refund)
