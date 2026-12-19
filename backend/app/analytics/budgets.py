"""Budget and savings-goal management."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.budget import Budget, SavingsGoal
from app.models.category import Category
from app.profiles.service import active_profile_id


def set_budget(
    session: Session, category_id: int, month: date, amount_eur_minor: int
) -> Budget:
    """Upsert a category's budget for a month (month normalised to the 1st)."""
    first = month.replace(day=1)
    profile_id = active_profile_id(session)
    existing = session.scalar(
        select(Budget).where(
            Budget.profile_id == profile_id,
            Budget.category_id == category_id,
            Budget.month == first,
        )
    )
    if existing is not None:
        existing.amount_eur_minor = amount_eur_minor
        session.commit()
        return existing
    budget = Budget(
        profile_id=profile_id,
        category_id=category_id,
        month=first,
        amount_eur_minor=amount_eur_minor,
    )
    session.add(budget)
    session.commit()
    return budget


def copy_last_month(session: Session, month: date) -> int:
    """Copy the previous month's budgets into ``month``. Returns count copied."""
    first = month.replace(day=1)
    profile_id = active_profile_id(session)
    prev = (first.replace(year=first.year - 1, month=12) if first.month == 1
            else first.replace(month=first.month - 1))
    prev_budgets = session.scalars(
        select(Budget).where(
            Budget.profile_id == profile_id, Budget.month == prev
        )
    ).all()
    copied = 0
    for b in prev_budgets:
        existing = session.scalar(
            select(Budget).where(
                Budget.profile_id == profile_id,
                Budget.category_id == b.category_id,
                Budget.month == first,
            )
        )
        if existing is None:
            session.add(
                Budget(
                    profile_id=profile_id,
                    category_id=b.category_id,
                    month=first,
                    amount_eur_minor=b.amount_eur_minor,
                )
            )
            copied += 1
    session.commit()
    return copied


def get_or_create_emergency_goal(session: Session) -> SavingsGoal:
    """The emergency fund goal, backed by the seeded 'emergency' category."""
    profile_id = active_profile_id(session)
    goal = session.scalar(
        select(SavingsGoal).where(
            SavingsGoal.profile_id == profile_id,
            SavingsGoal.name == "Emergency fund",
        )
    )
    if goal is not None:
        return goal
    category = session.scalar(
        select(Category).where(Category.slug == "emergency")
    )
    goal = SavingsGoal(
        profile_id=profile_id,
        name="Emergency fund",
        category_id=category.id if category else None,
        target_eur_minor=0,
        contributed_eur_minor=0,
    )
    session.add(goal)
    session.commit()
    return goal


def contribute(session: Session, goal: SavingsGoal, amount_eur_minor: int) -> SavingsGoal:
    goal.contributed_eur_minor += amount_eur_minor
    session.commit()
    return goal


def set_target(session: Session, goal: SavingsGoal, target_eur_minor: int) -> SavingsGoal:
    goal.target_eur_minor = target_eur_minor
    session.commit()
    return goal
