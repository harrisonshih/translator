#!/usr/bin/env python3
"""Offline eval harness for the gap analyzer.

Two modes, chosen automatically based on the configured backend
(`ANALYZER_BACKEND`, default "openrouter"):

  * No API key for the configured backend -> "dry" mode: confirms the
    prompt assembles, the few-shot example parses, and the dataclass
    mapping holds. Zero network, zero cost. Good for catching
    prompt/parsing regressions in CI.

  * API key present (OPENROUTER_API_KEY for the openrouter backend, or
    ANTHROPIC_API_KEY for the claude backend) -> "live" mode: runs the
    real analyzer over every fixture in tests/fixtures/*.txt,
    pretty-prints the mined gaps, and runs structural sanity checks
    (hanzi is actually CJK, category valid, no English leaking into the
    hanzi field). Compare output against tests/fixtures/EXPECTED.md by
    eye to tune the prompt.

Run:  python tests/eval_analyzer.py          (from the repo root, venv active)
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make the package (and root-level config.py) importable when run as a
# plain script.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from config import get_config  # noqa: E402

from translator.analyze.base import Gap  # noqa: E402
from translator.analyze.factory import make_analyzer  # noqa: E402
from translator.analyze.parsing import _parse_json_response  # noqa: E402
from translator.analyze.prompt import (  # noqa: E402
    FEW_SHOT_OUTPUT,
    build_messages,
)

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
VALID_CATEGORIES = {"vocab", "grammar", "measure_word", "collocation", "idiom"}


def _has_cjk(text: str) -> bool:
    return any("一" <= ch <= "鿿" for ch in text)


def _has_ascii_letters(text: str) -> bool:
    return any(ch.isascii() and ch.isalpha() for ch in text)


def check_gaps(gaps: list[Gap], label: str) -> list[str]:
    """Return a list of human-readable warnings about gap quality."""
    warnings = []
    if not gaps:
        warnings.append(f"[{label}] no gaps returned (expected several)")
    seen = set()
    for g in gaps:
        if not _has_cjk(g.hanzi):
            warnings.append(f"[{label}] hanzi missing CJK: {g.hanzi!r}")
        if _has_ascii_letters(g.hanzi):
            warnings.append(f"[{label}] English leaked into hanzi: {g.hanzi!r}")
        if g.category not in VALID_CATEGORIES:
            warnings.append(f"[{label}] bad category {g.category!r} for {g.hanzi}")
        if not g.your_attempt:
            warnings.append(f"[{label}] {g.hanzi} has empty your_attempt")
        if g.hanzi in seen:
            warnings.append(f"[{label}] duplicate gap not collapsed: {g.hanzi}")
        seen.add(g.hanzi)
    return warnings


def dry_run() -> int:
    print("DRY mode (no API key for the configured backend) — checking prompt + parser only.\n")

    msgs = build_messages("我今天很 tired。")
    assert msgs[0]["role"] == "user" and msgs[1]["role"] == "assistant", "few-shot turns malformed"
    assert "tired" in msgs[-1]["content"], "transcript not embedded in final turn"
    print(f"  ✓ build_messages() produced {len(msgs)} turns (few-shot + transcript)")

    data = _parse_json_response(FEW_SHOT_OUTPUT)
    gaps = [Gap(**{k: g.get(k, "") for k in Gap.__annotations__}) for g in data["gaps"]]
    print(f"  ✓ few-shot example parses: {len(data['utterances'])} utterances, {len(gaps)} gaps")

    warnings = check_gaps(gaps, "few-shot")
    if warnings:
        print("\n  ✗ structural issues in the pinned example:")
        for w in warnings:
            print("    -", w)
        return 1
    print("  ✓ pinned few-shot example passes all structural checks")
    print("\nSet OPENROUTER_API_KEY (or ANTHROPIC_API_KEY for the claude backend) "
          "to run the live quality eval over the fixtures.")
    return 0


def live_run(cfg) -> int:
    analyzer = make_analyzer(cfg)
    print(f"LIVE mode — backend={cfg.analyzer_backend} model={cfg.analyzer_model}\n")

    fixtures = sorted(FIXTURE_DIR.glob("*.txt"))
    if not fixtures:
        print("No fixtures found.")
        return 1

    all_warnings = []
    for fx in fixtures:
        transcript = fx.read_text(encoding="utf-8").strip()
        print(f"━━━ {fx.name} ━━━")
        result = analyzer.analyze(transcript)
        for g in result.gaps:
            print(f"  {g.hanzi:<8} {g.pinyin:<16} {g.english:<28} [{g.category}] ← {g.your_attempt!r}")
        warnings = check_gaps(result.gaps, fx.name)
        all_warnings.extend(warnings)
        print()

    if all_warnings:
        print("Structural warnings:")
        for w in all_warnings:
            print("  -", w)
        print(f"\n{len(all_warnings)} warning(s). Compare gaps against tests/fixtures/EXPECTED.md to tune the prompt.")
        return 1

    print("All fixtures passed structural checks. Eyeball vs EXPECTED.md for quality.")
    return 0


def main() -> int:
    cfg = get_config()

    has_key = (
        (cfg.analyzer_backend == "openrouter" and cfg.openrouter_api_key)
        or (cfg.analyzer_backend == "claude" and cfg.anthropic_api_key)
    )

    if has_key:
        return live_run(cfg)
    return dry_run()


if __name__ == "__main__":
    raise SystemExit(main())
