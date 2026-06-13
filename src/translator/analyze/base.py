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


def result_from_data(data: dict, raw_text: str) -> AnalysisResult:
    """Build an `AnalysisResult` from a parsed analyzer response dict.

    Shared by all backends so the utterance/gap mapping logic — and its
    defaults — stay consistent regardless of which model produced `data`.
    """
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
