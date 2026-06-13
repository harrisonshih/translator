"""Shared JSON-response parsing for analyzer backends."""

from __future__ import annotations

import json
import re

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class AnalysisParseError(ValueError):
    """Raised when the model response can't be parsed as the expected JSON."""

    def __init__(self, message: str, raw_response: str):
        super().__init__(message)
        self.raw_response = raw_response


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
