"""Offline local HTTP server."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict

from .input_handler import parse_investigation_input
from .orchestrator import run_pipeline
from .sample_generator import generate_dynamic_samples


class LogCorrelatorHandler(BaseHTTPRequestHandler):
    """Simple JSON API and static UI handler."""

    repo_root = Path.cwd()

    def do_GET(self) -> None:
        """Serve health and UI endpoints."""
        if self.path == "/api/health":
            self._send_json({"status": "ok"})
            return
        if self.path in ("/", "/index.html"):
            index_path = self.repo_root / "ui" / "index.html"
            body = index_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self) -> None:
        """Handle investigation requests."""
        if self.path != "/api/investigate":
            self.send_error(404)
            return
        try:
            payload = self._read_json_body()
            result = self._investigate(payload)
            self._send_json(result)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=400)

    def _investigate(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        pipeline_config = _read_json(self.repo_root / "config" / "pipeline.json")
        sources_config = _read_json(self.repo_root / "config" / "sources.json")
        generated = None
        if payload.get("dynamic_samples"):
            generated = generate_dynamic_samples(self.repo_root, str(payload.get("date") or "2024-01-01"))
        investigation = parse_investigation_input(
            start=str(payload.get("start") or ""),
            end=str(payload.get("end") or ""),
            date=payload.get("date") or None,
            case_id=payload.get("case_id") or None,
            process_id=payload.get("process_id") or None,
            correlation_id=payload.get("correlation_id") or None,
        )
        result = run_pipeline(
            investigation,
            pipeline_config,
            sources_config=sources_config,
            repo_root=self.repo_root,
            llm_mode=payload.get("llm") or "offline",
        )
        response = result.to_dict()
        if generated:
            response["generated_samples"] = generated
        return response

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        body = self.rfile.read(length).decode("utf-8")
        return json.loads(body or "{}")

    def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep server logging concise."""
        return


def serve(repo_root: Path, port: int) -> None:
    """Start the stdlib HTTP server."""
    handler_cls = LogCorrelatorHandler
    handler_cls.repo_root = repo_root
    server = HTTPServer(("", port), handler_cls)
    print("Serving LogCorrelator at http://127.0.0.1:%s" % port)
    server.serve_forever()


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)
