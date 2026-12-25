"""Rename the default Dublin location label."""

from alembic import op
import sqlalchemy as sa

revision = "b70c91d48e12"
down_revision = "9d82f41cba10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text(
        "UPDATE location_periods SET name = 'Dublin' "
        "WHERE name = 'Dublin base' AND is_base = 1"
    ))


def downgrade() -> None:
    # Keep the renamed label: existing user-named Dublin rows cannot be distinguished.
    pass
