"""Analytics aggregations for the dashboard.

Counting rules (consistent everywhere):
- Only ``expense`` and ``refund`` transactions count as spending. ``transfer``,
  ``income`` and ``savings`` are excluded.
- A refund reduces spending (it is netted against expenses in the same group).
- Excluded transactions (``is_excluded``) never count.
- All totals are reported in EUR minor units using each transaction's cached
  ``amount_eur_minor`` (frozen at its date), with SGD alongside where useful.

Helpers return plain dicts/dataclasses the router serialises; the heavy lifting
is a handful of SQL aggregates.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.base import TransactionKind
from app.models.budget import Budget
from app.models.category import Category
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id, get_active_profile

# Transaction kinds that count as spending.
SPENDING_KINDS = (TransactionKind.expense, TransactionKind.refund)


def _spending_filter(session: Session):
    return and_(
        Transaction.profile_id == active_profile_id(session),
        Transaction.kind.in_(SPENDING_KINDS),
        Transaction.is_excluded.is_(False),
        Transaction.amount_eur_minor.is_not(None),
    )


def _signed_eur():
    """Signed EUR contribution to spending: expenses add, refunds subtract."""
    return func.sum(
        case(
            (Transaction.kind == TransactionKind.refund, -Transaction.amount_eur_minor),
            else_=Transaction.amount_eur_minor,
        )
    )


def _signed_sgd():
    return func.sum(
        case(
            (Transaction.kind == TransactionKind.refund, -Transaction.amount_sgd_minor),
            else_=Transaction.amount_sgd_minor,
        )
    )


def month_bounds(month: date) -> tuple[date, date]:
    start = month.replace(day=1)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start, end


@dataclass
class CategorySpend:
    category_id: int | None
    category_name: str
    color_token: str
    spent_eur_minor: int
    spent_sgd_minor: int
    budget_eur_minor: int | None


def spending_by_category(
    session: Session, start: date, end: date, *, include_budgets: bool = True
) -> list[CategorySpend]:
    """Spending per category within [start, end), with the month's budget."""
    rows = session.execute(
        select(
            Transaction.category_id,
            _signed_eur().label("eur"),
            _signed_sgd().label("sgd"),
        )
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
        .group_by(Transaction.category_id)
    ).all()

    categories = {c.id: c for c in session.scalars(select(Category)).all()}
    budgets = {
        b.category_id: b.amount_eur_minor
        for b in session.scalars(
            select(Budget).where(
                Budget.profile_id == active_profile_id(session),
                Budget.month == start.replace(day=1),
            )
        ).all()
    }

    if not include_budgets:
        budgets = {}

    out: list[CategorySpend] = []
    for category_id, eur, sgd in rows:
        cat = categories.get(category_id) if category_id else None
        out.append(
            CategorySpend(
                category_id=category_id,
                category_name=cat.name if cat else "Uncategorised",
                color_token=cat.color_token if cat else "cat-uncategorised",
                spent_eur_minor=int(eur or 0),
                spent_sgd_minor=int(sgd or 0),
                budget_eur_minor=budgets.get(category_id),
            )
        )
    # Include budgeted categories with no spend yet.
    seen = {c.category_id for c in out}
    for cat_id, amount in budgets.items():
        if cat_id not in seen:
            cat = categories.get(cat_id)
            out.append(
                CategorySpend(
                    category_id=cat_id,
                    category_name=cat.name if cat else "Uncategorised",
                    color_token=cat.color_token if cat else "cat-uncategorised",
                    spent_eur_minor=0,
                    spent_sgd_minor=0,
                    budget_eur_minor=amount,
                )
            )
    out.sort(key=lambda c: c.spent_eur_minor, reverse=True)
    return out


def spending_by_country(session: Session, start: date, end: date) -> list[dict]:
    rows = session.execute(
        select(Transaction.country, _signed_eur().label("eur"))
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
        .group_by(Transaction.country)
    ).all()
    return sorted(
        [
            {"country": country or "Unknown", "spent_eur_minor": int(eur or 0)}
            for country, eur in rows
        ],
        key=lambda r: r["spent_eur_minor"],
        reverse=True,
    )


