"""Appian log parser."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from ..models import NormalizedLog, Severity
from .base import BaseParser
from .common import parse_key_values, split_tags


class AppianParser(BaseParser):
    """Parse synthetic Appian logs."""

    source_system = "appian"
    pattern = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3,6}) (?P<sev>\w+) (?P<rest>.*)$")

    def can_parse(self, raw_line: str) -> bool:
        """Return whether this looks like an Appian line."""
        return bool(self.pattern.match(raw_line))

    def parse(self, raw_line: str) -> Optional[NormalizedLog]:
        """Parse an Appian line."""
        match = self.pattern.match(raw_line)
        if not match:
            return None
        try:
            timestamp = datetime.strptime(match.group("ts"), "%Y-%m-%d %H:%M:%S.%f")
            severity = Severity.from_string(match.group("sev"))
        except (KeyError, ValueError):
            return None
        fields = parse_key_values(match.group("rest"))
        message = fields.get("msg") or match.group("rest")
        return NormalizedLog(
            timestamp=timestamp,
            source_system=self.source_system,
            severity=severity,
            message=message,
            case_id=fields.get("caseId"),
            process_id=fields.get("processId"),
            correlation_id=fields.get("corrId"),
            host=fields.get("host"),
            server=fields.get("server"),
            service=fields.get("service"),
            api=fields.get("api"),
            exception=fields.get("exception"),
            error_code=fields.get("errorCode"),
            thread=fields.get("thread"),
            tags=split_tags(fields.get("tags")),
            raw=raw_line,
        )
