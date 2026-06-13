"""translator CLI — Chinglish vocab-gap pipeline."""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

import typer

# config.py lives at the project root, not inside the package, so it can be
# shared with scripts. Make sure the project root is importable.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from config import Config, get_config  # noqa: E402

from translator.analyze.base import Analyzer  # noqa: E402
from translator.analyze.factory import make_analyzer  # noqa: E402
from translator.ingest.watcher import poll_inbox, process_path, watch_inbox  # noqa: E402
from translator.review.report import generate_report  # noqa: E402
from translator.srs.scheduler import CardState, review as srs_review  # noqa: E402
from translator.store import db  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = typer.Typer(help="Chinglish vocab-gap pipeline: transcribe, analyze, drill.")


def _get_analyzer(cfg: Config) -> Analyzer:
    return make_analyzer(cfg)


@app.command()
def setup() -> None:
    """Run scripts/setup.sh (installs whisper.cpp/ffmpeg, downloads model) and init the DB."""
    cfg = get_config()
    cfg.ensure_dirs()

    script = _PROJECT_ROOT / "scripts" / "setup.sh"
    if script.exists():
        typer.echo(f"Running {script}...")
        result = subprocess.run(["bash", str(script)])
        if result.returncode != 0:
            typer.echo(
                "setup.sh did not complete successfully. "
                "You may need to install Homebrew, whisper-cpp, ffmpeg, "
                "and download the model manually (see README).",
                err=True,
            )
    else:
        typer.echo(
            "scripts/setup.sh not found. Install manually:\n"
            "  brew install whisper-cpp ffmpeg\n"
            "  (download a ggml model into ./models/, see README)"
        )

    conn = db.get_connection(cfg.db_path)
    db.init_db(conn)
    conn.close()
    typer.echo(f"Database initialized at {cfg.db_path}")


@app.command()
def process(path: Path = typer.Argument(..., help="Audio file or directory to process")) -> None:
    """Transcribe + analyze a file, or every audio file in a directory.

    Files whose sha256 already exists in `sessions` are skipped.
    """
    cfg = get_config()
    cfg.ensure_dirs()

    if not path.exists():
        typer.echo(f"Path does not exist: {path}", err=True)
        raise typer.Exit(code=1)

    conn = db.get_connection(cfg.db_path)
    db.init_db(conn)

    analyzer = _get_analyzer(cfg)
    summary = process_path(
        conn,
        path,
        analyzer,
        whisper_bin=cfg.whisper_bin,
        whisper_model=cfg.whisper_model,
    )
    conn.close()

    typer.echo(
        f"Done. processed={summary['processed']} "
        f"skipped={summary['skipped']} errors={summary['errors']}"
    )


@app.command()
def watch(
    interval: float = typer.Option(
        15.0, "--interval", help="Polling interval in seconds (polling mode only)."
    ),
    fsevents: bool = typer.Option(
        False,
        "--fsevents/--no-fsevents",
        help=(
            "Use FSEvents-based (watchdog) watching instead of polling. "
            "Polling is the default and is recommended for cloud-synced "
            "folders (e.g. Google Drive for Desktop), where FSEvents may "
            "not fire reliably."
        ),
    ),
) -> None:
    """Watch INBOX_DIR; on new audio files, run the full pipeline.

    Defaults to a polling watcher with a file-stability guard, which is
    reliable against cloud-sync filesystems (Google Drive for Desktop,
    etc.). Pass --fsevents to use the watchdog-based watcher instead.
    """
    cfg = get_config()
    cfg.ensure_dirs()

    inbox_dir = cfg.inbox_dir
    if not inbox_dir.exists():
        typer.echo(f"Inbox directory does not exist: {inbox_dir}", err=True)
        raise typer.Exit(code=1)

    conn = db.get_connection(cfg.db_path)
    db.init_db(conn)

    analyzer = _get_analyzer(cfg)

    if fsevents:
        typer.echo(f"Watching {inbox_dir} for new audio files (fsevents mode)...")
        watch_inbox(
            conn,
            inbox_dir=inbox_dir,
            analyzer=analyzer,
            whisper_bin=cfg.whisper_bin,
            whisper_model=cfg.whisper_model,
        )
    else:
        typer.echo(f"Watching {inbox_dir} for new audio files (polling mode, every {interval}s)...")
        poll_inbox(
            conn,
            inbox_dir=inbox_dir,
            analyzer=analyzer,
            whisper_bin=cfg.whisper_bin,
            whisper_model=cfg.whisper_model,
            interval=interval,
        )
    conn.close()


