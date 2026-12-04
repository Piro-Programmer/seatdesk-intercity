"""Pydantic request and response types (one module per API area)."""
from app.schemas.assistant import AdvisoryHit, AiSearchIn, AiSearchOut, TripQuery
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut
from app.schemas.booking import BookingIn, BookingOut, BookingPage, CancelOut, StatusIn
from app.schemas.operator import ReleaseOut, SummaryOut
from app.schemas.timetable import TimetableItem
from app.schemas.trip import TripItem, TripPage

__all__ = [
    "RegisterIn", "LoginIn", "TokenOut", "UserOut",
    "TripItem", "TripPage",
    "BookingIn", "BookingOut", "BookingPage", "StatusIn", "CancelOut",
    "SummaryOut", "ReleaseOut",
    "TimetableItem",
    "TripQuery", "AiSearchIn", "AiSearchOut", "AdvisoryHit",
]
