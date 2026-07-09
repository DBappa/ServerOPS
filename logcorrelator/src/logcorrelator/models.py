"""Canonical models for log correlation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from typing import Any, Dict, List, Optional


class Severity(IntEnum):
    """Severity with deterministic numeric ordering."""

    TRACE = 10
    DEBUG = 20
    INFO = 30
    WARNING = 40
    ERROR = 50
    CRITICAL = 60
    FATAL = 70

    @classmethod
    def from_string(cls, value: str) -> "Severity":
        """Parse a severity string."""
        normalized = (value or "").strip().upper()
        if normalized == "WARN":
            normalized = "WARNING"
        return cls[normalized]


@dataclass
class NormalizedLog:
    """Canonical normalized log record."""

    timestamp: datetime
    source_system: str
    severity: Severity
    message: str
    case_id: Optional[str] = None
    process_id: Optional[str] = None
    correlation_id: Optional[str] = None
    host: Optional[str] = None
    server: Optional[str] = None
    service: Optional[str] = None
    api: Optional[str] = None
    exception: Optional[str] = None
    error_code: Optional[str] = None
    thread: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    raw: str = ""
    record_id: str = ""

    def __post_init__(self) -> None:
        """Populate stable record ID if it was not supplied."""
        if not self.record_id:
            seed = "%s|%s|%s" % (self.source_system, self.raw, self.timestamp.isoformat())
            self.record_id = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "source_system": self.source_system,
            "severity": self.severity.name,
            "message": self.message,
            "case_id": self.case_id,
            "process_id": self.process_id,
            "correlation_id": self.correlation_id,
            "host": self.host,
            "server": self.server,
            "service": self.service,
            "api": self.api,
            "exception": self.exception,
            "error_code": self.error_code,
            "thread": self.thread,
            "tags": list(self.tags),
            "raw": self.raw,
            "record_id": self.record_id,
        }


@dataclass
class EvidenceLink:
    """Explainable relationship between two log records."""

    left_record_id: str
    right_record_id: str
    evidence_type: str
    reason: str
    weight: int

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "left_record_id": self.left_record_id,
            "right_record_id": self.right_record_id,
            "evidence_type": self.evidence_type,
            "reason": self.reason,
            "weight": self.weight,
        }


@dataclass
class IncidentCluster:
    """Correlated set of log records."""

    cluster_id: str
    record_ids: List[str]
    evidence_links: List[EvidenceLink]
    correlation_summary: str
    confidence: float
    anomalies: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "cluster_id": self.cluster_id,
            "record_ids": list(self.record_ids),
            "evidence_links": [link.to_dict() for link in self.evidence_links],
            "correlation_summary": self.correlation_summary,
            "confidence": self.confidence,
            "anomalies": list(self.anomalies),
        }


@dataclass
class TimelineStep:
    """One chronological incident timeline event."""

    timestamp: datetime
    source_system: str
    severity: Severity
    short_message: str
    record_id: str
    correlation_id: Optional[str]
    case_id: Optional[str]
    process_id: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "source_system": self.source_system,
            "severity": self.severity.name,
            "short_message": self.short_message,
            "record_id": self.record_id,
            "correlation_id": self.correlation_id,
            "case_id": self.case_id,
            "process_id": self.process_id,
        }


@dataclass
class Timeline:
    """Timeline with detected cross-system transitions."""

    steps: List[TimelineStep]
    transitions: List[str]

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "steps": [step.to_dict() for step in self.steps],
            "transitions": list(self.transitions),
        }


@dataclass
class CoverageReport:
    """Structured coverage and missing-evidence report."""

    present_systems: List[str]
    missing_systems: List[str]
    populated_keys: List[str]
    null_keys: List[str]
    chain_has_gaps: bool
    evidence_is_thin: bool
    notes: List[str]

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "present_systems": list(self.present_systems),
            "missing_systems": list(self.missing_systems),
            "populated_keys": list(self.populated_keys),
            "null_keys": list(self.null_keys),
            "chain_has_gaps": self.chain_has_gaps,
            "evidence_is_thin": self.evidence_is_thin,
            "notes": list(self.notes),
        }


@dataclass
class RCAReport:
    """Structured root-cause-analysis result."""

    root_cause: str
    evidence: List[str]
    missing_data: List[str]
    confidence: float
    alternatives: List[str]
    recommended_actions: List[str]
    generated_by: str

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "root_cause": self.root_cause,
            "evidence": list(self.evidence),
            "missing_data": list(self.missing_data),
            "confidence": self.confidence,
            "alternatives": list(self.alternatives),
            "recommended_actions": list(self.recommended_actions),
            "generated_by": self.generated_by,
        }
