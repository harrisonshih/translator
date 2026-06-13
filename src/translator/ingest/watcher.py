"""Folder watching + batch processing pipeline.

`process_path()` is the core "run the whole pipeline on this file (or
every audio file in this directory)" entry point, used by both
`translator process` and `translator watch`.
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
import time
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from translator.analyze.base import Analyzer
from translator.store import db
from translator.transcribe.whisper import TranscriptionError, transcribe_file

logger = logging.getLogger(__name__)

AUDIO_EXTENSIONS = {".m4a", ".mp3", ".wav", ".aac", ".flac"}

# Suffixes used by cloud-sync clients (Google Drive for Desktop, browsers,
# etc.) for files that are not yet fully synced/written. Never treat these
# as ready.
SKIP_SUFFIXES = {".tmp", ".partial", ".crdownload", ".driveupload", ".drivedownload"}


def sha256_of_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def process_file(
    conn: sqlite3.Connection,
    path: Path,
    analyzer: Analyzer,
    whisper_bin: str,
    whisper_model: Path,
) -> str:
    """Run transcribe + analyze + store for a single audio file.

    Returns a short status string ("skipped" | "analyzed" | "error").
    Idempotent: if a session with this file's sha256 already exists, it is
    skipped (never reprocessed).
    """
    sha256 = sha256_of_file(path)
    existing = db.get_session_by_sha256(conn, sha256)
    if existing is not None:
        logger.info("Skipping %s (already processed, session %s)", path, existing["id"])
        return "skipped"

    session_id = db.create_session(conn, source_file=str(path), sha256=sha256)
    logger.info("Created session %s for %s", session_id, path)

    # 1. Transcribe
    try:
        result = transcribe_file(path, whisper_bin=whisper_bin, whisper_model=whisper_model)
    except TranscriptionError as e:
        logger.error("Transcription failed for %s: %s\n%s", path, e, e.stderr)
        db.update_session_status(conn, session_id, "error")
        return "error"

    db.update_session_transcript(conn, session_id, result.text, status="transcribed")

    if not result.text.strip():
        logger.warning("Empty transcript for %s; marking analyzed with no gaps", path)
        db.update_session_status(conn, session_id, "analyzed")
        return "analyzed"

    # 2. Analyze
    try:
        analysis = analyzer.analyze(result.text)
    except Exception as e:
        logger.error("Analysis failed for %s: %s", path, e)
        raw = getattr(e, "raw_response", "")
        if raw:
            logger.error("Raw analyzer response: %s", raw)
        db.update_session_status(conn, session_id, "error")
        return "error"

    # 3. Store utterances
    for u in analysis.utterances:
        db.insert_utterance(
            conn,
            session_id=session_id,
            idx=u.idx,
            raw_text=u.raw_text,
            natural_zh=u.natural_zh,
            english_gloss=u.english_gloss,
        )

    # 4. Store gaps (deduped/aggregated by normalized hanzi)
    for g in analysis.gaps:
        db.upsert_gap(
            conn,
            hanzi=g.hanzi,
            pinyin=g.pinyin,
            english=g.english,
            pos=g.pos,
            category=g.category,
            natural_example=g.natural_example,
            your_attempt=g.your_attempt,
        )

    db.update_session_status(conn, session_id, "analyzed")
    logger.info(
        "Analyzed %s: %d utterances, %d gaps",
        path,
        len(analysis.utterances),
        len(analysis.gaps),
    )
    return "analyzed"


def iter_audio_files(path: Path) -> list[Path]:
    """Return audio files: just `path` if it's a file, or all matching files
    in `path` (recursively, sorted) if it's a directory."""
    if path.is_file():
        return [path]
    if path.is_dir():
        return sorted(
            p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS
        )
    return []


def process_path(
    conn: sqlite3.Connection,
    path: Path,
    analyzer: Analyzer,
    whisper_bin: str,
    whisper_model: Path,
) -> dict[str, int]:
    """Process a single file or every audio file under a directory.

    Returns a summary dict: {"processed": n, "skipped": n, "errors": n}.
    """
    summary = {"processed": 0, "skipped": 0, "errors": 0}
    for f in iter_audio_files(path):
        status = process_file(conn, f, analyzer, whisper_bin, whisper_model)
        if status == "skipped":
            summary["skipped"] += 1
        elif status == "error":
            summary["errors"] += 1
        else:
            summary["processed"] += 1
    return summary


