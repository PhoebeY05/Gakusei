"""Pydantic request/response models for the API.

These are the contract the frontend's generated TypeScript types mirror. Money
crosses the wire as integer minor units plus a currency code, matching the DB.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import (
    AccountKind,
    CategoryGroup,
    RateSource,
    TimePrecision,
    TransactionKind,
)
from app.models.category_rule import MatchType

# --- Accounts ---


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: AccountKind
    bank: str
    currency: str
    card_suffix: str | None = None
    is_archived: bool


# --- Categories ---


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    group: CategoryGroup
    color_token: str
    sort_order: int
    is_system: bool
    is_archived: bool


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    group: CategoryGroup = CategoryGroup.spending
    color_token: str = Field(..., min_length=1, max_length=40)
    sort_order: int = 100


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    color_token: str | None = Field(default=None, min_length=1, max_length=40)
    sort_order: int | None = None


# --- Location periods / trips ---


class LocationPeriodBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    country: str = Field(..., min_length=2, max_length=2)
    city: str | None = None
    timezone: str = Field(..., min_length=1, max_length=64)
    start_utc: datetime
    end_utc: datetime | None = None
    note: str | None = None


class LocationPeriodCreate(LocationPeriodBase):
    pass


class LocationPeriodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    city: str | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    start_utc: datetime | None = None
    end_utc: datetime | None = None
    note: str | None = None


class LocationPeriodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    country: str
    city: str | None
    timezone: str
    start_utc: datetime
    end_utc: datetime | None
    is_base: bool
    note: str | None


# --- Transactions ---


class TransactionBase(BaseModel):
    account_id: int
    category_id: int | None = None
    kind: TransactionKind = TransactionKind.expense
    amount_minor: int = Field(
        ..., description="Amount in the smallest unit of `currency` (e.g. cents)."
    )
    currency: str = Field(..., min_length=3, max_length=3)
    occurred_on: date
    occurred_at_utc: datetime | None = None
    source_timezone: str | None = None
    time_precision: TimePrecision = TimePrecision.date
    posted_on: date | None = None
    merchant: str | None = None
    note: str | None = None
    country: str | None = Field(default=None, min_length=2, max_length=2)


class TransactionCreate(TransactionBase):
    pass


class TransactionUpdate(BaseModel):
    """All fields optional; only provided fields are changed."""

    account_id: int | None = None
    category_id: int | None = None
    kind: TransactionKind | None = None
    amount_minor: int | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    occurred_on: date | None = None
    occurred_at_utc: datetime | None = None
    source_timezone: str | None = None
    time_precision: TimePrecision | None = None
    posted_on: date | None = None
    merchant: str | None = None
    note: str | None = None
    country: str | None = Field(default=None, min_length=2, max_length=2)
    is_reviewed: bool | None = None
    is_excluded: bool | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    category_id: int | None
    kind: TransactionKind
    amount_minor: int
    currency: str
    amount_eur_minor: int | None
    amount_sgd_minor: int | None
    fx_rate_to_eur: str | None
    fx_rate_source: RateSource | None
    occurred_on: date
    occurred_at_utc: datetime | None
    source_timezone: str | None
    time_precision: TimePrecision
    posted_on: date | None
    merchant: str | None
    raw_description: str | None
    note: str | None
    country: str | None
    statement_country: str | None
    country_is_override: bool
    transfer_group_id: str | None
    is_manual: bool
    review_reasons: list[str]
    is_reviewed: bool
    is_excluded: bool
    created_at: datetime
    updated_at: datetime


class TransactionList(BaseModel):
    items: list[TransactionOut]
    total: int


# --- Review / categorisation ---


class ReviewResolve(BaseModel):
    """Resolve a flagged transaction in the review inbox."""

    category_id: int | None = None
    country: str | None = Field(default=None, min_length=2, max_length=2)
    # When true and a category is set, create a learning rule from the merchant.
    learn_rule: bool = False
    apply_to_similar: bool = True
    mark_reviewed: bool = True


class CategoryRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pattern: str
    match_type: MatchType
    category_id: int
    priority: int
    is_user: bool
    enabled: bool


class CategoryRuleCreate(BaseModel):
    pattern: str = Field(..., min_length=1, max_length=200)
    match_type: MatchType = MatchType.contains
    category_id: int
    priority: int = 200
    enabled: bool = True


class CategoryRuleUpdate(BaseModel):
    pattern: str | None = Field(default=None, min_length=1, max_length=200)
    match_type: MatchType | None = None
    category_id: int | None = None
    priority: int | None = None
    enabled: bool | None = None


# --- Trip profiles ---


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    start_date: date | None
    end_date: date | None
    inbox_dir: str | None
    home_country: str
    home_timezone: str
    primary_currency: str
    secondary_currency: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    inbox_dir: str | None
    home_country: str
    home_timezone: str
    primary_currency: str
    secondary_currency: str


class ProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    start_date: date | None = None
    end_date: date | None = None
    inbox_dir: str | None = Field(default=None, max_length=1024)
    home_country: str | None = Field(default=None, min_length=2, max_length=2)
    home_timezone: str | None = Field(default=None, min_length=1, max_length=64)
    primary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    secondary_currency: str | None = Field(default=None, min_length=3, max_length=3)


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    start_date: date | None = None
    end_date: date | None = None
    inbox_dir: str | None = Field(default=None, max_length=1024)
    home_country: str | None = Field(default=None, min_length=2, max_length=2)
    home_timezone: str | None = Field(default=None, min_length=1, max_length=64)
    primary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    secondary_currency: str | None = Field(default=None, min_length=3, max_length=3)


# --- Analytics / budgets / goals ---


class CategorySpendOut(BaseModel):
    category_id: int | None
    category_name: str
    color_token: str
    spent_eur_minor: int
    spent_sgd_minor: int
    budget_eur_minor: int | None


class SavingsGoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category_id: int | None
    target_eur_minor: int
    contributed_eur_minor: int


class MonthTotal(BaseModel):
    spent_eur_minor: int
    spent_sgd_minor: int


class CountrySpend(BaseModel):
    country: str
    spent_eur_minor: int


class BaseVsTrips(BaseModel):
    base_eur_minor: int
    trips_eur_minor: int
    home_country: str


class WeekSpend(BaseModel):
    week: str
    spent_eur_minor: int


class MerchantSpend(BaseModel):
    merchant: str
    spent_eur_minor: int


class CashVsCard(BaseModel):
    cash_eur_minor: int
    card_eur_minor: int


class PreparationMonth(BaseModel):
    month: str
    spent_eur_minor: int


class PreparationExpense(BaseModel):
    id: int
    occurred_on: date
    merchant: str
    amount_eur_minor: int


class PreparationInsights(BaseModel):
    first_activity: date | None
    last_activity: date | None
    expense_count: int
    refunds_eur_minor: int
    monthly_spending: list[PreparationMonth]
    largest_expenses: list[PreparationExpense]


class DashboardOut(BaseModel):
    month: date
    total: MonthTotal
    by_category: list[CategorySpendOut]
    by_country: list[CountrySpend]
    base_vs_trips: BaseVsTrips
    preparation: PreparationInsights | None = None
    weekly_trend: list[WeekSpend]
    top_merchants: list[MerchantSpend]
    cash_vs_card: CashVsCard
    emergency: SavingsGoalOut


class BudgetSet(BaseModel):
    category_id: int
    month: date
    amount_eur_minor: int = Field(..., ge=0)


class BudgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    month: date
    amount_eur_minor: int


class GoalContribute(BaseModel):
    amount_eur_minor: int


class GoalTarget(BaseModel):
    target_eur_minor: int = Field(..., ge=0)


# --- Forecast / runway ---


class CategoryForecastOut(BaseModel):
    category_id: int | None
    category_name: str
    spent_eur_minor: int
    projected_eur_minor: int
    budget_eur_minor: int | None
    basis: str
    over_budget: bool


class ForecastOut(BaseModel):
    month: date
    days_elapsed: int
    days_total: int
    spent_eur_minor: int
    projected_eur_minor: int
    categories: list[CategoryForecastOut]


class RunwayRequest(BaseModel):
    current_balance_sgd_minor: int = Field(..., ge=0)
    planned_topups_sgd_minor: int = Field(default=0, ge=0)
    buffer_sgd_minor: int = Field(default=20000, ge=0)
    end_date: date = date(2027, 5, 31)


class RunwayOut(BaseModel):
    sgd_per_eur: float
    uses_estimated_fx_rate: bool
    as_of: date
    end_date: date
    days_remaining: int
    daily_rate_sgd_minor: int
    current_balance_sgd_minor: int
    planned_topups_sgd_minor: int
    projected_spend_sgd_minor: int
    projected_ending_sgd_minor: int
    buffer_sgd_minor: int
    months_remaining: float
    suggested_monthly_transfer_sgd_minor: int
    lasts_until_end: bool


# --- Trip recommendations ---


class TripRecommendRequest(BaseModel):
    country: str = Field(..., min_length=2, max_length=2)
    city: str = Field(..., min_length=1, max_length=120)
    trip_days: int = Field(..., ge=1)


class RecommendLineOut(BaseModel):
    category_id: int | None
    category_name: str
    color_token: str
    per_day_eur_minor: int
    recommended_eur_minor: int
    source: str


class TripRecommendOut(BaseModel):
    total_eur_minor: int
    trip_days: int
    country: str
    city: str
    index_source: str
    history_days: int
    weight: float
    lines: list[RecommendLineOut]


class DestinationOut(BaseModel):
    city: str
    country: str
    label: str


class RefreshResultOut(BaseModel):
    added: int


# --- Recurring ---


class RecurringTemplateBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    amount_minor: int = Field(..., gt=0)
    currency: str = Field(..., min_length=3, max_length=3)
    category_id: int | None = None
    account_id: int | None = None
    frequency: str = Field(..., pattern="^(monthly|weekly)$")
    day_of_period: int = Field(..., ge=0, le=31)
    start_date: date
    end_date: date | None = None
    amount_tolerance_minor: int = Field(default=0, ge=0)
    grace_days: int = Field(default=5, ge=0, le=31)
    note: str | None = None


class RecurringTemplateCreate(RecurringTemplateBase):
    pass


class RecurringTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    amount_minor: int
    currency: str
    category_id: int | None
    account_id: int | None
    frequency: str
    day_of_period: int
    start_date: date
    end_date: date | None
    amount_tolerance_minor: int
    grace_days: int
    is_active: bool
    note: str | None


class RecurringOccurrenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    due_date: date
    amount_minor: int
    currency: str
    status: str
    transaction_id: int | None


class RecurringTemplateWithOccurrences(RecurringTemplateOut):
    occurrences: list[RecurringOccurrenceOut]


# --- Imports ---


class ImportResultOut(BaseModel):
    status: str
    source: str | None
    rows_total: int
    rows_imported: int
    rows_duplicate: int
    rows_skipped: int
    message: str | None
    warnings: list[str]
    import_file_id: int | None


class ImportFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    source: str | None
    status: str
    imported_at: datetime | None
    rows_total: int
    rows_imported: int
    rows_duplicate: int
    rows_skipped: int
    message: str | None
    warnings: list[str]
    created_at: datetime


# --- Journey report (Task 15) ---

ReportScope = Literal["trip", "range", "single_trip"]


class ReportRequest(BaseModel):
    scope: ReportScope = "trip"
    start: date | None = None
    end: date | None = None
    trip_id: int | None = None


class ReportProfileOut(BaseModel):
    home_country: str
    trip_start: date
    trip_end: date
    primary_currency: str
    secondary_currency: str
    generated_on: date


class MonthSpend(BaseModel):
    month: date
    spent_eur_minor: int


class BiggestExpense(BaseModel):
    occurred_on: date
    merchant: str | None
    category_name: str
    amount_eur_minor: int
    amount_sgd_minor: int


class DaySpend(BaseModel):
    day: date
    spent_eur_minor: int


class TripSummary(BaseModel):
    name: str
    total_eur_minor: int


class ReportTotalsOut(BaseModel):
    total: MonthTotal
    by_category: list[CategorySpendOut]
    base_vs_trips: BaseVsTrips
    by_country: list[CountrySpend]
    cash_vs_card: CashVsCard
    income_eur_minor: int
    income_sgd_minor: int
    transfers_excluded_eur_minor: int
    emergency: SavingsGoalOut


class ReportTripCardOut(BaseModel):
    name: str
    country: str
    city: str | None
    start: date
    end: date
    days: int
    total_eur_minor: int
    total_sgd_minor: int
    lines: list[CategorySpendOut]


class ReportHighlightsOut(BaseModel):
    monthly_spend: list[MonthSpend]
    biggest_expenses: list[BiggestExpense]
    top_merchants: list[MerchantSpend]
    busiest_days: list[DaySpend]
    most_expensive_trip: TripSummary | None
    least_expensive_trip: TripSummary | None


class BudgetVsActualRow(BaseModel):
    month: date
    category_id: int | None
    category_name: str
    budget_eur_minor: int
    spent_eur_minor: int


class ReportBudgetVsActualOut(BaseModel):
    rows: list[BudgetVsActualRow]


class DataCoverageOut(BaseModel):
    date_span_start: date | None
    date_span_end: date | None
    transaction_count: int
    unreviewed_count: int


class ReportPreviewOut(BaseModel):
    profile: ReportProfileOut
    totals: ReportTotalsOut
    trip_cards: list[ReportTripCardOut]
    highlights: ReportHighlightsOut
    budget_vs_actual: ReportBudgetVsActualOut
    coverage: DataCoverageOut