@app.command()
def review() -> None:
    """Generate today's markdown review and print a summary."""
    cfg = get_config()
    cfg.ensure_dirs()

    conn = db.get_connection(cfg.db_path)
    db.init_db(conn)

    out_path, summary = generate_report(conn, cfg.review_dir)
    conn.close()

    typer.echo(f"Wrote {out_path}")
    typer.echo(f"Due cards: {summary['due_count']}")
    typer.echo("Top recurring gaps:")
    if not summary["top_gaps"]:
        typer.echo("  (none yet)")
    for g in summary["top_gaps"][:10]:
        typer.echo(f"  - {g['hanzi']} ({g['pinyin']}) — {g['english']} [{g['times_missed']}x]")


GRADE_LABELS = {1: "again", 2: "hard", 3: "good", 4: "easy"}


@app.command()
def drill() -> None:
    """Run a terminal SRS session over due cards."""
    cfg = get_config()
    cfg.ensure_dirs()

    conn = db.get_connection(cfg.db_path)
    db.init_db(conn)

    due = db.due_cards(conn, db.today_iso())
    if not due:
        typer.echo("Nothing due. Nice work!")
        conn.close()
        return

    typer.echo(f"{len(due)} card(s) due. Ctrl-C to stop early.\n")

    for row in due:
        typer.echo(f"English: {row['english']}")
        if row["natural_example"]:
            typer.echo(f"Context: {row['natural_example']}")
        typer.prompt("Press Enter to reveal", default="", show_default=False)
        typer.echo(f"  {row['hanzi']}  ({row['pinyin']})")
        if row["your_attempt"]:
            typer.echo(f"  Your attempt was: {row['your_attempt']}")

        grade = typer.prompt(
            "Grade (1=again, 2=hard, 3=good, 4=easy)",
            type=int,
        )
        while grade not in GRADE_LABELS:
            grade = typer.prompt(
                "Please enter 1-4 (1=again, 2=hard, 3=good, 4=easy)", type=int
            )

        card = CardState(
            ease=row["ease"],
            interval_days=row["interval_days"],
            due_date=row["due_date"],
            reps=row["reps"],
            lapses=row["lapses"],
            state=row["state"],
        )
        updated = srs_review(card, grade)
        db.update_srs(
            conn,
            gap_id=row["id"],
            ease=updated.ease,
            interval_days=updated.interval_days,
            due_date=updated.due_date,
            reps=updated.reps,
            lapses=updated.lapses,
            state=updated.state,
        )
        typer.echo(
            f"  -> next due {updated.due_date} (state={updated.state}, "
            f"interval={updated.interval_days}d, ease={updated.ease})\n"
        )

    conn.close()
    typer.echo("Drill complete.")


@app.command()
def stats() -> None:
    """Show gaps by times_missed desc, and mastery breakdown by state."""
    cfg = get_config()
    cfg.ensure_dirs()

    conn = db.get_connection(cfg.db_path)
    db.init_db(conn)

    gaps = db.gaps_by_times_missed(conn)
    mastery = db.mastery_breakdown(conn)
    conn.close()

    typer.echo(f"Total gaps: {len(gaps)}")
    typer.echo("\nMastery breakdown:")
    for state in ("new", "learning", "review", "mastered"):
        typer.echo(f"  {state}: {mastery.get(state, 0)}")

    typer.echo("\nTop gaps by times missed:")
    for g in gaps[:25]:
        typer.echo(
            f"  {g['times_missed']:>3}x  {g['hanzi']} ({g['pinyin']}) — "
            f"{g['english']} [{g['category']}]"
        )


@app.command()
def realtime() -> None:
    """Realtime captioning mode (planned phase 2)."""
    typer.echo("Realtime mode is a planned phase 2 — see README.")


if __name__ == "__main__":
    app()
