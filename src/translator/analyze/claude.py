"""Claude-backed Analyzer implementation."""

from __future__ import annotations

import logging

from anthropic import Anthropic

from translator.analyze.base import AnalysisResult, Analyzer, result_from_data
from translator.analyze.parsing import AnalysisParseError, _parse_json_response
from translator.analyze.prompt import SYSTEM_PROMPT, build_messages

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 4096
DEFAULT_TEMPERATURE = 0.2

__all__ = ["ClaudeAnalyzer", "AnalysisParseError", "_parse_json_response"]


class ClaudeAnalyzer(Analyzer):
    """Analyzer backed by the Claude API (anthropic SDK)."""

    def __init__(
        self,
        api_key: str | None,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = DEFAULT_TEMPERATURE,
    ):
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        self.client = Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature

    def analyze(self, transcript: str) -> AnalysisResult:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=SYSTEM_PROMPT,
            messages=build_messages(transcript),
        )

        raw_text = "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        )

        data = _parse_json_response(raw_text)

        return result_from_data(data, raw_text)
