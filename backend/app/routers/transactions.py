"""Transaction CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.base import TransactionKind
from app.models.transaction import Transaction
from app.schemas import (
    TransactionCreate,
    TransactionList,
    TransactionOut,
    TransactionUpdate,
)
from app.services import transactions as svc

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _get_or_404(session: Session, tx_id: int) -> Transaction:
    tx = session.get(Transaction, tx_id)
    if tx is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return tx


@router.get("", response_model=TransactionList)
def list_transactions(
    account_id: int | None = None,
    category_id: int | None = None,
    kind: TransactionKind | None = None,
    needs_review: bool | None = None,
    search: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
) -> TransactionList:
    items, total = svc.list_transactions(
        session,
        account_id=account_id,
        category_id=category_id,
        kind=kind.value if kind else None,
        needs_review=needs_review,
        search=search,
        limit=limit,
        offset=offset,
    )
    return TransactionList(
        items=[TransactionOut.model_validate(i) for i in items], total=total
    )


@router.get("/{tx_id}", response_model=TransactionOut)
def get_transaction(
    tx_id: int, session: Session = Depends(get_session)
) -> Transaction:
    return _get_or_404(session, tx_id)


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate, session: Session = Depends(get_session)
) -> Transaction:
    try:
        return svc.create_transaction(session, payload)
    except svc.ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.patch("/{tx_id}", response_model=TransactionOut)
def update_transaction(
    tx_id: int,
    payload: TransactionUpdate,
    session: Session = Depends(get_session),
) -> Transaction:
    tx = _get_or_404(session, tx_id)
    try:
        return svc.update_transaction(session, tx, payload)
    except svc.ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.delete("/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(tx_id: int, session: Session = Depends(get_session)) -> None:
    tx = _get_or_404(session, tx_id)
    session.delete(tx)
    session.commit()
