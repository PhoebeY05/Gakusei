"""Watched-folder importer.

Runs a watchdog observer in a background thread started with the API. New or
changed files in the inbox are imported once they are fully present and stable,
then moved to ``processed/`` or ``failed/`` (with a ``.reason.txt``).

iCloud note: files may arrive as not-yet-downloaded placeholders or sync in
partial states. We guard against this by requiring a file's size to be non-zero
and unchanged across a short settle window before importing, and by skipping
iCloud placeholder files (``.icloud`` extension).

Events coalesce (many fire per save), so we debounce per path. On startup we
scan the folder once to catch files added while the app was closed.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from app.db import session_scope
from app.importing.registry import default_parsers
from app.importing.service import ImportResult, ImportService
from app.models.import_file import ImportStatus

logger = logging.getLogger("budget.watcher")

# Extensions we attempt to import. Everything else is ignored.
IMPORTABLE_SUFFIXES = {".pdf", ".csv", ".txt"}

# A file must keep the same size for this long before we import it.
SETTLE_SECONDS = 2.0
SETTLE_POLLS = 3

# Notifier signature: (title, message, severity).
Notifier = Callable[[str, str, str], None]


def _is_icloud_placeholder(path: Path) -> bool:
    # Not-yet-downloaded iCloud files look like ".name.ext.icloud".
    return path.suffix == ".icloud" or path.name.startswith(".")


def _is_importable(path: Path) -> bool:
    if _is_icloud_placeholder(path):
        return False
    return path.suffix.lower() in IMPORTABLE_SUFFIXES


def _wait_until_stable(path: Path, settle_seconds: float, settle_polls: int) -> bool:
    """Return True once the file is non-zero and its size is stable."""
    last = -1
    stable = 0
    interval = settle_seconds / max(settle_polls, 1)
    # Give a growing file up to a few settle windows to finish, but bail fast on
    # a file that stays zero-byte (an undownloaded placeholder or partial write).
    max_polls = settle_polls * 6
    zero_streak = 0
    for _ in range(max_polls):
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            return False
        if size == 0:
            zero_streak += 1
            if zero_streak >= settle_polls:
                return False
        if size > 0 and size == last:
            stable += 1
            if stable >= settle_polls:
                return True
        else:
            stable = 0
        last = size
        time.sleep(interval)
    return False


class InboxImporter:
    """Imports files from the inbox and files them into processed/ or failed/."""

    def __init__(
        self,
        inbox: Path,
        notifier: Notifier | None = None,
        *,
        settle_seconds: float = SETTLE_SECONDS,
        settle_polls: int = SETTLE_POLLS,
    ):
        self.inbox = inbox
        self.processed = inbox / "processed"
        self.failed = inbox / "failed"
        self.notifier = notifier or (lambda *_: None)
        self.settle_seconds = settle_seconds
        self.settle_polls = settle_polls
        self._lock = threading.Lock()

    def ensure_dirs(self) -> None:
        for d in (self.inbox, self.processed, self.failed):
            d.mkdir(parents=True, exist_ok=True)

    def process_file(self, path: Path) -> ImportResult | None:
        """Import a single file. Returns the result, or None if skipped."""
        if not _is_importable(path):
            return None
        # Ignore files already inside processed/ or failed/.
        if self.processed in path.parents or self.failed in path.parents:
            return None
        # Serialise imports so moves and the DB stay consistent.
        with self._lock:
            if not path.exists():
                return None
            if not _wait_until_stable(path, self.settle_seconds, self.settle_polls):
                logger.info("Skipping unstable/placeholder file: %s", path.name)
                return None
            data = path.read_bytes()
            with session_scope() as session:
                service = ImportService(session, default_parsers())
                result = service.import_bytes(path.name, data)
            self._file_away(path, result)
            self._notify(path, result)
            return result

    def _file_away(self, path: Path, result: ImportResult) -> None:
        if result.status == ImportStatus.failed:
            dest = self._unique(self.failed / path.name)
            reason = dest.with_suffix(dest.suffix + ".reason.txt")
            try:
                path.rename(dest)
                reason.write_text(result.message or "Import failed", encoding="utf-8")
            except OSError as exc:  # pragma: no cover - fs edge
                logger.error("Could not move failed file %s: %s", path.name, exc)
        else:
            # imported, partial, or duplicate -> processed/
            dest = self._unique(self.processed / path.name)
            try:
                path.rename(dest)
            except OSError as exc:  # pragma: no cover - fs edge
                logger.error("Could not move processed file %s: %s", path.name, exc)

    def _unique(self, dest: Path) -> Path:
        if not dest.exists():
            return dest
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
        return dest.with_name(f"{dest.stem}-{stamp}{dest.suffix}")

    def _notify(self, path: Path, result: ImportResult) -> None:
        if result.status == ImportStatus.failed:
            self.notifier("Import failed", f"{path.name}: {result.message}", "error")
        elif result.status == ImportStatus.duplicate:
            self.notifier("Already imported", path.name, "info")
        else:
            msg = f"{result.rows_imported} new"
            if result.rows_duplicate:
                msg += f", {result.rows_duplicate} already seen"
            if result.rows_skipped:
                msg += f", {result.rows_skipped} skipped"
            self.notifier("Imported " + path.name, msg, "success")

    def scan_existing(self) -> list[ImportResult]:
        """Import any files already sitting in the inbox (startup catch-up)."""
        self.ensure_dirs()
        results = []
        for path in sorted(self.inbox.iterdir()):
            if path.is_file() and _is_importable(path):
                res = self.process_file(path)
                if res is not None:
                    results.append(res)
        return results


class _Handler(FileSystemEventHandler):
    def __init__(self, importer: InboxImporter):
        self.importer = importer

    def _handle(self, path_str: str) -> None:
        path = Path(path_str)
        if _is_importable(path):
            try:
                self.importer.process_file(path)
            except Exception as exc:  # noqa: BLE001 - keep the watcher alive
                logger.exception("Error importing %s: %s", path.name, exc)

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._handle(event.src_path)

    def on_moved(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._handle(event.dest_path)

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._handle(event.src_path)


class FolderWatcher:
    """Owns the observer thread and the startup scan."""

    def __init__(self, inbox: Path, notifier: Notifier | None = None):
        self.importer = InboxImporter(inbox, notifier)
        self._observer: Observer | None = None

    def start(self) -> None:
        self.importer.ensure_dirs()
        # Catch up on files added while the app was closed.
        try:
            self.importer.scan_existing()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Startup inbox scan failed: %s", exc)
        observer = Observer()
        observer.schedule(_Handler(self.importer), str(self.importer.inbox), recursive=False)
        observer.daemon = True
        observer.start()
        self._observer = observer
        logger.info("Watching inbox: %s", self.importer.inbox)

    def stop(self) -> None:
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None
