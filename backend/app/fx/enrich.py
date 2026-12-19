"""Populate a transaction's cached EUR and SGD reporting values.

Priority for the EUR value's rate:
  1. A statement-supplied rate (the bank's own applied rate), when present.
  2. The FX service (ECB cache/fetch, with cached fallback).

The SGD value is derived from EUR using the service so both reporting currencies
stay internally consistent. Values and the rate/source used are stored on the
row so historical reports never shift when rates later change.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.fx.service import FxService, RateUnavailableError
from app.models.base import RateSource
from app.models.transaction import Transaction
from app.money import currency_exponent


def _to_minor(amount: Decimal, currency: str) -> int:
    quantum = Decimal(1).scaleb(-currency_exponent(currency))
    return int((amount / quantum).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def enrich_transaction(
    session: Session,
    tx: Transaction,
    *,
    fx: FxService | None = None,
    statement_rate_to_eur: Decimal | None = None,
    allow_network: bool = True,
) -> Transaction:
    """Compute and store amount_eur_minor / amount_sgd_minor for ``tx``.

    ``statement_rate_to_eur`` is EUR per one unit of the transaction currency.
    On an unavailable rate the cached values are left as-is (None) rather than
    guessing; the caller may flag the row for review.
    """
    fx = fx or FxService(session)

    try:
        if statement_rate_to_eur is not None and tx.currency != "EUR":
            eur_amount = (
                Decimal(tx.amount_minor).scaleb(-currency_exponent(tx.currency))
                * statement_rate_to_eur
            )
            tx.amount_eur_minor = _to_minor(eur_amount, "EUR")
            tx.fx_rate_to_eur = str(statement_rate_to_eur)
            tx.fx_rate_source = RateSource.statement
        else:
            eur_minor, rate = fx.convert(
                tx.amount_minor,
                tx.currency,
                "EUR",
                tx.occurred_on,
                allow_network=allow_network,
            )
            tx.amount_eur_minor = eur_minor
            tx.fx_rate_to_eur = str(rate.rate)
            tx.fx_rate_source = rate.source

        # SGD reporting value. If the transaction is already in SGD, keep its
        # exact original amount (no lossy round-trip through EUR). Otherwise
        # derive it from the EUR value for cross-currency consistency.
        if tx.currency == "SGD":
            tx.amount_sgd_minor = tx.amount_minor
        else:
            sgd_minor, _ = fx.convert(
                tx.amount_eur_minor,
                "EUR",
                "SGD",
                tx.occurred_on,
                allow_network=allow_network,
            )
            tx.amount_sgd_minor = sgd_minor
    except RateUnavailableError:
        # Leave cached values unset; a review flag is the caller's concern.
        return tx

    return tx


def backfill_missing(
    session: Session, *, allow_network: bool = True, limit: int | None = None
) -> int:
    """Fill reporting values for transactions missing them. Returns the count."""
    stmt = select(Transaction).where(Transaction.amount_eur_minor.is_(None))
    if limit is not None:
        stmt = stmt.limit(limit)
    rows = list(session.scalars(stmt).all())
    fx = FxService(session)
    done = 0
    for tx in rows:
        enrich_transaction(session, tx, fx=fx, allow_network=allow_network)
        if tx.amount_eur_minor is not None:
            done += 1
    session.commit()
    return done
