"""Transfer detection: keep money moved between your own accounts out of spend.

Two mechanisms:

1. **Classification at import.** Some rows are obviously an own-account movement
   from their text: a YouTrip/GrabPay top-up ("COLL YOU TECHNOLOGI", "GRABPAY
   TOPUP"), a Revolut top-up ("Apple Pay top-up"), a currency exchange, or a
   cash withdrawal at an ATM. These become ``transfer`` kind so they never count
   as spending. An ATM withdrawal also books the matching deposit into the cash
   wallet.

2. **Matching the two sides.** When both legs of a transfer are imported (e.g.
   the OCBC debit and the YouTrip top-up), they are linked by a shared
   ``transfer_group_id`` so analytics can treat them as one internal movement.
   Matching uses amount (exact, or FX-converted within tolerance) and a +/-3 day
   window. A transfer with only one leg found is flagged for review.
"""

from __future__ import annotations

import re
import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.base import AccountKind, TransactionKind
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id

REVIEW_UNMATCHED_TRANSFER = "unmatched_transfer"

# Keyword -> what kind of own-account movement. Matched case-insensitively
# against the merchant/description.
_TOPUP_PATTERNS = [
    r"COLL YOU TECHNOLOGI",  # OCBC -> YouTrip top-up
    r"YOU TECHNOLOGI",
    r"GRABPAY TOPUP",
    r"APPLE PAY TOP-?UP",  # Revolut top-up
    r"\bTOP-?UP\b",
    r"TO REVOLUT",
    r"REVOLUT",
]
_ATM_PATTERNS = [r"CASH WITHDRAWAL ATM", r"\bATM\b.*WITHDRAWAL", r"CASH WITHDRAWAL"]
_EXCHANGE_PATTERNS = [r"EXCHANGED TO", r"CURRENCY EXCHANGE", r"\bFX\b"]

_MATCH_WINDOW = timedelta(days=3)
_FX_TOLERANCE = Decimal("0.03")  # 3% when comparing across currencies


def _text(tx: Transaction) -> str:
    return f"{tx.merchant or ''} {tx.raw_description or ''}".upper()


def _matches_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text) for p in patterns)


def classify_kind(tx: Transaction) -> TransactionKind | None:
    """Return a transfer kind if the row is an own-account movement, else None."""
    text = _text(tx)
    if _matches_any(text, _ATM_PATTERNS):
        return TransactionKind.transfer
    if _matches_any(text, _TOPUP_PATTERNS):
        return TransactionKind.transfer
    if _matches_any(text, _EXCHANGE_PATTERNS):
        return TransactionKind.transfer
    return None


def is_atm_withdrawal(tx: Transaction) -> bool:
    return _matches_any(_text(tx), _ATM_PATTERNS)


def _cash_account(session: Session, currency: str) -> Account | None:
    return session.scalar(
        select(Account).where(
            Account.kind == AccountKind.cash, Account.currency == currency
        )
    )


def book_atm_cash(session: Session, tx: Transaction) -> Transaction | None:
    """For an ATM withdrawal, create the matching deposit into the cash wallet.

    The withdrawal (``tx``) is a transfer out of the bank account; the returned
    transaction is the transfer into Cash (<currency>). Both share a group id.
    Returns None if no cash wallet exists for the currency.
    """
    cash = _cash_account(session, tx.currency)
    if cash is None:
        return None
    group = tx.transfer_group_id or uuid.uuid4().hex[:16]
    tx.transfer_group_id = group
    tx.kind = TransactionKind.transfer
    tx.transfer_direction = "out"

    deposit = Transaction(
        profile_id=tx.profile_id,
        account_id=cash.id,
        kind=TransactionKind.transfer,
        amount_minor=abs(tx.amount_minor),
        currency=tx.currency,
        amount_eur_minor=tx.amount_eur_minor,
        amount_sgd_minor=tx.amount_sgd_minor,
        occurred_on=tx.occurred_on,
        occurred_at_utc=tx.occurred_at_utc,
        source_timezone=tx.source_timezone,
        time_precision=tx.time_precision,
        merchant="Cash withdrawal",
        raw_description=f"ATM withdrawal from {tx.account_id}",
        country=tx.country,
        transfer_group_id=group,
        transfer_direction="in",
        is_manual=False,
        review_reasons=[],
    )
    session.add(deposit)
    session.flush()
    return deposit


def _amounts_compatible(a: Transaction, b: Transaction) -> bool:
    """True if two legs plausibly represent the same money.

    Same currency: equal minor amounts. Different currency: compare via EUR
    values within tolerance.
    """
    if a.currency == b.currency:
        return abs(a.amount_minor) == abs(b.amount_minor)
    if a.amount_eur_minor and b.amount_eur_minor:
        ea, eb = abs(a.amount_eur_minor), abs(b.amount_eur_minor)
        if ea == 0 or eb == 0:
            return False
        diff = abs(ea - eb) / max(ea, eb)
        return diff <= _FX_TOLERANCE
    return False


def match_transfers(session: Session) -> int:
    """Link unpaired transfer legs across accounts. Returns pairs linked.

    Considers transfer-kind transactions not yet in a group. An outflow in one
    account is paired with an inflow in another within the time window and with
    compatible amounts. Unpaired legs get the ``unmatched_transfer`` review flag.
    """
    legs = list(
        session.scalars(
            select(Transaction).where(
                Transaction.profile_id == active_profile_id(session),
                Transaction.kind == TransactionKind.transfer,
                Transaction.transfer_group_id.is_(None),
            )
        ).all()
    )
    outs = [t for t in legs if t.transfer_direction == "out"]
    ins = [t for t in legs if t.transfer_direction == "in"]
    linked = 0
    used: set[int] = set()

    for out in outs:
        best: Transaction | None = None
        for inc in ins:
            if inc.id in used or inc.account_id == out.account_id:
                continue
            if abs((inc.occurred_on - out.occurred_on).days) > _MATCH_WINDOW.days:
                continue
            if _amounts_compatible(out, inc):
                best = inc
                break
        if best is not None:
            group = uuid.uuid4().hex[:16]
            out.transfer_group_id = group
            best.transfer_group_id = group
            used.add(best.id)
            # Clear any prior unmatched flag on both legs.
            for leg in (out, best):
                leg.review_reasons = [
                    r for r in leg.review_reasons if r != REVIEW_UNMATCHED_TRANSFER
                ]
            linked += 1

    # Flag remaining unpaired legs for review.
    for leg in legs:
        if leg.transfer_group_id is None:
            if REVIEW_UNMATCHED_TRANSFER not in leg.review_reasons:
                leg.review_reasons = [*leg.review_reasons, REVIEW_UNMATCHED_TRANSFER]

    session.commit()
    return linked
