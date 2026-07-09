from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from logcorrelator.input_handler import parse_investigation_input
from logcorrelator.orchestrator import run_pipeline


class EndToEndTests(unittest.TestCase):
    def test_full_offline_pipeline_on_samples(self) -> None:
        with (ROOT / "config" / "pipeline.json").open("r", encoding="utf-8") as handle:
            pipeline = json.load(handle)
        with (ROOT / "config" / "sources.json").open("r", encoding="utf-8") as handle:
            sources = json.load(handle)
        investigation = parse_investigation_input("10:15:00", "10:16:00", "2024-01-01")
        result = run_pipeline(investigation, pipeline, sources, ROOT, "offline")
        self.assertGreaterEqual(len(result.coverage.present_systems), 5)
        self.assertGreater(len(result.timeline.steps), 0)
        report = result.rca_report
        self.assertTrue(report.root_cause)
        self.assertTrue(report.evidence)
        self.assertTrue(report.missing_data)
        self.assertGreaterEqual(report.confidence, 0.5)
        self.assertTrue(report.alternatives)
        self.assertTrue(report.recommended_actions)
        self.assertEqual(report.generated_by, "offline_stub")


if __name__ == "__main__":
    unittest.main()
