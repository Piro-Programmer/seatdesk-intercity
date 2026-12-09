"""Application factory: builds the FastAPI app, its middleware and routes."""
import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import APP_DESCRIPTION, APP_TITLE, CORS_ORIGINS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
logger = logging.getLogger("seatdesk")


def create_app() -> FastAPI:
    application = FastAPI(title=APP_TITLE, description=APP_DESCRIPTION)

    # CORS: the browser client on port 5500 (plus EXTRA_CORS_ORIGIN only when it is set).
    application.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def process_time(request: Request, call_next):
        """Time every request: X-Process-Time header plus one log line."""
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        response.headers["X-Process-Time"] = f"{elapsed:.6f}"
        logger.info("%s %s -> %s in %.2f ms", request.method, request.url.path,
                    response.status_code, elapsed * 1000)
        return response

    application.include_router(api_router)
    return application


app = create_app()
