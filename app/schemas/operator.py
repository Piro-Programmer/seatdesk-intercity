from pydantic import BaseModel


class SummaryOut(BaseModel):
    revenue_inr: int
    bookings_by_status: dict[str, int]
    busiest_route: str | None
    busiest_route_seats: int


class ReleaseOut(BaseModel):
    released: int
    booking_ids: list[int]
