"""Account list and manual bank account creation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.account import Account
from app.models.base import AccountKind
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


class BankAccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    bank: str = Field(min_length=1, max_length=50)
    currency: str = Field(pattern="^[A-Z]{3}$")


@router.post("", response_model=AccountOut, status_code=201)
def create_bank_account(
    payload: BankAccountCreate, session: Session = Depends(get_session)
) -> Account:
    name, bank = payload.name.strip(), payload.bank.strip()
    if not name or not bank:
        raise HTTPException(422, "Enter an account name and bank")
    existing = session.scalar(select(Account).where(
        Account.name == name, Account.bank == bank, Account.currency == payload.currency
    ))
    if existing:
        raise HTTPException(409, "An account with this name, bank and currency already exists")
    account = Account(
        name=name, bank=bank, currency=payload.currency, kind=AccountKind.bank
    )
    session.add(account)
    session.commit()
    session.refresh(account)
    return account
