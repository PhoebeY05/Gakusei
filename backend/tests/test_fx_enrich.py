"""Tests for transaction dual-currency enrichment."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import httpx
from sqlalchemy import select

from app.fx.enrich import enrich_transaction
from app.fx.service import FxService
from app.models.account import Account
from app.models.base import RateSource, TransactionKind
from app.models.transaction import Transaction


def _transport(rows: list[dict]) -> httpx.Client:
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=rows)

    return httpx.Client(transport=httpx.MockTransport(handler))


def _cash_eur(session) -> Account:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)"))


def test_enrich_eur_expense_sets_both_values(db_session) -> None:
    http = _transport(
        [{"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.45}]
    )
    fx = FxService(db_session, http_client=http)
    acc = _cash_eur(db_session)
    tx = Transaction(
        account_id=acc.id,
        kind=TransactionKind.expense,
        amount_minor=450,
        currency="EUR",
        occurred_on=date(2027, 1, 15),
        is_manual=True,
        review_reasons=[],
    )
    db_session.add(tx)
    db_session.flush()

    enrich_transaction(db_session, tx, fx=fx)
    assert tx.amount_eur_minor == 450  # same currency
    assert tx.fx_rate_source == RateSource.identity
    assert tx.amount_sgd_minor == 653  # 4.50 * 1.45 = 6.525 -> 6.53 (half up)


def test_enrich_statement_rate_takes_priority(db_session) -> None:
    # Even with a network rate available, a statement rate wins for EUR value.
    http = _transport(
        [{"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.45}]
    )
    fx = FxService(db_session, http_client=http)
    acc = db_session.scalar(select(Account).where(Account.name == "Cash (SGD)"))
    tx = Transaction(
        account_id=acc.id,
        kind=TransactionKind.expense,
        amount_minor=1450,  # 14.50 SGD
        currency="SGD",
        occurred_on=date(2027, 1, 15),
        is_manual=False,
        review_reasons=[],
    )
    db_session.add(tx)
    db_session.flush()

    # Statement says 1 SGD = 0.70 EUR.
    enrich_transaction(
        db_session, tx, fx=fx, statement_rate_to_eur=Decimal("0.70")
    )
    assert tx.fx_rate_source == RateSource.statement
    assert tx.amount_eur_minor == 1015  # 14.50 * 0.70 = 10.15


def test_sgd_transaction_keeps_exact_sgd_value(db_session) -> None:
    # An SGD transaction must report its SGD value verbatim (no round-trip drift).
    http = _transport(
        [{"date": "2026-12-15", "base": "EUR", "quote": "SGD", "rate": 1.3964}]
    )
    fx = FxService(db_session, http_client=http)
    acc = db_session.scalar(select(Account).where(Account.name == "Cash (SGD)"))
    tx = Transaction(
        account_id=acc.id,
        kind=TransactionKind.expense,
        amount_minor=1890,  # 18.90 SGD
        currency="SGD",
        occurred_on=date(2026, 12, 15),
        is_manual=True,
        review_reasons=[],
    )
    db_session.add(tx)
    db_session.flush()
    enrich_transaction(db_session, tx, fx=fx)
    assert tx.amount_sgd_minor == 1890  # exact, not 1891
    assert tx.amount_eur_minor is not None


def test_create_transaction_enriches(client, db_session) -> None:
    # Seed a cached rate so the create path (no injected client) works offline.
    FxService(
        db_session,
        http_client=_transport(
            [{"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.45}]
        ),
    ).resolve_rate("EUR", "SGD", date(2027, 1, 15))
    db_session.commit()

    acc = _cash_eur(db_session)
    resp = client.post(
        "/transactions",
        json={
            "account_id": acc.id,
            "kind": "expense",
            "amount_minor": 1000,
            "currency": "EUR",
            "occurred_on": "2027-01-15",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["amount_eur_minor"] == 1000
    assert body["amount_sgd_minor"] == 1450  # 10.00 * 1.45
    assert body["fx_rate_source"] in {"identity", "ecb", "cached"}
