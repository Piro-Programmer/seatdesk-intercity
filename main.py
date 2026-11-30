"""SeatDesk REST API.  Run: uvicorn main:app --port 8000"""
import logging
import time
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db import get_db
from models import Booking, Route, Trip, User
from schemas import (BookingIn, BookingOut, LoginIn, RegisterIn, TokenOut, TripItem, TripPage,
                     UserOut)
from security import (create_access_token, get_current_user, hash_password, require_roles,
                      verify_password)
from seed_data import DESK_NOW

ACTIVE_STATUSES = ("held", "confirmed", "boarded", "completed")  # statuses that occupy seats
NOTIFICATIONS_LOG = Path(__file__).resolve().parent / "notifications.log"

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
