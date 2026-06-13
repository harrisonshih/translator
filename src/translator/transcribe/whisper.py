"""Local transcription via ffmpeg + whisper.cpp (whisper-cli).

Pipeline:
    1. ffmpeg converts the input audio to 16kHz mono pcm_s16le wav.
    2. whisper-cli runs on the wav, producing a `<stem>.txt` transcript
       (and optionally segment-level output, depending on whisper-cli flags).
    3. We read back the `.txt` transcript verbatim — no cleanup, since the
       Chinglish code-switching is exactly the signal we want to analyze.
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


class TranscriptionError(RuntimeError):
    """Raised when ffmpeg or whisper-cli fails."""

    def __init__(self, message: str, stderr: str = ""):
        super().__init__(message)
        self.stderr = stderr


@dataclass
class TranscriptionResult:
    text: str
    segments: list[dict] | None = None


def convert_to_wav(input_path: Path, output_path: Path) -> None:
    """Convert `input_path` to 16kHz mono pcm_s16le wav at `output_path`."""
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-ar",
        "16000",
        "-ac",
        "1",
        "-c:a",
        "pcm_s16le",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise TranscriptionError(
            f"ffmpeg failed converting {input_path} to wav", stderr=result.stderr
        )


def run_whisper(
    wav_path: Path,
    whisper_bin: str,
    whisper_model: Path,
    out_dir: Path | None = None,
) -> TranscriptionResult:
    """Run whisper-cli on `wav_path` and return the transcript text.

    `whisper_bin` may be `whisper-cli` or the older `main` binary name.
    Output is written as `<stem>.txt` next to (or in `out_dir` alongside) the wav,
    via whisper-cli's `-of <stem>` (output file prefix) flag.
    """
    out_dir = out_dir or wav_path.parent
    out_stem = out_dir / wav_path.stem

    cmd = [
        whisper_bin,
        "-m",
        str(whisper_model),
        "-f",
        str(wav_path),
        "-l",
        "auto",
        "-otxt",
        "-of",
        str(out_stem),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise TranscriptionError(
            f"{whisper_bin} failed on {wav_path}", stderr=result.stderr
        )

    txt_path = out_stem.with_suffix(".txt")
    if not txt_path.exists():
        raise TranscriptionError(
            f"{whisper_bin} did not produce expected output {txt_path}",
            stderr=result.stderr,
        )

    text = txt_path.read_text(encoding="utf-8").strip()
    return TranscriptionResult(text=text, segments=None)


def transcribe_file(
    input_path: Path,
    whisper_bin: str,
    whisper_model: Path,
) -> TranscriptionResult:
    """Full pipeline: convert `input_path` to wav (in a temp dir) and run whisper-cli."""
    with tempfile.TemporaryDirectory(prefix="translator_whisper_") as tmpdir:
        tmp_path = Path(tmpdir)
        wav_path = tmp_path / f"{input_path.stem}.wav"
        convert_to_wav(input_path, wav_path)
        return run_whisper(wav_path, whisper_bin, whisper_model, out_dir=tmp_path)
