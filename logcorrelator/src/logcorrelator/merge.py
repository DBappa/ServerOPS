"""Raw line merge helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional


@dataclass
class RawLogEntry:
    """In-window raw line before source-specific normalization."""

    source_name: str
    parser_id: str
    raw_line: str
    timestamp_candidate: Optional[datetime]


def merge_raw_entries(groups: Iterable[Iterable[RawLogEntry]]) -> List[RawLogEntry]:
    """Merge source-specific raw entries into a stable timestamp order."""
    merged = []
    for group in groups:
        merged.extend(group)
    return sorted(
        merged,
        key=lambda item: (
            item.timestamp_candidate or datetime.min,
            item.source_name,
            item.raw_line,
        ),
    )
