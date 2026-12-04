from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import MAX_SEATS_PER_BOOKING


class BookingIn(BaseModel):
    # No amount field: the server always decides the price.
    trip_id: int
    seats: int = Field(ge=1, le=MAX_SEATS_PER_BOOKING)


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
