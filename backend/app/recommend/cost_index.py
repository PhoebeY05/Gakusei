"""Cost-index resolution and bundled-snapshot seeding.

The service resolves a country/category price-level index through a chain that
never raises, so recommendations keep working fully offline:

  1. An exact cached row for the (country, category) at the best year.
  2. A live network fetch-on-miss, only when ``allow_network`` (gated behind the
     ``BUDGET_RECOMMEND_ALLOW_NETWORK`` setting, default false so tests and the
     offline-first default stay off the network).
  3. The latest cached row for the pair.
  4. The bundled snapshot default (Eurostat per-category index, or the World
     Bank overall index for the UK gap, or a neutral EU=100).

``seed_snapshot`` inserts the bundled rows idempotently, keyed by identity like
``app/seed.py`` so a fresh DB and the conftest ``seed_all`` fixture both have
indices. ``city_multiplier`` reads the bundled city table.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.cost_index import CostIndex

_SNAPSHOT_PATH = Path(__file__).resolve().parent / "cost_index_snapshot.json"

SOURCE_EUROSTAT = "eurostat"
SOURCE_WORLDBANK = "worldbank"

# Spending-category slugs carrying a per-category index.
CATEGORY_SLUGS = ("accommodation", "academic", "food", "transport", "social")


@lru_cache(maxsize=1)
def load_snapshot() -> dict:
    """Load and cache the bundled cost-index snapshot."""
    with _SNAPSHOT_PATH.open(encoding="utf-8") as fh:
        return json.load(fh)


@dataclass(frozen=True)
class ResolvedIndex:
    country: str
    category_slug: str | None
    index_value: Decimal
    source: str
    origin: str  # "cache" | "network" | "latest" | "snapshot"


class CostIndexService:
    def __init__(self, session: Session, *, http_client: httpx.Client | None = None):
        self.session = session
        self._http = http_client
        self._snapshot = load_snapshot()

    # --- Snapshot seeding ---

    def seed_snapshot(self) -> int:
        """Insert the bundled cost-index rows idempotently. Returns rows added."""
        year = int(self._snapshot["year"])
        added = 0
        for country, by_cat in self._snapshot["eurostat"].items():
            for slug, value in by_cat.items():
                added += self._insert_if_missing(
                    country=country,
                    category_slug=slug,
                    index_value=Decimal(str(value)),
                    year=year,
                    source=SOURCE_EUROSTAT,
                )
        for country, value in self._snapshot["worldbank"].items():
            added += self._insert_if_missing(
                country=country,
                category_slug=None,
                index_value=Decimal(str(value)),
                year=year,
                source=SOURCE_WORLDBANK,
            )
        self.session.flush()
        return added

    def _insert_if_missing(
        self,
        *,
        country: str,
        category_slug: str | None,
        index_value: Decimal,
        year: int,
        source: str,
    ) -> int:
        existing = self.session.scalar(
            select(CostIndex).where(
                CostIndex.country == country,
                CostIndex.category_slug.is_(None)
                if category_slug is None
                else CostIndex.category_slug == category_slug,
                CostIndex.year == year,
                CostIndex.source == source,
            )
        )
        if existing is not None:
            return 0
        self.session.add(
            CostIndex(
                country=country,
                category_slug=category_slug,
                index_value=str(index_value),
                year=year,
                source=source,
            )
        )
        return 1

    # --- Cache access ---

    def _cached_exact(
        self, country: str, category_slug: str | None
    ) -> CostIndex | None:
        return self.session.scalar(
            select(CostIndex)
            .where(
                CostIndex.country == country,
                CostIndex.category_slug.is_(None)
                if category_slug is None
                else CostIndex.category_slug == category_slug,
            )
            .order_by(CostIndex.year.desc())
            .limit(1)
        )

    # --- Resolution ---

    def has_eurostat(self, country: str) -> bool:
        """Whether the country carries Eurostat per-category indices."""
        return country in self._snapshot["eurostat"]

    def index_source(self, country: str) -> str:
        """The index source a country resolves against ('eurostat'|'worldbank')."""
        return SOURCE_EUROSTAT if self.has_eurostat(country) else SOURCE_WORLDBANK

    def country_index(
        self, country: str, category_slug: str | None, *, allow_network: bool | None = None
    ) -> ResolvedIndex:
        """Resolve a price-level index, degrading gracefully and never raising."""
        if allow_network is None:
            allow_network = get_settings().recommend_allow_network

        exact = self._cached_exact(country, category_slug)
        if exact is not None:
            return ResolvedIndex(
                country,
                category_slug,
                Decimal(str(exact.index_value)),
                exact.source,
                "cache",
            )

        if allow_network:
            fetched = self._fetch(country, category_slug)
            if fetched is not None:
                return fetched

        # Latest cached row for the country's overall index as a looser fallback.
        latest = self._cached_exact(country, None)
        if latest is not None:
            return ResolvedIndex(
                country,
                category_slug,
                Decimal(str(latest.index_value)),
                latest.source,
                "latest",
            )

        return self._snapshot_default(country, category_slug)

    def _snapshot_default(
        self, country: str, category_slug: str | None
    ) -> ResolvedIndex:
        eurostat = self._snapshot["eurostat"].get(country)
        if eurostat is not None:
            if category_slug is not None and category_slug in eurostat:
                value = eurostat[category_slug]
            else:
                # Overall = mean of the per-category indices.
                value = sum(eurostat.values()) / len(eurostat)
            return ResolvedIndex(
                country, category_slug, Decimal(str(value)), SOURCE_EUROSTAT, "snapshot"
            )
        worldbank = self._snapshot["worldbank"].get(country)
        if worldbank is not None:
            return ResolvedIndex(
                country,
                category_slug,
                Decimal(str(worldbank)),
                SOURCE_WORLDBANK,
                "snapshot",
            )
        # Unknown country: neutral EU=100.
        return ResolvedIndex(
            country, category_slug, Decimal(100), SOURCE_EUROSTAT, "snapshot"
        )

    def _fetch(self, country: str, category_slug: str | None) -> ResolvedIndex | None:
        """Minimal live fetcher placeholder.

        The bundled snapshot is the source of truth, so no live endpoint is
        wired yet; the hook exists so the fallback chain is real. Any failure
        returns None and resolution continues down the chain.
        """
        return None

    def baseline_per_day(self) -> dict[str, int]:
        """EU=100 per-category per-day baseline EUR minor units."""
        return dict(self._snapshot["baseline_per_day_eur"])

    # --- City multipliers ---

    def city_multiplier(self, city: str) -> Decimal:
        """Intra-country cost multiplier for a city (1.0 if unknown)."""
        entry = self._snapshot["city_multipliers"].get(city)
        if entry is None:
            return Decimal(1)
        return Decimal(str(entry["multiplier"]))

    def destinations(self) -> list[tuple[str, str, Decimal]]:
        """Bundled (city, country, multiplier) tuples for the dropdown."""
        return [
            (city, entry["country"], Decimal(str(entry["multiplier"])))
            for city, entry in self._snapshot["city_multipliers"].items()
        ]

    # --- Live refresh ---

    def refresh(self, *, allow_network: bool = True) -> int:
        """Re-seed from the snapshot (and live rows once a fetcher exists).

        Returns the number of rows added. Offline this is a no-op beyond the
        already-seeded snapshot, so it is safe to call repeatedly.
        """
        return self.seed_snapshot()
