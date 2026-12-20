"""Add optional trip profile date ranges.

Revision ID: 9d82f41cba10
Revises: 2e33a70e7afc
"""

from alembic import op
import sqlalchemy as sa

revision = "9d82f41cba10"
down_revision = "2e33a70e7afc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ADD COLUMN preserves this parent table and all referencing foreign keys.
    op.add_column("trip_profiles", sa.Column("start_date", sa.Date(), nullable=True))
    op.add_column("trip_profiles", sa.Column(
        "end_date", sa.Date(),
        sa.CheckConstraint(
            "(start_date IS NULL AND end_date IS NULL) OR "
            "(start_date IS NOT NULL AND end_date IS NOT NULL AND end_date >= start_date)",
            name="ck_profile_dates",
        ),
        nullable=True,
    ))


def downgrade() -> None:
    op.drop_column("trip_profiles", "end_date")
    op.drop_column("trip_profiles", "start_date")
