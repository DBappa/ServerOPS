"""Pipeline orchestration."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .correlation import correlate
from .coverage import compute_coverage
from .input_handler import InvestigationInput
from .llm.http_adapter import HttpLLMAdapter
from .llm.offline_stub import OfflineStubAdapter
from .merge import RawLogEntry, merge_raw_entries
from .models import CoverageReport, IncidentCluster, NormalizedLog, RCAReport, Timeline
from .packager import build_evidence_package
from .parsers import ParserRegistry
from .report import write_reports
from .retrieval import SourceRetriever
from .severity import filter_records
from .timeline import build_timeline, render_timeline


LOGGER = logging.getLogger(__name__)


@dataclass
class InvestigationResult:
    """Full investigation result used by CLI and API."""

    rca_report: RCAReport
    timeline: Timeline
    coverage: CoverageReport
    cluster: IncidentCluster
    evidence_package: Dict[str, Any]
    output_dir: Path

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable result."""
        return {
            "rca_report": self.rca_report.to_dict(),
            "timeline": self.timeline.to_dict(),
            "coverage": self.coverage.to_dict(),
            "cluster": self.cluster.to_dict(),
            "evidence_links": [link.to_dict() for link in self.cluster.evidence_links],
            "output_dir": str(self.output_dir),
        }


def run_investigation(
    investigation_input: InvestigationInput,
    config: Dict[str, Any],
    sources_config: Optional[Dict[str, Any]] = None,
    repo_root: Optional[Path] = None,
    llm_mode: Optional[str] = None,
) -> RCAReport:
    """Run the pipeline and return only the RCA report."""
    return run_pipeline(investigation_input, config, sources_config, repo_root, llm_mode).rca_report


def run_pipeline(
    investigation_input: InvestigationInput,
    config: Dict[str, Any],
    sources_config: Optional[Dict[str, Any]] = None,
    repo_root: Optional[Path] = None,
    llm_mode: Optional[str] = None,
) -> InvestigationResult:
    """Run the full offline-first investigation pipeline."""
    repo_root = repo_root or Path.cwd()
    sources_config = sources_config or _read_json(repo_root / "config" / "sources.json")
    output_dir = _output_dir(repo_root, investigation_input)
    output_dir.mkdir(parents=True, exist_ok=True)

    LOGGER.info("stage=retrieval")
    retriever = SourceRetriever(repo_root)
    raw_groups = [retriever.retrieve(source, investigation_input) for source in sources_config.get("sources", [])]

    LOGGER.info("stage=merge")
    raw_entries = merge_raw_entries(raw_groups)

    LOGGER.info("stage=normalize")
    normalized = _normalize(raw_entries)
    normalized = _apply_optional_key_filter(normalized, investigation_input)
    _write_jsonl(output_dir / "normalized.jsonl", [record.to_dict() for record in normalized])

    LOGGER.info("stage=severity_filter")
    filtered = filter_records(normalized, config)

    LOGGER.info("stage=correlate")
    clusters = correlate(filtered, config)
    if not clusters:
        clusters = correlate([], config)
    _write_json(output_dir / "clusters.json", [cluster.to_dict() for cluster in clusters])

    top_cluster = clusters[0] if clusters else _empty_cluster()
    LOGGER.info("stage=timeline")
    timeline = build_timeline(top_cluster, filtered)
    (output_dir / "timeline.txt").write_text(render_timeline(timeline), encoding="utf-8")

    LOGGER.info("stage=coverage")
    coverage = compute_coverage(top_cluster, filtered, config)

    LOGGER.info("stage=package")
    evidence_package = build_evidence_package(top_cluster, filtered, timeline, coverage, config)
    _write_json(output_dir / "evidence_package.json", evidence_package)

    LOGGER.info("stage=rca")
    adapter = _select_adapter(config, llm_mode)
    rca_report = adapter.generate_rca(evidence_package)
    write_reports(output_dir, rca_report, timeline, top_cluster.evidence_links, coverage)

    return InvestigationResult(
        rca_report=rca_report,
        timeline=timeline,
        coverage=coverage,
        cluster=top_cluster,
        evidence_package=evidence_package,
        output_dir=output_dir,
    )


def _normalize(raw_entries: List[RawLogEntry]) -> List[NormalizedLog]:
    registry = ParserRegistry()
    records = []
    for entry in raw_entries:
        try:
            parser = registry.create(entry.parser_id)
            record = parser.parse(entry.raw_line)
            if record is not None:
                records.append(record)
            else:
                LOGGER.warning("parser returned None for %s", entry.source_name)
        except Exception as exc:
            LOGGER.warning("failed to parse %s: %s", entry.source_name, exc)
    return sorted(records, key=lambda record: (record.timestamp, record.source_system, record.record_id))


def _apply_optional_key_filter(records: List[NormalizedLog], investigation: InvestigationInput) -> List[NormalizedLog]:
    def keep(record: NormalizedLog) -> bool:
        if investigation.correlation_id and record.correlation_id != investigation.correlation_id:
            return False
        if investigation.case_id and record.case_id != investigation.case_id:
            return False
        if investigation.process_id and record.process_id != investigation.process_id:
            return False
        return True

    return [record for record in records if keep(record)]


def _select_adapter(config: Dict[str, Any], llm_mode: Optional[str]) -> Any:
    llm_config = dict(config.get("llm", {}))
    if llm_mode:
        llm_config["mode"] = llm_mode
    if llm_config.get("mode") == "http":
        return HttpLLMAdapter(llm_config)
    return OfflineStubAdapter()


def _output_dir(repo_root: Path, investigation: InvestigationInput) -> Path:
    name = "run_%s_%s_%s" % (
        investigation.start_time.strftime("%Y%m%d"),
        investigation.start_time.strftime("%H%M%S"),
        investigation.end_time.strftime("%H%M%S"),
    )
    return repo_root / "out" / name


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")


def _empty_cluster() -> IncidentCluster:
    return IncidentCluster(
        cluster_id="empty",
        record_ids=[],
        evidence_links=[],
        correlation_summary="no records matched the investigation window",
        confidence=0.0,
        anomalies=["no correlated records"],
    )
