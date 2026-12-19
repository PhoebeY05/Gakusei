"""Server-Sent Events endpoint for live notifications (import toasts)."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.events import bus

router = APIRouter(tags=["events"])


@router.get("/events")
async def events(request: Request) -> StreamingResponse:
    q = bus.subscribe()

    async def stream():
        try:
            # Initial comment so the connection opens promptly.
            yield ": connected\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    note = q.get_nowait()
                    yield bus.to_sse(note)
                except Exception:  # queue.Empty and friends
                    # Heartbeat keeps the connection alive through proxies.
                    yield ": ping\n\n"
                    await asyncio.sleep(1.0)
        finally:
            bus.unsubscribe(q)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
