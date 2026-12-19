"""Idempotent seeding of starter categories and cash accounts.

Run on startup. Safe to call repeatedly: it only inserts rows that are missing,
keyed by the stable ``slug`` (categories) and identity (accounts).
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.account import Account
from app.models.base import AccountKind, CategoryGroup
from app.models.category import Category
from app.models.category_rule import CategoryRule, MatchType
from app.models.location_period import LocationPeriod
from app.models.trip_profile import TripProfile
from app.profiles.service import active_profile_id, create_profile, get_active_profile
from app.recommend.cost_index import CostIndexService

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


def seed_default_profile(session: Session) -> None:
    """Create and activate a default trip profile on a fresh DB.

    Named after the configured home base (e.g. "Dublin 2027") and populated from
    env/defaults. No-op once any profile exists.
    """
    if get_active_profile(session) is not None:
        return
    if session.scalar(select(func.count()).select_from(TripProfile)):
        return
    settings = get_settings()
    name = f"{_base_city(settings.home_timezone)} 2027"
    create_profile(session, {"name": name}, activate=True)


def _base_city(home_timezone: str) -> str:
    """A human label for the default profile from the home timezone (best-effort)."""
    tail = home_timezone.rsplit("/", 1)[-1]
    return tail.replace("_", " ") or "Trip"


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


def seed_base_location(session: Session) -> None:
    """Create the Dublin base period if no base exists yet.

    Spans the exchange semester (Jan 1 – Jun 1, 2027) in the configured home
    timezone. The user can edit or extend it on the Trips page.
    """
    profile_id = active_profile_id(session)
    existing_base = session.scalar(
        select(LocationPeriod).where(
            LocationPeriod.is_base.is_(True),
            LocationPeriod.profile_id == profile_id,
        )
    )
    if existing_base is not None:
        return
    profile = get_active_profile(session)
    home_country = profile.home_country if profile else get_settings().home_country
    home_timezone = profile.home_timezone if profile else get_settings().home_timezone
    tz = ZoneInfo(home_timezone)
    start = datetime(2027, 1, 1, 0, 0, tzinfo=tz)
    end = datetime(2027, 6, 1, 0, 0, tzinfo=tz)
    session.add(
        LocationPeriod(
            profile_id=profile_id,
            name="Dublin base",
            country=home_country,
            city="Dublin",
            timezone=home_timezone,
            start_utc=start.astimezone(ZoneInfo("UTC")),
            end_utc=end.astimezone(ZoneInfo("UTC")),
            is_base=True,
        )
    )


# (category slug, [merchant substrings]) for starter auto-categorisation rules.
SEED_RULES: dict[str, list[str]] = {
    "transport": [
        "bus mrt", "busmrt", "leap", "dublin bus", "irish rail", "luas",
        "uber", "bolt", "freenow", "transport for ireland", "grab",
    ],
    "food": [
        "tesco", "lidl", "aldi", "dunnes", "spar", "centra", "supervalu",
        "marks spencer food", "carrefour", "koi", "heytea", "mcdonald",
    ],
    "accommodation": ["rent", "accommodation", "residence", "landlord"],
    "academic": [
        "amazon", "book", "printing", "chatgpt", "openai", "spotify",
        "notion", "github", "coursera",
    ],
    "social": ["pub", "bar", "cinema", "guinness", "club", "wetherspoon"],
}


def seed_rules(session: Session) -> None:
    if session.scalar(select(CategoryRule)) is not None:
        return  # already seeded
    cats = {c.slug: c.id for c in session.scalars(select(Category)).all()}
    for slug, patterns in SEED_RULES.items():
        category_id = cats.get(slug)
        if category_id is None:
            continue
        for pattern in patterns:
            session.add(
                CategoryRule(
                    pattern=pattern,
                    match_type=MatchType.contains,
                    category_id=category_id,
                    priority=100,
                    is_user=False,
                )
            )


def seed_cost_indices(session: Session) -> None:
    CostIndexService(session).seed_snapshot()


def seed_all(session: Session) -> None:
    # The active profile must exist before any per-profile row is stamped.
    seed_default_profile(session)
    seed_categories(session)
    seed_cash_accounts(session)
    seed_base_location(session)
    # Rules need category ids, so commit categories first.
    session.commit()
    seed_rules(session)
    seed_cost_indices(session)
    session.commit()