class InboxHandler(FileSystemEventHandler):
    """Watchdog handler: on new audio files, run the full pipeline."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        analyzer: Analyzer,
        whisper_bin: str,
        whisper_model: Path,
        settle_seconds: float = 2.0,
    ):
        self.conn = conn
        self.analyzer = analyzer
        self.whisper_bin = whisper_bin
        self.whisper_model = whisper_model
        self.settle_seconds = settle_seconds

    def _maybe_process(self, path_str: str) -> None:
        path = Path(path_str)
        if not path.is_file() or path.suffix.lower() not in AUDIO_EXTENSIONS:
            return
        # Give the file a moment to finish being written/copied.
        time.sleep(self.settle_seconds)
        try:
            status = process_file(
                self.conn, path, self.analyzer, self.whisper_bin, self.whisper_model
            )
            logger.info("watch: %s -> %s", path, status)
        except Exception:
            logger.exception("watch: unexpected error processing %s", path)

    def on_created(self, event):
        if not event.is_directory:
            self._maybe_process(event.src_path)

    def on_moved(self, event):
        if not event.is_directory:
            self._maybe_process(event.dest_path)


def watch_inbox(
    conn: sqlite3.Connection,
    inbox_dir: Path,
    analyzer: Analyzer,
    whisper_bin: str,
    whisper_model: Path,
) -> None:
    """Block, watching `inbox_dir` for new audio files and processing them."""
    inbox_dir.mkdir(parents=True, exist_ok=True)
    handler = InboxHandler(conn, analyzer, whisper_bin, whisper_model)
    observer = Observer()
    observer.schedule(handler, str(inbox_dir), recursive=False)
    observer.start()
    logger.info("Watching %s for new audio files (Ctrl-C to stop)...", inbox_dir)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


def find_ready_files(inbox_dir: Path, size_cache: dict[Path, int]) -> list[Path]:
    """Return audio files that look fully synced & size-stable since last scan.

    A file is "ready" when: its suffix is in `AUDIO_EXTENSIONS`, its name
    doesn't start with `.`, its suffix is not in `SKIP_SUFFIXES`, its size is
    > 0, AND its size is unchanged from the previous scan
    (`size_cache[path] == current size`).

    Files seen for the first time are recorded in `size_cache` but not
    returned — we need at least one polling interval of size stability
    before treating a file as fully synced (cloud-sync clients write files
    incrementally or present partial placeholders).

    `size_cache` is updated in place: new/changed sizes are recorded, and
    entries for files that have disappeared since the last scan are pruned.
    """
    ready: list[Path] = []
    seen: set[Path] = set()

    for path in inbox_dir.rglob("*"):
        # Skip hidden directories/files (and anything inside them) — rglob
        # walks into hidden dirs too, so check every part of the relative path.
        try:
            rel_parts = path.relative_to(inbox_dir).parts
        except ValueError:
            rel_parts = path.parts
        if any(part.startswith(".") for part in rel_parts):
            continue

        if not path.is_file():
            continue
        if path.suffix.lower() not in AUDIO_EXTENSIONS:
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue

        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size <= 0:
            continue

        seen.add(path)
        previous = size_cache.get(path)
        if previous is not None and previous == size:
            ready.append(path)
        size_cache[path] = size

    # Prune entries for files that have disappeared.
    for path in list(size_cache):
        if path not in seen:
            del size_cache[path]

    return ready


def poll_inbox(
    conn: sqlite3.Connection,
    inbox_dir: Path,
    analyzer: Analyzer,
    whisper_bin: str,
    whisper_model: Path,
    interval: float = 15.0,
) -> None:
    """Block, polling `inbox_dir` for size-stable audio files and processing them.

    More robust than `watch_inbox` against cloud-sync filesystems (e.g.
    Google Drive for Desktop), where FSEvents may not fire reliably and
    files can appear as online-only placeholders or be written
    incrementally as they sync down.

    `process_file` already dedupes against the DB via sha256, so repeatedly
    polling an already-processed file is a cheap no-op skip.
    """
    inbox_dir.mkdir(parents=True, exist_ok=True)
    size_cache: dict[Path, int] = {}
    logger.info("Polling %s every %ss for new audio... (Ctrl-C to stop)", inbox_dir, interval)
    try:
        while True:
            for path in find_ready_files(inbox_dir, size_cache):
                try:
                    status = process_file(conn, path, analyzer, whisper_bin, whisper_model)
                    logger.info("poll: %s -> %s", path, status)
                except Exception:
                    logger.exception("poll: unexpected error processing %s", path)
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
