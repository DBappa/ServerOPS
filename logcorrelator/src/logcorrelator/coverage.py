"""Coverage and missing-evidence analysis."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

from .models import CoverageReport, IncidentCluster, NormalizedLog


def compute_coverage(cluster: IncidentCluster, records: Iterable[NormalizedLog], config: Dict[str, Any]) -> CoverageReport:
    """Compute source and key coverage for a cluster."""
    by_id = {record.record_id: record for record in records}
    cluster_records = [by_id[record_id] for record_id in cluster.record_ids if record_id in by_id]
    topology = list(config.get("correlation", {}).get("topology", []))
    present = [system for system in topology if any(record.source_system == system for record in cluster_records)]
    missing = [system for system in topology if system not in present]

    key_names = ["correlation_id", "case_id", "process_id"]
    populated = []
    null = []
    for key_name in key_names:
        if any(getattr(record, key_name) for record in cluster_records):
            populated.append(key_name)
        else:
            null.append(key_name)

    chain_has_gaps = bool(missing)
    evidence_is_thin = len(cluster_records) < 3 or len(cluster.evidence_links) < 2 or len(present) < 2
    notes = []
    if missing:
        notes.append("missing expected system(s): %s" % ", ".join(missing))
    if evidence_is_thin:
        notes.append("evidence is thin for confident end-to-end RCA")
    if cluster.anomalies:
        notes.extend(cluster.anomalies)

    return CoverageReport(
        present_systems=present,
        missing_systems=missing,
        populated_keys=populated,
        null_keys=null,
        chain_has_gaps=chain_has_gaps,
        evidence_is_thin=evidence_is_thin,
        notes=notes,
    )
