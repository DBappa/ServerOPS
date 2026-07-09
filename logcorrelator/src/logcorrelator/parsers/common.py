"""Parser helpers."""

from __future__ import annotations

import re
from typing import Dict, List, Optional


KEY_VALUE_RE = re.compile(r"(\w+)=((?:\"[^\"]*\")|(?:\S+))")


def parse_key_values(text: str) -> Dict[str, str]:
    """Parse simple key=value fields from a log message."""
    fields = {}
    for match in KEY_VALUE_RE.finditer(text):
        value = match.group(2)
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        fields[match.group(1)] = value
    return fields


def split_tags(value: Optional[str]) -> List[str]:
    """Split comma-separated tags."""
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]
