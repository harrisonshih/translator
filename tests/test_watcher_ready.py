"""Unit tests for find_ready_files (Drive-safe polling watcher).

No audio processing involved — just exercises the pure size-stability
readiness check against a temp directory.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PROJECT_ROOT / "src"))

from translator.ingest.watcher import find_ready_files  # noqa: E402


def test_find_ready_files_stability_and_filters() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        inbox = Path(tmp)

        wav = inbox / "recording.wav"
        wav.write_bytes(b"x" * 100)

        hidden = inbox / ".hidden.wav"
        hidden.write_bytes(b"x" * 100)

        partial = inbox / "incoming.crdownload"
        partial.write_bytes(b"x" * 100)

        empty = inbox / "empty.wav"
        empty.write_bytes(b"")

        cache: dict[Path, int] = {}

        # First scan: nothing ready yet (all first-seen, just recorded).
        assert find_ready_files(inbox, cache) == []

        # Second scan, same sizes: only recording.wav is ready.
        ready = find_ready_files(inbox, cache)
        assert [p.name for p in ready] == ["recording.wav"]

        # File grows -> not stable, not ready until next unchanged scan.
        wav.write_bytes(b"x" * 200)
        assert find_ready_files(inbox, cache) == []
        ready = find_ready_files(inbox, cache)
        assert [p.name for p in ready] == ["recording.wav"]

        # Disappeared files are pruned from the cache.
        wav.unlink()
        find_ready_files(inbox, cache)
        assert "recording.wav" not in [p.name for p in cache]


if __name__ == "__main__":
    test_find_ready_files_stability_and_filters()
    print("ok")
