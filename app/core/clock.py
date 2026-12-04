"""The desk clock. Every booking and refund rule uses DESK_NOW, never the computer's clock."""
from datetime import datetime, timedelta

from seed_data import DESK_NOW, FMT

__all__ = ["DESK_NOW", "FMT", "hours_until", "minutes_before_now"]


def hours_until(departure_at, now):
    return (datetime.strptime(departure_at, FMT) - datetime.strptime(now, FMT)).total_seconds() / 3600


def minutes_before_now(minutes: int) -> str:
    """The desk-clock timestamp `minutes` before DESK_NOW, in the stored text format."""
    return (datetime.strptime(DESK_NOW, FMT) - timedelta(minutes=minutes)).strftime(FMT)
