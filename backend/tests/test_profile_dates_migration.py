"""Exercise the migration on a populated parent table with foreign keys enabled."""

import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_profile_date_migration_preserves_existing_rows_and_foreign_keys():
    path = Path(__file__).parents[1] / "alembic/versions/9d82f41cba10_add_profile_dates.py"
    spec = importlib.util.spec_from_file_location("profile_dates_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        connection.exec_driver_sql("CREATE TABLE trip_profiles (id INTEGER PRIMARY KEY, name TEXT)")
        connection.exec_driver_sql(
            "CREATE TABLE transactions (id INTEGER PRIMARY KEY, "
            "profile_id INTEGER REFERENCES trip_profiles(id))"
        )
        connection.exec_driver_sql("INSERT INTO trip_profiles VALUES (1, 'Existing trip')")
        connection.exec_driver_sql("INSERT INTO transactions VALUES (1, 1)")
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        assert connection.exec_driver_sql("SELECT * FROM trip_profiles").one() == (
            1, "Existing trip", None, None,
        )
        connection.exec_driver_sql(
            "UPDATE trip_profiles SET start_date='2027-01-01', end_date='2027-05-31'"
        )
        with pytest.raises(sa.exc.IntegrityError):
            connection.exec_driver_sql("UPDATE trip_profiles SET end_date='2026-12-31'")
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        migration.downgrade()
        assert connection.exec_driver_sql("SELECT * FROM trip_profiles").one() == (
            1, "Existing trip",
        )
        assert connection.exec_driver_sql("SELECT * FROM transactions").one() == (1, 1)
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
