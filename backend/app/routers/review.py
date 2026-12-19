"""Review inbox endpoints: list flagged transactions and resolve them."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.categorize.service import REVIEW_UNCATEGORISED, learn_rule
from app.db import get_session
from app.location.service import (
    REVIEW_AMBIGUOUS_COUNTRY,
    REVIEW_STATEMENT_MISMATCH,
)
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.schemas import ReviewResolve, TransactionList, TransactionOut

router = APIRouter(prefix="/review", tags=["review"])


def _review_filter(session: Session):
    return (
        Transaction.profile_id == active_profile_id(session),
        Transaction.is_reviewed.is_(False),
        func.json_array_length(Transaction.review_reasons) > 0,
    )


@router.get("", response_model=TransactionList)
def list_review(session: Session = Depends(get_session)) -> TransactionList:
    conds = _review_filter(session)
    total = session.scalar(
        select(func.count()).select_from(Transaction).where(*conds)
    ) or 0
    items = session.scalars(
        select(Transaction)
        .where(*conds)
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
    ).all()
    return TransactionList(
        items=[TransactionOut.model_validate(i) for i in items], total=total
    )


@router.get("/count", response_model=dict)
def review_count(session: Session = Depends(get_session)) -> dict[str, int]:
    total = session.scalar(
        select(func.count()).select_from(Transaction).where(*_review_filter(session))
    ) or 0
    return {"count": total}


@router.post("/{tx_id}/resolve", response_model=TransactionOut)
def resolve(
    tx_id: int,
    payload: ReviewResolve,
    session: Session = Depends(get_session),
) -> Transaction:
    tx = session.get(Transaction, tx_id)
    if tx is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")

    reasons = list(tx.review_reasons)

    if payload.category_id is not None:
        tx.category_id = payload.category_id
        reasons = [r for r in reasons if r != REVIEW_UNCATEGORISED]
        if payload.learn_rule and tx.merchant:
            learn_rule(
                session,
                merchant=tx.merchant,
                category_id=payload.category_id,
                apply_to_similar=payload.apply_to_similar,
            )

    if payload.country is not None:
        tx.country = payload.country.upper()
        tx.country_is_override = True
        reasons = [
            r
            for r in reasons
            if r not in (REVIEW_AMBIGUOUS_COUNTRY, REVIEW_STATEMENT_MISMATCH)
        ]

    tx.review_reasons = reasons
    if payload.mark_reviewed:
        tx.is_reviewed = True
    session.commit()
    session.refresh(tx)
    return tx


@router.post("/{tx_id}/dismiss", response_model=TransactionOut)
def dismiss(tx_id: int, session: Session = Depends(get_session)) -> Transaction:
    """Accept the transaction as-is: clear flags and mark reviewed."""
    tx = session.get(Transaction, tx_id)
    if tx is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    tx.review_reasons = []
    tx.is_reviewed = True
    session.commit()
    session.refresh(tx)
    return tx
