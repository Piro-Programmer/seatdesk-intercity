"""SeatDesk REST API.  Run: uvicorn main:app --port 8000"""
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from algo import merge_sorted
from db import get_db
from models import Booking, Ledger, Route, Trip, User
from schemas import (BookingIn, BookingOut, BookingPage, CancelOut, LoginIn, RegisterIn,
                     ReleaseOut, StatusIn, SummaryOut, TimetableItem, TokenOut, TripItem, TripPage,
                     UserOut)
from security import (create_access_token, get_current_user, hash_password, require_roles,
                      verify_password)
from seed_data import DESK_NOW, FMT

ACTIVE_STATUSES = ("held", "confirmed", "boarded", "completed")  # statuses that occupy seats
ALLOWED_MOVES = {("confirmed", "boarded"), ("boarded", "completed")}  # PATCH /bookings/{id}/status
HOLD_MINUTES = 15  # a held booking older than this at DESK_NOW is stale
NOTIFICATIONS_LOG = Path(__file__).resolve().parent / "notifications.log"


def hours_until(departure_at, now):
    return (datetime.strptime(departure_at, FMT) - datetime.strptime(now, FMT)).total_seconds() / 3600

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
logger = logging.getLogger("seatdesk")

app = FastAPI(title="SeatDesk", description="Secured seat-booking desk for intercity bus travel")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def process_time(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed:.6f}"
    logger.info("%s %s -> %s in %.2f ms", request.method, request.url.path,
                response.status_code, elapsed * 1000)
    return response


# ---------------------------------------------------------------- health and auth

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/auth/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email)) is not None:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(email=body.email, password_hash=hash_password(body.password),
                full_name=body.full_name, role="passenger")
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_access_token(user))


@app.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return TokenOut(access_token=create_access_token(user))


@app.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


# ---------------------------------------------------------------- trips

def seats_taken(db: Session, trip_ids) -> dict[int, int]:
    """Seats occupied per trip by held, confirmed, boarded or completed bookings."""
    rows = db.execute(
        select(Booking.trip_id, func.sum(Booking.seats))
        .where(Booking.trip_id.in_(trip_ids), Booking.status.in_(ACTIVE_STATUSES))
        .group_by(Booking.trip_id)
    ).all()
    return {trip_id: taken for trip_id, taken in rows}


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


def count_rows(db: Session, stmt) -> int:
    return db.scalar(select(func.count()).select_from(stmt.subquery()))


