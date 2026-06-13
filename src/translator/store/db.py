"""SQLite storage layer: connection, schema migration, and CRUD helpers."""

from __future__ import annotations

import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: Path | str) -> sqlite3.Connection:
    """Open a connection to the sqlite DB, creating parent dirs as needed."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Apply schema.sql. Safe to call repeatedly (idempotent CREATE IF NOT EXISTS)."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.commit()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def normalize_hanzi(text: str) -> str:
    """Normalize a hanzi string for dedup comparisons (NFC, trimmed)."""
    return unicodedata.normalize("NFC", text).strip()


# ---------------------------------------------------------------------------
# sessions
# ---------------------------------------------------------------------------

def get_session_by_sha256(conn: sqlite3.Connection, sha256: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM sessions WHERE sha256 = ?", (sha256,)
    ).fetchone()


def create_session(
    conn: sqlite3.Connection,
    source_file: str,
    sha256: str,
    duration_sec: float | None = None,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO sessions (source_file, sha256, created_at, duration_sec, status)
        VALUES (?, ?, ?, ?, 'pending')
        """,
        (source_file, sha256, now_iso(), duration_sec),
    )
    conn.commit()
    return cur.lastrowid


def update_session_transcript(
    conn: sqlite3.Connection, session_id: int, transcript: str, status: str = "transcribed"
) -> None:
    conn.execute(
        "UPDATE sessions SET transcript = ?, status = ? WHERE id = ?",
        (transcript, status, session_id),
    )
    conn.commit()


def update_session_status(conn: sqlite3.Connection, session_id: int, status: str) -> None:
    conn.execute("UPDATE sessions SET status = ? WHERE id = ?", (status, session_id))
    conn.commit()


# ---------------------------------------------------------------------------
# utterances
# ---------------------------------------------------------------------------

def insert_utterance(
    conn: sqlite3.Connection,
    session_id: int,
    idx: int,
    raw_text: str,
    natural_zh: str,
    english_gloss: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO utterances (session_id, idx, raw_text, natural_zh, english_gloss)
        VALUES (?, ?, ?, ?, ?)
        """,
        (session_id, idx, raw_text, natural_zh, english_gloss),
    )
    conn.commit()
    return cur.lastrowid


# ---------------------------------------------------------------------------
# gaps + srs
# ---------------------------------------------------------------------------

def upsert_gap(
    conn: sqlite3.Connection,
    hanzi: str,
    pinyin: str,
    english: str,
    pos: str,
    category: str,
    natural_example: str,
    your_attempt: str,
) -> int:
    """Insert a new gap, or if the normalized hanzi already exists, bump
    times_missed / last_seen instead of creating a duplicate.

    Also ensures a corresponding `srs` row exists (state='new').
    Returns the gap id.
    """
    hanzi_norm = normalize_hanzi(hanzi)
    existing = conn.execute(
        "SELECT id FROM gaps WHERE hanzi = ?", (hanzi_norm,)
    ).fetchone()

    if existing is not None:
        gap_id = existing["id"]
        conn.execute(
            "UPDATE gaps SET times_missed = times_missed + 1, last_seen = ? WHERE id = ?",
            (now_iso(), gap_id),
        )
    else:
        cur = conn.execute(
            """
            INSERT INTO gaps (
                hanzi, pinyin, english, pos, category,
                natural_example, your_attempt, first_seen, times_missed, last_seen
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                hanzi_norm,
                pinyin,
                english,
                pos,
                category,
                natural_example,
                your_attempt,
                now_iso(),
                now_iso(),
            ),
        )
        gap_id = cur.lastrowid

    # Ensure an SRS row exists for this gap so it shows up as a 'new' due card.
    srs_row = conn.execute("SELECT gap_id FROM srs WHERE gap_id = ?", (gap_id,)).fetchone()
    if srs_row is None:
        conn.execute(
            """
            INSERT INTO srs (gap_id, ease, interval_days, due_date, reps, lapses, state)
            VALUES (?, 2.5, 0, ?, 0, 0, 'new')
            """,
            (gap_id, today_iso()),
        )

    conn.commit()
    return gap_id


def gaps_by_times_missed(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM gaps ORDER BY times_missed DESC, last_seen DESC"
    ).fetchall()


def mastery_breakdown(conn: sqlite3.Connection) -> dict[str, int]:
    rows = conn.execute(
        "SELECT state, COUNT(*) AS n FROM srs GROUP BY state"
    ).fetchall()
    return {row["state"]: row["n"] for row in rows}


# ---------------------------------------------------------------------------
# srs queries
# ---------------------------------------------------------------------------

def due_cards(conn: sqlite3.Connection, today: str | None = None) -> list[sqlite3.Row]:
    """Return gaps (joined with srs) that are due for review.

    A card is due if srs.state == 'new' or srs.due_date <= today.
    """
    today = today or today_iso()
    return conn.execute(
        """
        SELECT g.*, s.ease, s.interval_days, s.due_date, s.reps, s.lapses,
               s.last_reviewed, s.state
        FROM gaps g
        JOIN srs s ON s.gap_id = g.id
        WHERE s.state = 'new' OR s.due_date <= ?
        ORDER BY (s.state = 'new') DESC, s.due_date ASC
        """,
        (today,),
    ).fetchall()


def get_srs(conn: sqlite3.Connection, gap_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM srs WHERE gap_id = ?", (gap_id,)).fetchone()


def update_srs(
    conn: sqlite3.Connection,
    gap_id: int,
    ease: float,
    interval_days: float,
    due_date: str,
    reps: int,
    lapses: int,
    state: str,
) -> None:
    conn.execute(
        """
        UPDATE srs
        SET ease = ?, interval_days = ?, due_date = ?, reps = ?, lapses = ?,
            last_reviewed = ?, state = ?
        WHERE gap_id = ?
        """,
        (ease, interval_days, due_date, reps, lapses, now_iso(), state, gap_id),
    )
    conn.commit()
