"""Deterministic, explainable log correlation."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from itertools import combinations
from typing import Any, Dict, Iterable, List, Set, Tuple

from .models import EvidenceLink, IncidentCluster, NormalizedLog, Severity


STRONG_KEYS = [
    ("correlation_id", "correlation_id", 100),
    ("case_id", "case_id", 80),
    ("process_id", "process_id", 70),
]
ATTR_KEYS = [
    ("service", "service", 30),
    ("api", "api", 25),
    ("host", "host", 20),
    ("server", "server", 20),
    ("exception", "exception", 35),
    ("error_code", "error_code", 35),
]


class UnionFind:
    """Small deterministic union-find."""

    def __init__(self, ids: Iterable[str]) -> None:
        self.parent = {record_id: record_id for record_id in ids}

    def find(self, item: str) -> str:
        """Find the representative for an item."""
        parent = self.parent[item]
        if parent != item:
            self.parent[item] = self.find(parent)
        return self.parent[item]

    def union(self, left: str, right: str) -> None:
        """Union two components using lexical representative stability."""
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root == right_root:
            return
        if left_root < right_root:
            self.parent[right_root] = left_root
        else:
            self.parent[left_root] = right_root


def correlate(records: Iterable[NormalizedLog], config: Dict[str, Any]) -> List[IncidentCluster]:
    """Correlate records into deterministic incident clusters."""
    record_list = sorted(records, key=lambda record: (record.timestamp, record.source_system, record.record_id))
    by_id = {record.record_id: record for record in record_list}
    union_find = UnionFind(by_id.keys())
    links = []

    _link_strong_keys(record_list, union_find, links)
    _link_attribute_reinforcement(record_list, union_find, links, config)

    components = defaultdict(list)
    for record in record_list:
        components[union_find.find(record.record_id)].append(record.record_id)

    clusters = []
    for record_ids in components.values():
        cluster_links = [
            link
            for link in links
            if link.left_record_id in record_ids and link.right_record_id in record_ids
        ]
        cluster_records = [by_id[record_id] for record_id in sorted(record_ids)]
        anomalies = _detect_topology_anomalies(cluster_records, config)
        confidence = _compute_confidence(cluster_records, cluster_links)
        summary = _summarize_cluster(cluster_records, cluster_links)
        cluster_id = _cluster_id(record_ids)
        clusters.append(
            IncidentCluster(
                cluster_id=cluster_id,
                record_ids=sorted(record_ids),
                evidence_links=sorted(
                    cluster_links,
                    key=lambda link: (link.left_record_id, link.right_record_id, link.evidence_type, link.reason),
                ),
                correlation_summary=summary,
                confidence=confidence,
                anomalies=anomalies,
            )
        )

    return sorted(clusters, key=lambda cluster: _rank_key(cluster, by_id), reverse=True)


def _link_strong_keys(records: List[NormalizedLog], union_find: UnionFind, links: List[EvidenceLink]) -> None:
    for attr_name, evidence_type, weight in STRONG_KEYS:
        groups = defaultdict(list)
        for record in records:
            value = getattr(record, attr_name)
            if value:
                groups[value].append(record)
        for value in sorted(groups):
            group = sorted(groups[value], key=lambda record: record.record_id)
            for left, right in combinations(group, 2):
                union_find.union(left.record_id, right.record_id)
                links.append(
                    EvidenceLink(
                        left_record_id=left.record_id,
                        right_record_id=right.record_id,
                        evidence_type=evidence_type,
                        reason="shared %s=%s" % (evidence_type, value),
                        weight=weight,
                    )
                )


def _link_attribute_reinforcement(
    records: List[NormalizedLog],
    union_find: UnionFind,
    links: List[EvidenceLink],
    config: Dict[str, Any],
) -> None:
    temporal_window = int(config.get("correlation", {}).get("temporal_window_seconds", 10))
    for left, right in combinations(records, 2):
        delta = abs((right.timestamp - left.timestamp).total_seconds())
        shared_attrs = []
        weight = 0
        for attr_name, evidence_type, attr_weight in ATTR_KEYS:
            left_value = getattr(left, attr_name)
            right_value = getattr(right, attr_name)
            if left_value and right_value and left_value == right_value:
                shared_attrs.append("%s=%s" % (evidence_type, left_value))
                weight += attr_weight
        if shared_attrs and delta <= temporal_window:
            union_find.union(left.record_id, right.record_id)
            links.append(
                EvidenceLink(
                    left_record_id=left.record_id,
                    right_record_id=right.record_id,
                    evidence_type="attribute_temporal",
                    reason="shared %s within %ss" % (", ".join(shared_attrs), temporal_window),
                    weight=weight + 10,
                )
            )
        elif delta <= temporal_window and union_find.find(left.record_id) == union_find.find(right.record_id):
            links.append(
                EvidenceLink(
                    left_record_id=left.record_id,
                    right_record_id=right.record_id,
                    evidence_type="temporal_support",
                    reason="records already linked by stronger evidence and occur within %ss" % temporal_window,
                    weight=10,
                )
            )


def _detect_topology_anomalies(records: List[NormalizedLog], config: Dict[str, Any]) -> List[str]:
    topology = list(config.get("correlation", {}).get("topology", []))
    if not topology:
        return []
    present = []
    for record in sorted(records, key=lambda item: item.timestamp):
        if record.source_system in topology and record.source_system not in present:
            present.append(record.source_system)
    anomalies = []
    if present:
        first = topology.index(present[0])
        last = topology.index(present[-1])
        expected_slice = topology[first : last + 1]
        missing_between = [system for system in expected_slice if system not in present]
        if missing_between:
            anomalies.append("missing topology hop(s): %s" % ", ".join(missing_between))
    order = [topology.index(system) for system in present if system in topology]
    if order != sorted(order):
        anomalies.append("out-of-order topology sequence: %s" % " -> ".join(present))
    return anomalies


def _compute_confidence(records: List[NormalizedLog], links: List[EvidenceLink]) -> float:
    systems = {record.source_system for record in records}
    severities = {record.severity for record in records}
    total_weight = sum(link.weight for link in links)
    has_strong = any(link.evidence_type in ("correlation_id", "case_id", "process_id") for link in links)
    score = 0.15
    score += min(total_weight / 500.0, 0.35)
    score += min(len(links) * 0.03, 0.15)
    score += min(len(systems) * 0.05, 0.20)
    if has_strong:
        score += 0.10
    if any(severity >= Severity.ERROR for severity in severities):
        score += 0.05
    if any(severity >= Severity.CRITICAL for severity in severities):
        score += 0.05
    return round(min(score, 0.99), 2)


def _summarize_cluster(records: List[NormalizedLog], links: List[EvidenceLink]) -> str:
    systems = sorted({record.source_system for record in records})
    max_severity = max((record.severity for record in records), default=Severity.INFO)
    return "%s record(s) across %s linked by %s evidence item(s); max severity %s" % (
        len(records),
        ", ".join(systems),
        len(links),
        max_severity.name,
    )


def _cluster_id(record_ids: Iterable[str]) -> str:
    seed = "|".join(sorted(record_ids))
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]


def _rank_key(cluster: IncidentCluster, by_id: Dict[str, NormalizedLog]) -> Tuple[int, int, int, int]:
    records = [by_id[record_id] for record_id in cluster.record_ids]
    highest_severity = max(int(record.severity) for record in records)
    systems = len({record.source_system for record in records})
    link_strength = sum(link.weight for link in cluster.evidence_links)
    return highest_severity, systems, link_strength, len(records)
