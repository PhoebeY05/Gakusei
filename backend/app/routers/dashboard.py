"""Dashboard, budgets, and savings-goal endpoints."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.analytics import budgets as budget_svc
from app.analytics import service as analytics
from app.db import get_session
from app.profiles.service import ProfileError, get_active_profile, preparation_bounds
from app.schemas import (
    BudgetOut,
    BudgetSet,
    CategorySpendOut,
    DashboardOut,
    GoalContribute,
    GoalTarget,
    SavingsGoalOut,
)

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    month: date | None = None, pre_trip: bool = False,
    session: Session = Depends(get_session)
) -> DashboardOut:
    target = (month or date.today()).replace(day=1)
    start, end = analytics.month_bounds(target)
    if pre_trip:
        try:
            start, end = preparation_bounds(session)
        except ProfileError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    else:
        profile = get_active_profile(session)
        if profile and profile.start_date and profile.end_date:
            start = max(start, profile.start_date)
            if profile.end_date < date.max:
                end = min(end, profile.end_date + timedelta(days=1))
    goal = budget_svc.get_or_create_emergency_goal(session)
    return DashboardOut(
        month=target,
        preparation=analytics.preparation_insights(session, start, end) if pre_trip else None,
        total=analytics.month_total(session, start, end),
        by_category=[
            CategorySpendOut(**c.__dict__)
            for c in analytics.spending_by_category(
                session, start, end, include_budgets=not pre_trip
            )
        ],
        by_country=analytics.spending_by_country(session, start, end),
        base_vs_trips=analytics.base_vs_trips(session, start, end),
        weekly_trend=(
            analytics.weekly_trend(session, start=start, end=end)
            if pre_trip else analytics.weekly_trend(session)
        ),
        top_merchants=analytics.top_merchants(session, start, end),
        cash_vs_card=analytics.cash_vs_card(session, start, end),
        emergency=SavingsGoalOut.model_validate(goal),
    )


@router.post("/budgets", response_model=BudgetOut)
def set_budget(
    payload: BudgetSet, session: Session = Depends(get_session)
) -> BudgetOut:
    b = budget_svc.set_budget(
        session, payload.category_id, payload.month, payload.amount_eur_minor
    )
    return BudgetOut.model_validate(b)


@router.post("/budgets/copy-last-month")
def copy_last_month(
    month: date, session: Session = Depends(get_session)
) -> dict[str, int]:
    return {"copied": budget_svc.copy_last_month(session, month)}


@router.get("/goals/emergency", response_model=SavingsGoalOut)
def emergency_goal(session: Session = Depends(get_session)) -> SavingsGoalOut:
    return SavingsGoalOut.model_validate(
        budget_svc.get_or_create_emergency_goal(session)
    )


@router.post("/goals/emergency/contribute", response_model=SavingsGoalOut)
def contribute(
    payload: GoalContribute, session: Session = Depends(get_session)
) -> SavingsGoalOut:
    goal = budget_svc.get_or_create_emergency_goal(session)
    return SavingsGoalOut.model_validate(
        budget_svc.contribute(session, goal, payload.amount_eur_minor)
    )


@router.post("/goals/emergency/target", response_model=SavingsGoalOut)
def set_target(
    payload: GoalTarget, session: Session = Depends(get_session)
) -> SavingsGoalOut:
    goal = budget_svc.get_or_create_emergency_goal(session)
    return SavingsGoalOut.model_validate(
        budget_svc.set_target(session, goal, payload.target_eur_minor)
    )


@router.get("/budgets/plan")
def budget_plan(month: date, session: Session = Depends(get_session)):
    from app.analytics.budget_plan import plan_month
    from app.fx.service import RateUnavailableError
    try:
        return plan_month(session, month)
    except RateUnavailableError as exc:
        raise HTTPException(
            status_code=422,
            detail="A recurring payment needs a cached EUR exchange rate "
            "before this plan can be calculated.",
        ) from exc
