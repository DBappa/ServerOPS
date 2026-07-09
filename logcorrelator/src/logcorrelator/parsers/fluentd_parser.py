"""FluentD log parser."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Optional

from ..models import NormalizedLog, Severity
from .base import BaseParser


class FluentDParser(BaseParser):
    """Parse synthetic FluentD JSON-forwarded logs."""

    source_system = "fluentd"
    pattern = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}) (?P<body>\{.*\})$")

    def can_parse(self, raw_line: str) -> bool:
        """Return whether this looks like a FluentD line."""
        return bool(self.pattern.match(raw_line))

    def parse(self, raw_line: str) -> Optional[NormalizedLog]:
        """Parse a FluentD line."""
        match = self.pattern.match(raw_line)
        if not match:
            return None
        try:
            timestamp = datetime.strptime(match.group("ts"), "%Y-%m-%dT%H:%M:%S")
            payload = json.loads(match.group("body"))
            severity = Severity.from_string(str(payload.get("level", "")))
        except (ValueError, TypeError, json.JSONDecodeError):
            return None
        return NormalizedLog(
            timestamp=timestamp,
            source_system=self.source_system,
            severity=severity,
            message=str(payload.get("message") or ""),
            case_id=payload.get("caseId"),
            process_id=payload.get("processId"),
            correlation_id=payload.get("corr"),
            host=payload.get("host"),
            server=payload.get("server"),
            service=payload.get("service"),
            api=payload.get("api"),
            exception=payload.get("exception"),
            error_code=payload.get("errorCode"),
            thread=payload.get("thread"),
            tags=list(payload.get("tags") or []),
            raw=raw_line,
        )
