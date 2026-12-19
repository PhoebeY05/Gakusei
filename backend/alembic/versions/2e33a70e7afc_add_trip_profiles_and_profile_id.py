"""add trip profiles and profile_id

Revision ID: 2e33a70e7afc
Revises: 7585a432efb5
Create Date: 2027-01-05 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2e33a70e7afc'
down_revision: Union[str, Sequence[str], None] = '7585a432efb5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Per-profile tables that gain a nullable profile_id FK + index.
_PROFILE_TABLES = (
    "transactions",
    "location_periods",
    "import_files",
    "budgets",
    "savings_goals",
    "recurring_templates",
    "recurring_occurrences",
)


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "trip_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("inbox_dir", sa.String(length=1024), nullable=True),
        sa.Column("home_country", sa.String(length=2), nullable=False),
        sa.Column("home_timezone", sa.String(length=64), nullable=False),
        sa.Column("primary_currency", sa.String(length=3), nullable=False),
        sa.Column("secondary_currency", sa.String(length=3), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    for table in _PROFILE_TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column("profile_id", sa.Integer(), nullable=True))
            batch_op.create_index(
                batch_op.f(f"ix_{table}_profile_id"), ["profile_id"], unique=False
            )
            batch_op.create_foreign_key(
                f"fk_{table}_profile_id_trip_profiles",
                "trip_profiles",
                ["profile_id"],
                ["id"],
            )

    # Replace import_files sha256 uniqueness with a per-profile one so the same
    # statement can import independently into two profiles.
    with op.batch_alter_table("import_files", schema=None) as batch_op:
        batch_op.drop_constraint("uq_import_sha256", type_="unique")
        batch_op.create_unique_constraint(
            "uq_import_profile_sha256", ["profile_id", "sha256"]
        )

    # Budgets are per-profile: uniqueness is per (profile, category, month).
    with op.batch_alter_table("budgets", schema=None) as batch_op:
        batch_op.drop_constraint("uq_budget_category_month", type_="unique")
        batch_op.create_unique_constraint(
            "uq_budget_profile_category_month", ["profile_id", "category_id", "month"]
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("budgets", schema=None) as batch_op:
        batch_op.drop_constraint("uq_budget_profile_category_month", type_="unique")
        batch_op.create_unique_constraint(
            "uq_budget_category_month", ["category_id", "month"]
        )

    with op.batch_alter_table("import_files", schema=None) as batch_op:
        batch_op.drop_constraint("uq_import_profile_sha256", type_="unique")
        batch_op.create_unique_constraint("uq_import_sha256", ["sha256"])

    for table in _PROFILE_TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(
                f"fk_{table}_profile_id_trip_profiles", type_="foreignkey"
            )
            batch_op.drop_index(batch_op.f(f"ix_{table}_profile_id"))
            batch_op.drop_column("profile_id")

    op.drop_table("trip_profiles")
