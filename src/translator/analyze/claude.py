"""Claude-backed Analyzer implementation."""

from __future__ import annotations

import json
import logging
import re

from anthropic import Anthropic

from translator.analyze.base import AnalysisResult, Analyzer, Gap, Utterance
from translator.analyze.prompt import SYSTEM_PROMPT, build_user_message

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 4096
DEFAULT_TEMPERATURE = 0.2

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class AnalysisParseError(ValueError):
    """Raised when the model response can't be parsed as the expected JSON."""

    def __init__(self, message: str, raw_response: str):
        super().__init__(message)
        self.raw_response = raw_response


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
        user_message = build_user_message(transcript)

        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        raw_text = "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        )

        data = _parse_json_response(raw_text)

        utterances = [
            Utterance(
                idx=u.get("idx", i),
                raw_text=u.get("raw_text", ""),
                natural_zh=u.get("natural_zh", ""),
                english_gloss=u.get("english_gloss", ""),
            )
            for i, u in enumerate(data.get("utterances", []))
        ]

        gaps = [
            Gap(
                hanzi=g.get("hanzi", ""),
                pinyin=g.get("pinyin", ""),
                english=g.get("english", ""),
                pos=g.get("pos", ""),
                category=g.get("category", "vocab"),
                natural_example=g.get("natural_example", ""),
                your_attempt=g.get("your_attempt", ""),
            )
            for g in data.get("gaps", [])
            if g.get("hanzi")
        ]

        return AnalysisResult(utterances=utterances, gaps=gaps, raw_response=raw_text)


def _parse_json_response(raw_text: str) -> dict:
    """Defensively parse a JSON object out of a model response.

    Strips markdown code fences and falls back to extracting the first
    `{...}` block if direct parsing fails.
    """
    text = raw_text.strip()
    stripped = _CODE_FENCE_RE.sub("", text).strip()

    for candidate in (stripped, text):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    # Last resort: grab the largest {...} span.
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    raise AnalysisParseError("Could not parse JSON from analyzer response", raw_response=raw_text)
