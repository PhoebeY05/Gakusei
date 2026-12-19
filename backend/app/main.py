"""FastAPI application entrypoint.

Only wiring lives here: app construction, CORS for the local Vite dev server,
and router registration. Business logic belongs in services and routers.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (
    accounts,
    categories,
    fx,
    health,
    imports,
    locations,
    review,
    transactions,
)
from app.startup import initialize


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Bring the schema up to date and seed baseline data before serving.
    initialize()
    yield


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
    return app


app = create_app()
