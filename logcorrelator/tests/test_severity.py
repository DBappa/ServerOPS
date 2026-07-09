from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from logcorrelator.models import NormalizedLog, Severity
from logcorrelator.severity import filter_records


class SeverityTests(unittest.TestCase):
    def test_policy_drops_debug_trace_and_keeps_context_info(self) -> None:
        base = datetime(2024, 1, 1, 10, 15, 0)
        records = [
            self.record(base, Severity.DEBUG, "debug"),
            self.record(base, Severity.TRACE, "trace"),
            self.record(base + timedelta(seconds=1), Severity.ERROR, "error"),
            self.record(base + timedelta(seconds=3), Severity.INFO, "near"),
            self.record(base + timedelta(seconds=30), Severity.INFO, "far"),
        ]
        kept = filter_records(records, {"severity": {"drop": ["TRACE", "DEBUG"], "keep": ["WARNING", "ERROR", "CRITICAL", "FATAL"], "info_context_window_seconds": 5}})
        messages = [record.message for record in kept]
        self.assertEqual(messages, ["error", "near"])

    @staticmethod
    def record(timestamp: datetime, severity: Severity, message: str) -> NormalizedLog:
        return NormalizedLog(
            timestamp=timestamp,
            source_system="appian",
            severity=severity,
            message=message,
            correlation_id="K",
            raw=message,
        )


if __name__ == "__main__":
    unittest.main()
