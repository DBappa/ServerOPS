"""Incident timeline building and rendering."""

from __future__ import annotations

from typing import Dict, Iterable, List

from .models import IncidentCluster, NormalizedLog, Timeline, TimelineStep


def build_timeline(cluster: IncidentCluster, records: Iterable[NormalizedLog]) -> Timeline:
    """Build chronological timeline for one cluster."""
    by_id = {record.record_id: record for record in records}
    cluster_records = sorted(
        [by_id[record_id] for record_id in cluster.record_ids if record_id in by_id],
        key=lambda record: (record.timestamp, record.source_system, record.record_id),
    )
    steps = [
        TimelineStep(
            timestamp=record.timestamp,
            source_system=record.source_system,
            severity=record.severity,
            short_message=_shorten(record.message),
            record_id=record.record_id,
            correlation_id=record.correlation_id,
            case_id=record.case_id,
            process_id=record.process_id,
        )
        for record in cluster_records
    ]
    transitions = []
    for left, right in zip(steps, steps[1:]):
        if left.source_system != right.source_system:
            transitions.append("%s -> %s" % (left.source_system, right.source_system))
    return Timeline(steps=steps, transitions=transitions)


def render_timeline(timeline: Timeline) -> str:
    """Render an ASCII/plaintext incident timeline."""
    lines = []
    transition_lookup = _transition_lookup(timeline)
    for index, step in enumerate(timeline.steps):
        key_bits = []
        if step.correlation_id:
            key_bits.append("corrId=%s" % step.correlation_id)
        if step.case_id:
            key_bits.append("caseId=%s" % step.case_id)
        if step.process_id:
            key_bits.append("processId=%s" % step.process_id)
        suffix = " " + " ".join(key_bits) if key_bits else ""
        lines.append(
            "%s  %-11s %-9s %s%s"
            % (
                step.timestamp.strftime("%H:%M:%S.%f")[:-3],
                step.source_system.upper(),
                step.severity.name,
                step.short_message,
                suffix,
            )
        )
        transition = transition_lookup.get(index)
        if transition:
            lines.append("-> handoff to %s" % transition.split(" -> ")[1].upper())
    return "\n".join(lines)


def _transition_lookup(timeline: Timeline) -> Dict[int, str]:
    lookup = {}
    transition_index = 0
    for index, (left, right) in enumerate(zip(timeline.steps, timeline.steps[1:])):
        if left.source_system != right.source_system:
            lookup[index] = timeline.transitions[transition_index]
            transition_index += 1
    return lookup


def _shorten(message: str, limit: int = 120) -> str:
    compact = " ".join((message or "").split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 3] + "..."
