from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from logcorrelator.coverage import compute_coverage
from logcorrelator.models import IncidentCluster, NormalizedLog, Severity


class CoverageTests(unittest.TestCase):
    def test_missing_topology_hop_is_reported(self) -> None:
        record = NormalizedLog(datetime(2024, 1, 1, 10, 15, 0), "appian", Severity.ERROR, "a", correlation_id="K", raw="a")
        cluster = IncidentCluster("c", [record.record_id], [], "", 0.4, [])
        coverage = compute_coverage(cluster, [record], {"correlation": {"topology": ["appian", "pega", "mule"]}})
        self.assertEqual(coverage.present_systems, ["appian"])
        self.assertEqual(coverage.missing_systems, ["pega", "mule"])
        self.assertTrue(coverage.chain_has_gaps)


if __name__ == "__main__":
    unittest.main()
