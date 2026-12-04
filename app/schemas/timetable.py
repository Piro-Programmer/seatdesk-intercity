from pydantic import BaseModel


class TimetableItem(BaseModel):
    trip_id: int
    operator: str
    departure_at: str
