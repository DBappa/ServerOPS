#!/usr/bin/env python3
"""LogCorrelator command line entrypoint."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent
SRC_ROOT = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from logcorrelator.env_loader import load_env_file  # noqa: E402
from logcorrelator.input_handler import parse_investigation_input  # noqa: E402
from logcorrelator.orchestrator import run_pipeline  # noqa: E402
from logcorrelator.report import render_console, render_html, render_markdown  # noqa: E402
from logcorrelator.sample_generator import generate_dynamic_samples  # noqa: E402
from logcorrelator.server import serve  # noqa: E402


def main() -> int:
    """Run the CLI."""
    parser = argparse.ArgumentParser(prog="logcorrelator")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="run an investigation")
    run_parser.add_argument("--start", required=True)
    run_parser.add_argument("--end", required=True)
    run_parser.add_argument("--date")
    run_parser.add_argument("--case-id")
    run_parser.add_argument("--process-id")
    run_parser.add_argument("--correlation-id")
    run_parser.add_argument("--config", default="config/pipeline.json")
    run_parser.add_argument("--sources", default="config/sources.json")
    run_parser.add_argument("--format", choices=["console", "md", "html"], default="console")
    run_parser.add_argument("--llm", choices=["offline", "http"], default=None)
    run_parser.add_argument("--dynamic-samples", action="store_true", help="regenerate demo sample logs before running")

    serve_parser = subparsers.add_parser("serve", help="serve the offline UI")
    serve_parser.add_argument("--port", type=int, default=8080)

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    load_env_file(REPO_ROOT / ".env")

    if args.command == "serve":
        serve(REPO_ROOT, args.port)
        return 0

    pipeline_config = _read_json(REPO_ROOT / args.config)
    sources_config = _read_json(REPO_ROOT / args.sources)
    if args.dynamic_samples:
        generated = generate_dynamic_samples(REPO_ROOT, args.date or "2024-01-01")
        print(
            "Generated dynamic sample logs: corrId=%s caseId=%s processId=%s"
            % (generated["correlation_id"], generated["case_id"], generated["process_id"])
        )
    investigation = parse_investigation_input(
        start=args.start,
        end=args.end,
        date=args.date,
        case_id=args.case_id,
        process_id=args.process_id,
        correlation_id=args.correlation_id,
    )
    result = run_pipeline(
        investigation,
        pipeline_config,
        sources_config=sources_config,
        repo_root=REPO_ROOT,
        llm_mode=args.llm,
    )
    if args.format == "md":
        print(render_markdown(result.rca_report, result.timeline, result.cluster.evidence_links, result.coverage))
    elif args.format == "html":
        print(render_html(result.rca_report, result.timeline, result.cluster.evidence_links, result.coverage))
    else:
        print(render_console(result.rca_report, result.timeline, result.cluster.evidence_links, result.coverage))
    print("\nArtifacts written to: %s" % result.output_dir)
    return 0


def _read_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


if __name__ == "__main__":
    raise SystemExit(main())
