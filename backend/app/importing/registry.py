"""The ordered list of available parsers.

Order matters only for ambiguous files; each parser's detect() should be
specific enough that order rarely decides. New parsers are appended here.
"""

from __future__ import annotations

from app.importing.base import StatementParser
from app.importing.parsers.cash_text import CashTextParser
from app.importing.parsers.ocbc import OcbcParser
from app.importing.parsers.revolut import (
    RevolutAccountStatementParser,
    RevolutConsolidatedParser,
    RevolutCsvParser,
)
from app.importing.parsers.youtrip import YouTripParser


def default_parsers() -> list[StatementParser]:
    return [
        YouTripParser(),
        OcbcParser(),
        RevolutCsvParser(),
        RevolutAccountStatementParser(),
        RevolutConsolidatedParser(),
        CashTextParser(),
    ]
