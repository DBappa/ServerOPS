"""NodeMatrix log parser."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from ..models import NormalizedLog, Severity
from .base import BaseParser
from .common import parse_key_values, split_tags


class NodeMatrixParser(BaseParser):
    """Parse synthetic NodeMatrix access/error logs."""

    source_system = "nodematrix"
    pattern = re.compile(r"^(?P<ts>\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2}) (?P<host>\S+) (?P<sev>\w+) (?P<rest>.*)$")

    def can_parse(self, raw_line: str) -> bool:
        """Return whether this looks like a NodeMatrix line."""
        return bool(self.pattern.match(raw_line))

    def parse(self, raw_line: str) -> Optional[NormalizedLog]:
        """Parse a NodeMatrix line."""
        match = self.pattern.match(raw_line)
        if not match:
            return None
        try:
            timestamp = datetime.strptime(match.group("ts"), "%d/%b/%Y:%H:%M:%S")
            severity = Severity.from_string(match.group("sev"))
        except (KeyError, ValueError):
            return None
        fields = parse_key_values(match.group("rest"))
        return NormalizedLog(
            timestamp=timestamp,
            source_system=self.source_system,
            severity=severity,
            message=fields.get("msg") or match.group("rest"),
            case_id=fields.get("case"),
            process_id=fields.get("process"),
            correlation_id=fields.get("corr"),
            host=match.group("host"),
            server=fields.get("server"),
            service=fields.get("service"),
            api=fields.get("api"),
            exception=fields.get("exception"),
            error_code=fields.get("code"),
            thread=fields.get("thread"),
            tags=split_tags(fields.get("tags")),
            raw=raw_line,
        )
