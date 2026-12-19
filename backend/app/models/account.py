"""Account model: a bank wallet or a cash wallet."""

from __future__ import annotations

from sqlalchemy import Boolean, Enum, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import AccountKind, TimestampMixin


class Account(TimestampMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("bank", "currency", "name", name="uq_account_identity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[AccountKind] = mapped_column(
        Enum(AccountKind, native_enum=False, length=20), nullable=False
    )
    # Issuer: "OCBC", "Revolut", "YouTrip", or "Cash" for cash wallets.
    bank: Mapped[str] = mapped_column(String(50), nullable=False)
    # The wallet's own currency (ISO 4217). Each Revolut/YouTrip pocket is one account.
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    # Optional last-4 for matching Revolut "*NNNN" top-ups (Task 9).
    card_suffix: Mapped[str | None] = mapped_column(String(8), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
