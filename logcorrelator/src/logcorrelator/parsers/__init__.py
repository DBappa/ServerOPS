"""Parser registry."""

from __future__ import annotations

from typing import Dict, Type

from .appian_parser import AppianParser
from .base import BaseParser
from .fluentd_parser import FluentDParser
from .mule_parser import MuleParser
from .nodematrix_parser import NodeMatrixParser
from .pega_parser import PegaParser


class ParserRegistry:
    """Map parser IDs from JSON config to parser classes."""

    def __init__(self) -> None:
        self._parsers = {}
        self.register("appian", AppianParser)
        self.register("pega", PegaParser)
        self.register("mule", MuleParser)
        self.register("fluentd", FluentDParser)
        self.register("nodematrix", NodeMatrixParser)

    def register(self, parser_id: str, parser_cls: Type[BaseParser]) -> None:
        """Register a parser class."""
        self._parsers[parser_id] = parser_cls

    def create(self, parser_id: str) -> BaseParser:
        """Create a parser by ID."""
        if parser_id not in self._parsers:
            raise KeyError("unknown parser_id: %s" % parser_id)
        return self._parsers[parser_id]()

    def parser_ids(self) -> Dict[str, Type[BaseParser]]:
        """Return registered parser IDs."""
        return dict(self._parsers)
