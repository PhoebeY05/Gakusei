"""Cost-index service tests: seeding, resolution and graceful offline fallback."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select

from app.models.cost_index import CostIndex
from app.recommend.cost_index import (
    SOURCE_EUROSTAT,
    SOURCE_WORLDBANK,
    CostIndexService,
)


def _count(session) -> int:
    return len(session.scalars(select(CostIndex)).all())


def test_seed_snapshot_is_idempotent(db_session) -> None:
    # seed_all already seeded indices once; a second call adds nothing.
    svc = CostIndexService(db_session)
    before = _count(db_session)
    added = svc.seed_snapshot()
    db_session.flush()
    assert added == 0
    assert _count(db_session) == before


def test_country_index_returns_cached_value(db_session) -> None:
    svc = CostIndexService(db_session)
    resolved = svc.country_index("PT", "food", allow_network=False)
    assert resolved.origin == "cache"
    assert resolved.source == SOURCE_EUROSTAT
    assert resolved.index_value == Decimal("90.0000")


def test_offline_no_cached_row_returns_snapshot_default(db_session) -> None:
    # Remove every cached row for FR; resolution must fall back to the bundled
    # snapshot default without raising, still offline.
    for row in db_session.scalars(
        select(CostIndex).where(CostIndex.country == "FR")
    ).all():
        db_session.delete(row)
    db_session.flush()

    svc = CostIndexService(db_session)
    resolved = svc.country_index("FR", "social", allow_network=False)
    assert resolved.origin == "snapshot"
    assert resolved.source == SOURCE_EUROSTAT
    assert resolved.index_value == Decimal("112")


def test_gb_resolves_via_worldbank_source(db_session) -> None:
    svc = CostIndexService(db_session)
    assert svc.index_source("GB") == SOURCE_WORLDBANK
    resolved = svc.country_index("GB", "food", allow_network=False)
    assert resolved.source == SOURCE_WORLDBANK
    assert resolved.index_value == Decimal("118.0000")
