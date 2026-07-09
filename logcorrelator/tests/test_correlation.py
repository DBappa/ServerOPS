from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from logcorrelator.correlation import correlate
from logcorrelator.models import NormalizedLog, Severity


CONFIG = {"correlation": {"temporal_window_seconds": 10, "topology": ["appian", "pega", "mule", "fluentd", "nodematrix"]}}


class CorrelationTests(unittest.TestCase):
    def test_strong_keys_union_and_links_are_explainable(self) -> None:
        base = datetime(2024, 1, 1, 10, 15, 0)
        records = [
            self.record(base, "appian", "ABC-123", "CASE-1", "PROC-1"),
            self.record(base + timedelta(seconds=1), "pega", "ABC-123", "CASE-1", "PROC-1"),
            self.record(base + timedelta(seconds=2), "mule", None, "CASE-2", "PROC-2"),
            self.record(base + timedelta(seconds=3), "fluentd", None, "CASE-2", "PROC-2"),
            self.record(base + timedelta(seconds=50), "nodematrix", "OTHER", "CASE-9", "PROC-9"),
        ]
        clusters = correlate(records, CONFIG)
        sizes = sorted([len(cluster.record_ids) for cluster in clusters], reverse=True)
        self.assertEqual(sizes, [2, 2, 1])
        for cluster in clusters:
            for link in cluster.evidence_links:
                self.assertTrue(link.reason)
                self.assertGreater(link.weight, 0)

    def test_unrelated_records_are_not_merged_by_time_only(self) -> None:
        base = datetime(2024, 1, 1, 10, 15, 0)
        records = [
            self.record(base, "appian", "A", "CA", "PA"),
            self.record(base + timedelta(seconds=1), "pega", "B", "CB", "PB"),
        ]
        clusters = correlate(records, CONFIG)
        self.assertEqual(len(clusters), 2)

    def test_topology_anomaly_is_flagged(self) -> None:
        base = datetime(2024, 1, 1, 10, 15, 0)
        records = [
            self.record(base, "appian", "GAP", "C", "P"),
            self.record(base + timedelta(seconds=1), "mule", "GAP", "C", "P"),
        ]
        clusters = correlate(records, CONFIG)
        self.assertTrue(any("missing topology" in note for note in clusters[0].anomalies))

    @staticmethod
    def record(timestamp: datetime, source: str, corr: str, case: str, proc: str) -> NormalizedLog:
        return NormalizedLog(
            timestamp=timestamp,
            source_system=source,
            severity=Severity.ERROR,
            message=source,
            case_id=case,
            process_id=proc,
            correlation_id=corr,
            raw=source + str(timestamp),
        )


if __name__ == "__main__":
    unittest.main()
