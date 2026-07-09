"""Optional HTTP LLM adapter with offline fallback."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict

from ..models import RCAReport
from .base import LLMAdapter
from .offline_stub import OfflineStubAdapter
from .prompt_template import build_prompt


class HttpLLMAdapter(LLMAdapter):
    """Call a configured HTTP LLM endpoint and fall back to the offline stub on failure."""

    def __init__(self, llm_config: Dict[str, Any]) -> None:
        self.llm_config = llm_config
        self.fallback = OfflineStubAdapter()

    def generate_rca(self, evidence_package: Dict[str, Any]) -> RCAReport:
        """Generate RCA using HTTP, or deterministic offline fallback."""
        try:
            endpoint_url = str(self.llm_config.get("endpoint_url") or "")
            if not endpoint_url:
                return self.fallback.generate_rca(evidence_package)
            request = self._build_request(endpoint_url, evidence_package)
            timeout = int(self.llm_config.get("timeout_seconds") or 30)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            report_payload = self._extract_report_payload(payload)
            return self._to_report(report_payload)
        except Exception:
            return self.fallback.generate_rca(evidence_package)

    def _build_request(self, endpoint_url: str, evidence_package: Dict[str, Any]) -> urllib.request.Request:
        prompt = build_prompt(evidence_package)
        api_style = str(self.llm_config.get("api_style") or "anthropic").lower()
        model = self.llm_config.get("model") or ""
        if api_style == "openai":
            body = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "response_format": {"type": "json_object"},
            }
        else:
            body = {
                "model": model,
                "max_tokens": 1200,
                "messages": [{"role": "user", "content": prompt}],
            }
        headers = {"Content-Type": "application/json"}
        api_key_env = self.llm_config.get("api_key_env") or "LLM_API_KEY"
        api_key = os.environ.get(str(api_key_env), "")
        if api_key:
            headers["Authorization"] = "Bearer %s" % api_key
            if api_style == "anthropic":
                headers["x-api-key"] = api_key
        return urllib.request.Request(
            endpoint_url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )

    @staticmethod
    def _extract_report_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        if "root_cause" in payload:
            return payload
        text = ""
        if "choices" in payload:
            choice = payload["choices"][0]
            text = choice.get("message", {}).get("content") or choice.get("text") or ""
        elif "content" in payload and payload["content"]:
            first = payload["content"][0]
            text = first.get("text", "") if isinstance(first, dict) else str(first)
        if not text:
            raise ValueError("missing LLM content")
        return json.loads(text)

    @staticmethod
    def _to_report(payload: Dict[str, Any]) -> RCAReport:
        return RCAReport(
            root_cause=str(payload["root_cause"]),
            evidence=list(payload.get("evidence") or []),
            missing_data=list(payload.get("missing_data") or []),
            confidence=float(payload.get("confidence") or 0.0),
            alternatives=list(payload.get("alternatives") or []),
            recommended_actions=list(payload.get("recommended_actions") or []),
            generated_by=str(payload.get("generated_by") or "http_llm"),
        )
