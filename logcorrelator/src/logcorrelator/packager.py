"""Bounded evidence package construction."""

from __future__ import annotations

from typing import Any, Dict, Iterable

from .models import CoverageReport, IncidentCluster, NormalizedLog, Timeline


def build_evidence_package(
    cluster: IncidentCluster,
    records: Iterable[NormalizedLog],
    timeline: Timeline,
    coverage: CoverageReport,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """Build a small deterministic JSON-serializable evidence package."""
    max_lines = int(config.get("packager", {}).get("max_excerpt_lines", 40))
    by_id = {record.record_id: record for record in records}
    cluster_records = [
        by_id[record_id]
        for record_id in cluster.record_ids
        if record_id in by_id
    ]
    cluster_records = sorted(cluster_records, key=lambda record: (record.timestamp, record.source_system, record.record_id))
    excerpts = [record.to_dict() for record in cluster_records[:max_lines]]
    return {
        "cluster": cluster.to_dict(),
        "timeline": timeline.to_dict(),
        "evidence_links": [link.to_dict() for link in cluster.evidence_links],
        "coverage": coverage.to_dict(),
        "normalized_log_excerpts": excerpts,
    }
