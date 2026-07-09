"""Deterministic offline RCA adapter."""

from __future__ import annotations

from typing import Any, Dict, List

from ..models import RCAReport
from .base import LLMAdapter


class OfflineStubAdapter(LLMAdapter):
    """Generate deterministic RCA from bounded evidence without network calls."""

    def generate_rca(self, evidence_package: Dict[str, Any]) -> RCAReport:
        """Generate a structured RCA report from supplied evidence."""
        timeline_steps = evidence_package.get("timeline", {}).get("steps", [])
        coverage = evidence_package.get("coverage", {})
        cluster = evidence_package.get("cluster", {})
        root_step = self._select_root_step(timeline_steps)
        root_cause = self._root_cause_text(root_step)
        evidence = self._evidence(evidence_package, root_step)
        missing_data = list(coverage.get("notes") or [])
        if not missing_data:
            missing_data = ["No missing evidence detected in the configured topology."]
        confidence = self._confidence(cluster, coverage)
        alternatives = self._alternatives(root_step)
        recommended_actions = self._recommended_actions(root_step, coverage)
        return RCAReport(
            root_cause=root_cause,
            evidence=evidence,
            missing_data=missing_data,
            confidence=confidence,
            alternatives=alternatives,
            recommended_actions=recommended_actions,
            generated_by="offline_stub",
        )

    @staticmethod
    def _select_root_step(steps: List[Dict[str, Any]]) -> Dict[str, Any]:
        priority = {"CRITICAL": 0, "FATAL": 0, "ERROR": 1, "WARNING": 2, "INFO": 3}
        candidates = sorted(
            steps,
            key=lambda step: (
                priority.get(step.get("severity"), 9),
                step.get("timestamp", ""),
                step.get("source_system", ""),
            ),
        )
        return candidates[0] if candidates else {}

    @staticmethod
    def _root_cause_text(step: Dict[str, Any]) -> str:
        if not step:
            return "No correlated evidence was available to determine a probable root cause."
        source = str(step.get("source_system", "unknown")).upper()
        severity = step.get("severity", "UNKNOWN")
        message = step.get("short_message", "")
        return "Probable root cause is the earliest high-severity failure in %s: %s (%s)." % (
            source,
            message,
            severity,
        )

    @staticmethod
    def _evidence(evidence_package: Dict[str, Any], root_step: Dict[str, Any]) -> List[str]:
        evidence = []
        if root_step:
            evidence.append(
                "Timeline root event %s %s %s: %s"
                % (
                    root_step.get("timestamp"),
                    str(root_step.get("source_system", "")).upper(),
                    root_step.get("severity"),
                    root_step.get("short_message"),
                )
            )
        for link in evidence_package.get("evidence_links", [])[:8]:
            evidence.append("Correlation link: %s" % link.get("reason"))
        transitions = evidence_package.get("timeline", {}).get("transitions", [])
        if transitions:
            evidence.append("Observed handoff sequence: %s" % " | ".join(transitions))
        return evidence or ["No correlation links were available."]

    @staticmethod
    def _confidence(cluster: Dict[str, Any], coverage: Dict[str, Any]) -> float:
        confidence = float(cluster.get("confidence") or 0.0)
        if coverage.get("chain_has_gaps"):
            confidence -= 0.10
        if coverage.get("evidence_is_thin"):
            confidence -= 0.10
        return round(max(0.0, min(confidence, 0.99)), 2)

    @staticmethod
    def _alternatives(step: Dict[str, Any]) -> List[str]:
        source = step.get("source_system", "the affected component") if step else "the affected component"
        return [
            "Upstream caller retries or duplicate submissions amplified the visible failures around %s." % source,
            "A shared dependency such as network, authentication, or infrastructure may have caused the component error.",
        ]

    @staticmethod
    def _recommended_actions(step: Dict[str, Any], coverage: Dict[str, Any]) -> List[str]:
        source = str(step.get("source_system", "affected component")).upper() if step else "AFFECTED COMPONENT"
        actions = [
            "Inspect %s runtime metrics, timeout settings, and dependency latency for the incident window." % source,
            "Validate the correlated transaction using correlation_id, case_id, and process_id across all retained logs.",
            "Preserve the bounded evidence package and normalized.jsonl artifact for audit review.",
        ]
        missing = coverage.get("missing_systems") or []
        if missing:
            actions.append("Collect missing evidence from: %s." % ", ".join(missing))
        return actions
