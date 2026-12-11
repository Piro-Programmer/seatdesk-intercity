"""Collects every route group into one router, in the order of the brief's endpoint table."""
from fastapi import APIRouter

from app.api.routes import assistant, auth, bookings, desk, health, operator, timetable, trips

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(trips.router)
api_router.include_router(bookings.router)
api_router.include_router(operator.router)
api_router.include_router(timetable.router)
api_router.include_router(assistant.router)
api_router.include_router(desk.router)  # dashboards: additions to the brief's table
