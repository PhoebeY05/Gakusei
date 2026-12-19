"""FastAPI application entrypoint.

Only wiring lives here: app construction, CORS for the local Vite dev server,
and router registration. Business logic belongs in services and routers.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.report import router as report_router
from app.routers import (
    accounts,
    categories,
    dashboard,
    events,
    forecast,
    fx,
    health,
    imports,
    locations,
    profiles,
    recommend,
    recurring,
    review,
    transactions,
)
from app.routers import settings as settings_router
from app.startup import initialize, start_watcher, stop_watcher


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Bring the schema up to date and seed baseline data before serving.
    initialize()
    start_watcher()
    try:
        yield
    finally:
        stop_watcher()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Budget Tracker",
        version="0.1.0",
        summary="Local-only exchange-semester budget tracker",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(categories.router)
    app.include_router(transactions.router)
    app.include_router(fx.router)
    app.include_router(locations.router)
    app.include_router(imports.router)
    app.include_router(review.router)
    app.include_router(recurring.router)
    app.include_router(dashboard.router)
    app.include_router(forecast.router)
    app.include_router(recommend.router)
    app.include_router(events.router)
    app.include_router(settings_router.router)
    app.include_router(profiles.router)
    app.include_router(report_router.router)
    return app


app = create_app()
