"""Custom SQLAlchemy column types shared across models."""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator


class JSONList(TypeDecorator):
    """A JSON column that always materialises as a Python list.

    SQLite stores this as JSON text. ``None`` from the database becomes an empty
    list so callers never have to guard against null.
    """

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Any:  # noqa: ANN401
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("JSONList expects a list")
        return value

    def process_result_value(self, value: Any, dialect: Any) -> list:  # noqa: ANN401
        if value is None:
            return []
        return list(value)
