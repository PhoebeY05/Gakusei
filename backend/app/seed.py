"""Idempotent seeding of starter categories and cash accounts.

Run on startup. Safe to call repeatedly: it only inserts rows that are missing,
keyed by the stable ``slug`` (categories) and identity (accounts).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.base import AccountKind, CategoryGroup
from app.models.category import Category

# (slug, display name, group, colour token, sort order)
SEED_CATEGORIES: list[tuple[str, str, CategoryGroup, str, int]] = [
    # The six student categories the user asked for.
    ("accommodation", "Accommodation", CategoryGroup.spending, "cat-accommodation", 10),
    ("academic", "Academic", CategoryGroup.spending, "cat-academic", 20),
    ("food", "Food & groceries", CategoryGroup.spending, "cat-food", 30),
    ("transport", "Transport", CategoryGroup.spending, "cat-transport", 40),
    ("social", "Social life", CategoryGroup.spending, "cat-social", 50),
    # Emergency fund is a savings goal, not spending.
    ("emergency", "Emergency fund", CategoryGroup.savings, "cat-emergency", 60),
    # System categories.
    ("income", "Income", CategoryGroup.income, "cat-income", 70),
    ("transfer", "Transfer", CategoryGroup.transfer, "cat-transfer", 80),
    ("uncategorised", "Uncategorised", CategoryGroup.system, "cat-uncategorised", 999),
]

SYSTEM_SLUGS = {"income", "transfer", "uncategorised"}

# (name, bank, currency) for the two starter cash wallets.
SEED_CASH_ACCOUNTS: list[tuple[str, str, str]] = [
    ("Cash (EUR)", "Cash", "EUR"),
    ("Cash (SGD)", "Cash", "SGD"),
]


def seed_categories(session: Session) -> None:
    existing = {c.slug for c in session.scalars(select(Category)).all()}
    for slug, name, group, color, order in SEED_CATEGORIES:
        if slug in existing:
            continue
        session.add(
            Category(
                slug=slug,
                name=name,
                group=group,
                color_token=color,
                sort_order=order,
                is_system=slug in SYSTEM_SLUGS,
            )
        )


def seed_cash_accounts(session: Session) -> None:
    for name, bank, currency in SEED_CASH_ACCOUNTS:
        found = session.scalar(
            select(Account).where(
                Account.bank == bank,
                Account.currency == currency,
                Account.name == name,
            )
        )
        if found is None:
            session.add(
                Account(name=name, kind=AccountKind.cash, bank=bank, currency=currency)
            )


def seed_all(session: Session) -> None:
    seed_categories(session)
    seed_cash_accounts(session)
    session.commit()