@app.get("/trips", response_model=TripPage)
def list_trips(
    origin: str | None = None,
    destination: str | None = None,
    bus_type: str | None = None,
    max_fare: int | None = Query(None, gt=0),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    stmt = upcoming_trips_query(origin, destination, bus_type, max_fare)
    total = count_rows(db, stmt)
    trips = db.scalars(stmt.order_by(Trip.id).offset((page - 1) * limit).limit(limit)).all()
    return TripPage(items=to_trip_items(db, trips), total=total, page=page, limit=limit)


@app.get("/trips/{trip_id}", response_model=TripItem)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    return to_trip_items(db, [trip])[0]


# ---------------------------------------------------------------- bookings

def write_notification(line: str) -> None:
    with open(NOTIFICATIONS_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


@app.post("/bookings", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    body: BookingIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    trip = db.get(Trip, body.trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.departure_at < DESK_NOW:
        raise HTTPException(status_code=400, detail="This trip has already departed")
    seats_left = trip.total_seats - seats_taken(db, [trip.id]).get(trip.id, 0)
    if body.seats > seats_left:
        raise HTTPException(status_code=400,
                            detail=f"Only {seats_left} seats left on this trip")
    booking = Booking(trip_id=trip.id, passenger_id=user.id, seats=body.seats,
                      amount_inr=body.seats * trip.fare_inr, status="held", created_at=DESK_NOW)
    db.add(booking)
    db.commit()
    db.refresh(booking)
    # Runs after the response has been sent.
    background_tasks.add_task(
        write_notification,
        f"booking {booking.id}: passenger {user.id} held {booking.seats} seat(s) on trip "
        f"{trip.id} for INR {booking.amount_inr}",
    )
    return booking


@app.get("/bookings", response_model=BookingPage)
def list_bookings(
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    user: User = Depends(require_roles("passenger", "operator")),
    db: Session = Depends(get_db),
):
    stmt = select(Booking)
    if user.role == "passenger":
        stmt = stmt.where(Booking.passenger_id == user.id)  # passengers see only their own
    if status_filter:
        stmt = stmt.where(Booking.status == status_filter)
    total = count_rows(db, stmt)
    items = db.scalars(stmt.order_by(Booking.id).offset((page - 1) * limit).limit(limit)).all()
    return BookingPage(items=items, total=total, page=page, limit=limit)


def get_booking_or_404(db: Session, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    return booking


def ensure_owner(booking: Booking, user: User) -> None:
    if booking.passenger_id != user.id:
        raise HTTPException(status_code=403, detail="This booking belongs to another passenger")


@app.post("/bookings/{booking_id}/pay", response_model=BookingOut)
def pay_booking(
    booking_id: int,
    user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    ensure_owner(booking, user)
    if booking.status != "held":
        raise HTTPException(status_code=400, detail="Only a held booking can be paid")
    booking.status = "confirmed"
    db.add(Ledger(booking_id=booking.id, entry_type="charge", amount_inr=booking.amount_inr))
    db.commit()  # status change and charge are saved together
    db.refresh(booking)
    return booking


@app.patch("/bookings/{booking_id}/status", response_model=BookingOut)
def change_booking_status(
    booking_id: int,
    body: StatusIn,
    user: User = Depends(require_roles("operator", "conductor")),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    if (booking.status, body.status) not in ALLOWED_MOVES:
        raise HTTPException(status_code=400,
                            detail=f"Cannot move a booking from {booking.status} to {body.status}")
    booking.status = body.status
    db.commit()
    db.refresh(booking)
    return booking


def refund_percent(hours: float) -> int:
    if hours >= 24:
        return 90
    if hours >= 12:
        return 50
    return 0


@app.post("/bookings/{booking_id}/cancel", response_model=CancelOut)
def cancel_booking(
    booking_id: int,
    user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    ensure_owner(booking, user)
    if booking.status not in ("held", "confirmed"):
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
    return CancelOut(id=booking.id, status=booking.status, refund_inr=refund)


# ---------------------------------------------------------------- operator desk

@app.get("/operator/summary", response_model=SummaryOut)
def operator_summary(
    user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    def ledger_total(entry_type: str) -> int:
        return db.scalar(select(func.coalesce(func.sum(Ledger.amount_inr), 0))
                         .where(Ledger.entry_type == entry_type))

    revenue = ledger_total("charge") - ledger_total("refund")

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


@app.post("/operator/release-stale-holds", response_model=ReleaseOut)
def release_stale_holds(
    user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    cutoff = (datetime.strptime(DESK_NOW, FMT) - timedelta(minutes=HOLD_MINUTES)).strftime(FMT)
    stale = db.scalars(
        select(Booking)
        .where(Booking.status == "held", Booking.created_at < cutoff)
        .order_by(Booking.id)
    ).all()
    for booking in stale:
        booking.status = "cancelled"  # never charged, so no ledger row
    db.commit()
    ids = [b.id for b in stale]
    return ReleaseOut(released=len(ids), booking_ids=ids)


# ---------------------------------------------------------------- timetable (Part C)

@app.get("/routes/{route_id}/timetable", response_model=list[TimetableItem])
def route_timetable(
    route_id: int,
    operator_a: str = Query(...),
    operator_b: str = Query(...),
    db: Session = Depends(get_db),
):
    if db.get(Route, route_id) is None:
        raise HTTPException(status_code=404, detail="Route not found")

    def operator_trips(operator: str) -> list[TimetableItem]:
        trips = db.scalars(
            select(Trip)
            .where(Trip.route_id == route_id, Trip.operator == operator,
                   Trip.departure_at >= DESK_NOW)
            .order_by(Trip.departure_at)
        ).all()
        return [TimetableItem(trip_id=t.id, operator=t.operator, departure_at=t.departure_at)
                for t in trips]

    # Each list is already sorted by departure time; merge them in one pass.
    return merge_sorted(operator_trips(operator_a), operator_trips(operator_b),
                        key=lambda item: item.departure_at)
