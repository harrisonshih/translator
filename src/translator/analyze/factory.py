"""Factory for building the configured Analyzer backend."""

from __future__ import annotations

from typing import TYPE_CHECKING

from translator.analyze.base import Analyzer
from translator.analyze.claude import ClaudeAnalyzer
from translator.analyze.openrouter import OpenRouterAnalyzer

if TYPE_CHECKING:
    from config import Config


def make_analyzer(config: "Config") -> Analyzer:
    """Build the Analyzer configured by `config.analyzer_backend`."""
    if config.analyzer_backend == "openrouter":
        return OpenRouterAnalyzer(
            api_key=config.openrouter_api_key,
            model=config.analyzer_model,
            base_url=config.openrouter_base_url,
        )
    if config.analyzer_backend == "claude":
        return ClaudeAnalyzer(
            api_key=config.anthropic_api_key,
            model=config.analyzer_model,
        )
    raise ValueError(f"Unknown analyzer_backend: {config.analyzer_backend!r}")
