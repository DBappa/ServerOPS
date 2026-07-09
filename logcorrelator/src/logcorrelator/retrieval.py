"""First-stage source file retrieval and time-window narrowing."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .input_handler import InvestigationInput
from .merge import RawLogEntry


LOGGER = logging.getLogger(__name__)


class SourceRetriever:
    """Read configured source logs and keep only lines in the investigation window."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root

    def retrieve(self, source_config: Dict[str, Any], investigation: InvestigationInput) -> List[RawLogEntry]:
        """Return in-window raw log entries for one configured source."""
        path = self.repo_root / source_config["path"]
        timestamp_format = source_config["timestamp_format"]
        entries = []
        if not path.exists():
            LOGGER.warning("source path does not exist: %s", path)
            return entries
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for line_number, raw in enumerate(handle, 1):
                raw_line = raw.rstrip("\n")
                if not raw_line.strip():
                    continue
                timestamp = self._parse_prefix_timestamp(raw_line, timestamp_format)
                if timestamp is None:
                    LOGGER.warning("skipping unparseable timestamp %s:%s", path, line_number)
                    continue
                if investigation.start_time <= timestamp <= investigation.end_time:
                    entries.append(
                        RawLogEntry(
                            source_name=source_config["name"],
                            parser_id=source_config["parser_id"],
                            raw_line=raw_line,
                            timestamp_candidate=timestamp,
                        )
                    )
        return entries

    @staticmethod
    def _parse_prefix_timestamp(raw_line: str, timestamp_format: str) -> Optional[datetime]:
        """Parse a timestamp at the beginning of a raw line."""
        candidate = SourceRetriever._timestamp_candidate(raw_line, timestamp_format)
        if not candidate:
            return None
        try:
            return datetime.strptime(candidate, timestamp_format)
        except ValueError:
            return None

    @staticmethod
    def _timestamp_candidate(raw_line: str, timestamp_format: str) -> Optional[str]:
        """Extract a timestamp candidate for the configured source format."""
        patterns = {
            "%Y-%m-%d %H:%M:%S.%f": r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3,6}",
            "%Y-%m-%dT%H:%M:%S.%f": r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3,6}",
            "%Y-%m-%d %H:%M:%S,%f": r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3,6}",
            "%Y-%m-%dT%H:%M:%S": r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}",
            "%d/%b/%Y:%H:%M:%S": r"^\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2}",
        }
        pattern = patterns.get(timestamp_format)
        if pattern:
            match = re.match(pattern, raw_line)
            return match.group(0) if match else None
        probe = datetime(2000, 1, 2, 3, 4, 5, 123000).strftime(timestamp_format)
        return raw_line[: len(probe)]
