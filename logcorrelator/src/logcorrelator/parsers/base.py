"""Parser interface."""

from __future__ import annotations

from typing import Optional

from ..models import NormalizedLog


class BaseParser:
    """Base source parser interface."""

    source_system = ""

    def can_parse(self, raw_line: str) -> bool:
        """Return whether this parser can parse the line."""
        raise NotImplementedError

    def parse(self, raw_line: str) -> Optional[NormalizedLog]:
        """Parse a raw line into a normalized log, or None."""
        raise NotImplementedError
