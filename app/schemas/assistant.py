from pydantic import BaseModel

from app.schemas.trip import TripItem


class TripQuery(BaseModel):
    # Explicit `| None`: the model writes JSON null for every key it did not find, and a
    # plain `str = None` field would reject an incoming null.
    origin: str | None = None
    destination: str | None = None
    max_fare_inr: int | None = None
    bus_type: str | None = None


class AiSearchIn(BaseModel):
    query: str


class AiSearchOut(BaseModel):
    parsed: TripQuery
    total: int
    trips: list[TripItem]


class AdvisoryHit(BaseModel):
    id: int
    title: str
    score: float
