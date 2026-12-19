"""Record of an imported statement/cash file.

One row per physical file, keyed by its SHA-256 so the same file is never
imported twice. Holds the detected source, a status, and a human-readable
summary of what happened (counts, errors) for the Imports page.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import TimestampMixin
from app.types import JSONList


class ImportStatus(enum.StrEnum):
    pending = "pending"
    imported = "imported"
    partial = "partial"  # imported with some skipped/failed rows
    failed = "failed"
    duplicate = "duplicate"  # file already seen


class ImportFile(TimestampMixin, Base):
    __tablename__ = "import_files"
    # The same statement may be imported independently into different profiles,
    # so the sha256 is unique per profile rather than globally.
    __table_args__ = (
        UniqueConstraint("profile_id", "sha256", name="uq_import_profile_sha256"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("trip_profiles.id"), index=True, nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    # Parser id that claimed the file, e.g. "youtrip_pdf", "cash_text".
    source: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[ImportStatus] = mapped_column(
        Enum(ImportStatus, native_enum=False, length=20),
        default=ImportStatus.pending,
        nullable=False,
    )
    imported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rows_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_imported: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_duplicate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Short top-level message (e.g. the reconciliation error).
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Per-row warnings/errors shown on the Imports page.
    warnings: Mapped[list[str]] = mapped_column(JSONList, default=list, nullable=False)