def base_vs_trips(session: Session, start: date, end: date) -> dict:
    """Split spending between the home-base country and everywhere else."""
    profile = get_active_profile(session)
    home = profile.home_country if profile else get_settings().home_country
    rows = session.execute(
        select(Transaction.country, _signed_eur().label("eur"))
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
        .group_by(Transaction.country)
    ).all()
    base = 0
    trips = 0
    for country, eur in rows:
        amount = int(eur or 0)
        if country == home:
            base += amount
        else:
            trips += amount
    return {"base_eur_minor": base, "trips_eur_minor": trips, "home_country": home}


def weekly_trend(
    session: Session, weeks: int = 12, *, start: date | None = None, end: date | None = None
) -> list[dict]:
    """Total spending per ISO week for the last ``weeks`` weeks."""
    today = date.today()
    start = start if start is not None else today - timedelta(weeks=weeks)
    rows = session.execute(
        select(Transaction.occurred_on, Transaction.amount_eur_minor, Transaction.kind)
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < (end or date.max))
    ).all()
    buckets: dict[str, int] = {}
    for occurred_on, eur, kind in rows:
        iso_year, iso_week, _ = occurred_on.isocalendar()
        key = f"{iso_year}-W{iso_week:02d}"
        delta = -(eur or 0) if kind == TransactionKind.refund else (eur or 0)
        buckets[key] = buckets.get(key, 0) + delta
    return [{"week": k, "spent_eur_minor": v} for k, v in sorted(buckets.items())]


def top_merchants(session: Session, start: date, end: date, limit: int = 5) -> list[dict]:
    rows = session.execute(
        select(Transaction.merchant, _signed_eur().label("eur"))
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
        .where(Transaction.merchant.is_not(None))
        .group_by(Transaction.merchant)
        .order_by(_signed_eur().desc())
        .limit(limit)
    ).all()
    return [
        {"merchant": merchant, "spent_eur_minor": int(eur or 0)}
        for merchant, eur in rows
    ]


def cash_vs_card(session: Session, start: date, end: date) -> dict:
    from app.models.account import Account
    from app.models.base import AccountKind

    rows = session.execute(
        select(Account.kind, _signed_eur().label("eur"))
        .select_from(Transaction)
        .join(Account, Account.id == Transaction.account_id)
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
        .group_by(Account.kind)
    ).all()
    cash = 0
    card = 0
    for kind, eur in rows:
        amount = int(eur or 0)
        if kind == AccountKind.cash:
            cash += amount
        else:
            card += amount
    return {"cash_eur_minor": cash, "card_eur_minor": card}


def month_total(session: Session, start: date, end: date) -> dict:
    row = session.execute(
        select(_signed_eur(), _signed_sgd())
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
    ).one()
    return {
        "spent_eur_minor": int(row[0] or 0),
        "spent_sgd_minor": int(row[1] or 0),
    }


def preparation_insights(session: Session, start: date, end: date) -> dict:
    """Period-wide preparation insights using the dashboard's spending rules."""
    rows = session.scalars(
        select(Transaction).where(
            _spending_filter(session),
            Transaction.occurred_on >= start,
            Transaction.occurred_on < end,
        ).order_by(Transaction.occurred_on, Transaction.id)
    ).all()
    months: dict[str, int] = {}
    expenses = []
    refunds = 0
    for tx in rows:
        amount = tx.amount_eur_minor or 0
        month = tx.occurred_on.strftime("%Y-%m")
        if tx.kind == TransactionKind.refund:
            refunds += amount
            amount = -amount
        else:
            expenses.append(tx)
        months[month] = months.get(month, 0) + amount
    largest = sorted(expenses, key=lambda tx: (-(tx.amount_eur_minor or 0), tx.id))[:5]
    return {
        "first_activity": rows[0].occurred_on if rows else None,
        "last_activity": rows[-1].occurred_on if rows else None,
        "expense_count": len(expenses),
        "refunds_eur_minor": refunds,
        "monthly_spending": [
            {"month": month, "spent_eur_minor": amount} for month, amount in months.items()
        ],
        "largest_expenses": [
            {"id": tx.id, "occurred_on": tx.occurred_on,
             "merchant": tx.merchant or tx.raw_description or "Unnamed expense",
             "amount_eur_minor": tx.amount_eur_minor}
            for tx in largest
        ],
    }
