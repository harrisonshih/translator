"""Analyzer interface and shared data shapes.

`Analyzer` is a `Protocol` so alternative backends (e.g. an Ollama-based
local analyzer) can be added later without changing call sites — anything
with an `.analyze(transcript) -> AnalysisResult` method works.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class Utterance:
    idx: int
    raw_text: str
    natural_zh: str
    english_gloss: str


@dataclass
class Gap:
    hanzi: str
    pinyin: str
    english: str
    pos: str
    category: str  # vocab|grammar|measure_word|collocation|idiom
    natural_example: str
    your_attempt: str


@dataclass
class AnalysisResult:
    utterances: list[Utterance] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    raw_response: str = ""


class Analyzer(Protocol):
    """Pluggable transcript analyzer."""

    def analyze(self, transcript: str) -> AnalysisResult:
        """Analyze a (Chinglish) transcript and return utterances + gaps.

        Implementations should raise on hard failures; callers are
        responsible for catching and marking the session as 'error'.
        """
        ...
