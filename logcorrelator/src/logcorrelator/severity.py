"""Deterministic severity filtering."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

from .models import NormalizedLog, Severity


def filter_records(records: Iterable[NormalizedLog], config: Dict[str, Any]) -> List[NormalizedLog]:
    """Apply severity policy and retain INFO records near retained warning/error records."""
    policy = config.get("severity", {})
    drop = set(policy.get("drop", ["TRACE", "DEBUG"]))
    keep = set(policy.get("keep", ["WARNING", "ERROR", "CRITICAL", "FATAL"]))
    window_seconds = int(policy.get("info_context_window_seconds", 5))

    sorted_records = sorted(records, key=lambda record: (record.timestamp, record.source_system, record.record_id))
    retained_warn_plus = [
        record for record in sorted_records if record.severity.name in keep and record.severity.name not in drop
    ]
    retained = []
    for record in sorted_records:
        if record.severity.name in drop:
            continue
        if record.severity.name in keep:
            retained.append(record)
            continue
        if record.severity == Severity.INFO:
            for anchor in retained_warn_plus:
                delta = abs((record.timestamp - anchor.timestamp).total_seconds())
                shares_context = (
                    _same_nonempty(record.correlation_id, anchor.correlation_id)
                    or _same_nonempty(record.case_id, anchor.case_id)
                    or _same_nonempty(record.process_id, anchor.process_id)
                    or record.source_system == anchor.source_system
                )
                if delta <= window_seconds and shares_context:
                    retained.append(record)
                    break
    return retained


def _same_nonempty(left: str, right: str) -> bool:
    return bool(left and right and left == right)
