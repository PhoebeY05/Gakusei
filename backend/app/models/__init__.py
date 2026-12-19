"""ORM models package.

Models are added in Task 2 onward. Importing this package must register all
tables on ``app.db.Base.metadata`` for Alembic autogenerate to see them.
"""

from __future__ import annotations

from app.models.account import Account  # noqa: F401
from app.models.budget import Budget, SavingsGoal  # noqa: F401
from app.models.category import Category  # noqa: F401
from app.models.category_rule import CategoryRule  # noqa: F401
from app.models.cost_index import CostIndex  # noqa: F401
from app.models.fx_rate import FxRate  # noqa: F401
from app.models.import_file import ImportFile  # noqa: F401
from app.models.location_period import LocationPeriod  # noqa: F401
from app.models.recurring import RecurringOccurrence, RecurringTemplate  # noqa: F401
from app.models.transaction import Transaction  # noqa: F401
from app.models.trip_profile import TripProfile  # noqa: F401

__all__ = [
    "Account",
    "Budget",
    "Category",
    "CategoryRule",
    "CostIndex",
    "FxRate",
    "ImportFile",
    "LocationPeriod",
    "RecurringOccurrence",
    "RecurringTemplate",
    "SavingsGoal",
    "Transaction",
    "TripProfile",
]
