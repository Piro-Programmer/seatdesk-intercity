"""Pydantic request and response types."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterIn(BaseModel):
    # Plain str on purpose: EmailStr rejects the reserved .test domain used by the seed users.
    email: str = Field(min_length=3, max_length=255)
    password: str
    full_name: str = Field(min_length=1, max_length=100)

    @field_validator("password")
    @classmethod
    def password_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return value


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str


class TripItem(BaseModel):
    id: int
    origin: str
    destination: str
    operator: str
    departure_at: str
    bus_type: str
    fare_inr: int
    seats_left: int


class TripPage(BaseModel):
    items: list[TripItem]
    total: int
    page: int
    limit: int


class BookingIn(BaseModel):
    # No amount field: the server always decides the price.
    trip_id: int
    seats: int = Field(ge=1, le=6)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    passenger_id: int
    seats: int
    amount_inr: int
    status: str
    created_at: str


class BookingPage(BaseModel):
    items: list[BookingOut]
    total: int
    page: int
    limit: int


class StatusIn(BaseModel):
    # Any other value (held, confirmed, cancelled, ...) is rejected with 422.
    status: Literal["boarded", "completed"]


class CancelOut(BaseModel):
    id: int
    status: str
    refund_inr: int


class SummaryOut(BaseModel):
    revenue_inr: int
    bookings_by_status: dict[str, int]
    busiest_route: str | None
    busiest_route_seats: int


class ReleaseOut(BaseModel):
    released: int
    booking_ids: list[int]


class TimetableItem(BaseModel):
    trip_id: int
    operator: str
    departure_at: str
