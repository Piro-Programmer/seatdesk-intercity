from pydantic import BaseModel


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
