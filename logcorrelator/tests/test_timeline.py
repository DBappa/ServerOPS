from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from logcorrelator.models import EvidenceLink, IncidentCluster, NormalizedLog, Severity
from logcorrelator.timeline import build_timeline, render_timeline


class TimelineTests(unittest.TestCase):
    def test_chronological_order_and_transitions(self) -> None:
        base = datetime(2024, 1, 1, 10, 15, 0)
        later = NormalizedLog(base + timedelta(seconds=2), "mule", Severity.ERROR, "mule", correlation_id="K", raw="mule")
        earlier = NormalizedLog(base, "appian", Severity.ERROR, "appian", correlation_id="K", raw="appian")
        cluster = IncidentCluster("c", [later.record_id, earlier.record_id], [EvidenceLink(earlier.record_id, later.record_id, "correlation_id", "shared correlation_id=K", 100)], "", 0.9, [])
        timeline = build_timeline(cluster, [later, earlier])
        self.assertEqual([step.source_system for step in timeline.steps], ["appian", "mule"])
        self.assertEqual(timeline.transitions, ["appian -> mule"])
        self.assertIn("handoff to MULE", render_timeline(timeline))


if __name__ == "__main__":
    unittest.main()
