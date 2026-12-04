"""SeatDesk REST API entry point.  Run: uvicorn main:app --port 8000

The application is built in app/main.py; routes live in app/api/routes/.
"""
from app.main import app

__all__ = ["app"]
