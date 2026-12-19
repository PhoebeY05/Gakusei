"""Account endpoints (read-only list for now)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.account import Account
from app.schemas import AccountOut

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountOut])
def list_accounts(
    include_archived: bool = False,
    session: Session = Depends(get_session),
) -> list[Account]:
    stmt = select(Account).order_by(Account.bank, Account.currency, Account.name)
    if not include_archived:
        stmt = stmt.where(Account.is_archived.is_(False))
    return list(session.scalars(stmt).all())
