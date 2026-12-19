"""In-process event bus for pushing notifications to the frontend via SSE.

The folder watcher runs in a background thread and publishes small notification
events here. The SSE endpoint (app.routers.events) fans them out to connected
browser tabs so a toast can appear when an import happens. Also fires a native
macOS notification via osascript (best-effort).
"""

from __future__ import annotations

import json
import queue
import shutil
import subprocess
import threading
from dataclasses import asdict, dataclass

_MAX_QUEUE = 100


@dataclass
class Notification:
    title: str
    message: str
    severity: str  # info | success | warning | error


class EventBus:
    def __init__(self) -> None:
        self._subscribers: list[queue.Queue[Notification]] = []
        self._lock = threading.Lock()

    def subscribe(self) -> queue.Queue[Notification]:
        q: queue.Queue[Notification] = queue.Queue(maxsize=_MAX_QUEUE)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[Notification]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def publish(self, note: Notification) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait(note)
            except queue.Full:
                pass  # drop for a slow consumer

    def notify(self, title: str, message: str, severity: str = "info") -> None:
        note = Notification(title=title, message=message, severity=severity)
        self.publish(note)
        _native_notify(title, message)

    @staticmethod
    def to_sse(note: Notification) -> str:
        return f"data: {json.dumps(asdict(note))}\n\n"


def _native_notify(title: str, message: str) -> None:
    """Best-effort macOS notification; silently no-ops elsewhere."""
    if not shutil.which("osascript"):
        return
    safe_title = title.replace('"', "'")
    safe_message = message.replace('"', "'")
    try:
        subprocess.run(
            [
                "osascript",
                "-e",
                f'display notification "{safe_message}" with title "{safe_title}"',
            ],
            check=False,
            timeout=5,
            capture_output=True,
        )
    except Exception:  # noqa: BLE001 - notifications are never critical
        pass


# Module-level singleton used across the app.
bus = EventBus()
