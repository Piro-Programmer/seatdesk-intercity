from pydantic import BaseModel


class DeskBooking(BaseModel):
    """A booking together with what a dashboard needs to show it."""
    id: int
    trip_id: int
    passenger_id: int
    passenger_name: str
    seats: int
    amount_inr: int
    status: str
    created_at: str
    origin: str
    destination: str
    distance_km: int
    operator: str
    bus_type: str
    departure_at: str
    is_stale: bool  # held for longer than HOLD_MINUTES at the desk clock
    refund_percent: int  # share of the fare returned if it were cancelled now
    refund_inr: int  # what cancelling now would return
    refunded_inr: int  # what has already been returned


class DeskBookingPage(BaseModel):
    desk_now: str
    items: list[DeskBooking]
    total: int
    page: int
    limit: int


class DeskTrip(BaseModel):
    id: int
    origin: str
    destination: str
    operator: str
    bus_type: str
    departure_at: str
    total_seats: int
    seats_taken: int  # held, confirmed, boarded and completed
    seats_paid: int  # confirmed, boarded and completed
    seats_boarded: int  # boarded and completed
    departed: bool


class DeskTripList(BaseModel):
    desk_now: str
    items: list[DeskTrip]


class ManifestRow(BaseModel):
    booking_id: int
    passenger_name: str
    seats: int
    amount_inr: int
    status: str


class ManifestOut(BaseModel):
    trip: DeskTrip
    rows: list[ManifestRow]


class CompleteOut(BaseModel):
    completed: int
    booking_ids: list[int]
