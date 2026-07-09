from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from logcorrelator.models import Severity
from logcorrelator.parsers.appian_parser import AppianParser
from logcorrelator.parsers.fluentd_parser import FluentDParser
from logcorrelator.parsers.mule_parser import MuleParser
from logcorrelator.parsers.nodematrix_parser import NodeMatrixParser
from logcorrelator.parsers.pega_parser import PegaParser


class ParserTests(unittest.TestCase):
    def test_each_parser_maps_native_format(self) -> None:
        cases = [
            (
                AppianParser(),
                '2024-01-01 10:15:00.114 ERROR [server=appian-1 host=app01 thread=t] caseId=C processId=P corrId=K service=S api=A errorCode=E exception=X msg="failed"',
            ),
            (
                PegaParser(),
                '2024-01-01T10:15:00.480|ERROR|host=h server=s thread=t case=C process=P corr=K service=S api=A error=E exception=X message="failed"',
            ),
            (
                MuleParser(),
                '2024-01-01 10:15:00,900 [t] CRITICAL host=h server=s service=S api=A correlationId=K caseId=C processId=P errorCode=E exception=X msg="failed"',
            ),
            (
                FluentDParser(),
                '2024-01-01T10:15:01 {"level":"ERROR","host":"h","server":"s","thread":"t","caseId":"C","processId":"P","corr":"K","service":"S","api":"A","exception":"X","errorCode":"E","tags":["x"],"message":"failed"}',
            ),
            (
                NodeMatrixParser(),
                '01/Jan/2024:10:15:02 node-a ERROR server=s thread=t case=C process=P corr=K service=S api=A code=E exception=X msg="failed"',
            ),
        ]
        for parser, raw in cases:
            record = parser.parse(raw)
            self.assertIsNotNone(record)
            self.assertEqual(record.correlation_id, "K")
            self.assertEqual(record.case_id, "C")
            self.assertEqual(record.process_id, "P")
            self.assertIn(record.severity, (Severity.ERROR, Severity.CRITICAL))
            self.assertTrue(record.record_id)

    def test_malformed_lines_return_none(self) -> None:
        self.assertIsNone(AppianParser().parse("not a valid log line"))
        self.assertIsNone(FluentDParser().parse("2024-01-01T10:15:01 {bad json"))


if __name__ == "__main__":
    unittest.main()
