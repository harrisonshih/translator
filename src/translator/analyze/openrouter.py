"""OpenRouter-backed Analyzer implementation (OpenAI-compatible API)."""

from __future__ import annotations

import logging

from openai import OpenAI

from translator.analyze.base import AnalysisResult, Analyzer, result_from_data
from translator.analyze.parsing import _parse_json_response
from translator.analyze.prompt import SYSTEM_PROMPT, build_messages

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MAX_TOKENS = 4096
DEFAULT_TEMPERATURE = 0.2


class OpenRouterAnalyzer(Analyzer):
    """Analyzer backed by an OpenRouter model via the OpenAI-compatible SDK."""

    def __init__(
        self,
        api_key: str | None,
        model: str,
        base_url: str = DEFAULT_BASE_URL,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = DEFAULT_TEMPERATURE,
    ):
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY is not set")
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature

    def analyze(self, transcript: str) -> AnalysisResult:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *build_messages(transcript)]

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
        )

        raw_text = response.choices[0].message.content or ""

        data = _parse_json_response(raw_text)

        return result_from_data(data, raw_text)
