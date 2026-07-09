"""Pega log parser."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from ..models import NormalizedLog, Severity
from .base import BaseParser
from .common import parse_key_values, split_tags


class PegaParser(BaseParser):
    """Parse synthetic Pega logs."""

    source_system = "pega"
    pattern = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3,6})\|(?P<sev>\w+)\|(?P<rest>.*)$")

    def can_parse(self, raw_line: str) -> bool:
        """Return whether this looks like a Pega line."""
        return bool(self.pattern.match(raw_line))

    def parse(self, raw_line: str) -> Optional[NormalizedLog]:
        """Parse a Pega line."""
        match = self.pattern.match(raw_line)
        if not match:
            return None
        try:
            timestamp = datetime.strptime(match.group("ts"), "%Y-%m-%dT%H:%M:%S.%f")
            severity = Severity.from_string(match.group("sev"))
        except (KeyError, ValueError):
            return None
        fields = parse_key_values(match.group("rest"))
        return NormalizedLog(
            timestamp=timestamp,
            source_system=self.source_system,
            severity=severity,
            message=fields.get("message") or match.group("rest"),
            case_id=fields.get("case"),
            process_id=fields.get("process"),
            correlation_id=fields.get("corr"),
            host=fields.get("host"),
            server=fields.get("server"),
            service=fields.get("service"),
            api=fields.get("api"),
            exception=fields.get("exception"),
            error_code=fields.get("error"),
            thread=fields.get("thread"),
            tags=split_tags(fields.get("tags")),
            raw=raw_line,
        )
