"""LLM adapter interface."""

from __future__ import annotations

from typing import Any, Dict

from ..models import RCAReport


class LLMAdapter:
    """Base LLM adapter interface."""

    def generate_rca(self, evidence_package: Dict[str, Any]) -> RCAReport:
        """Generate a structured RCA report."""
        raise NotImplementedError
