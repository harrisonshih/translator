"""SM-2 (Anki-style) spaced-repetition scheduler.

Pure-Python implementation operating on plain values so it's easy to unit
test without a database. `store/db.py` wires `due_cards()` / `update_srs()`
around this.

Grades (1-4), mapped to SM-2 "quality" (0-5):
    1 = again -> quality 0  (lapse: reset interval, decrement ease)
    2 = hard  -> quality 3
    3 = good  -> quality 4
    4 = easy  -> quality 5

States: new -> learning -> review -> mastered
    - new/learning: short fixed-ish intervals while reps are low
    - review: standard SM-2 interval growth
    - mastered: once interval_days exceeds MASTERED_THRESHOLD_DAYS
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

EASE_FLOOR = 1.3
MASTERED_THRESHOLD_DAYS = 60

# Map UI grades (1-4) to SM-2 quality (0-5).
GRADE_TO_QUALITY = {1: 0, 2: 3, 3: 4, 4: 5}


@dataclass
class CardState:
    """Mirrors the relevant columns of the `srs` table."""

    ease: float = 2.5
    interval_days: float = 0.0
    due_date: str | None = None
    reps: int = 0
    lapses: int = 0
    state: str = "new"


def _parse_date(value: str | None) -> date:
    if not value:
        return date.today()
    return datetime.fromisoformat(value).date()


def review(card: CardState, grade: int, today: date | None = None) -> CardState:
    """Apply a review grade (1-4) to `card`, returning the updated CardState.

    Does not mutate the input.
    """
    if grade not in GRADE_TO_QUALITY:
        raise ValueError(f"grade must be 1-4 (again/hard/good/easy), got {grade}")

    today = today or date.today()
    quality = GRADE_TO_QUALITY[grade]

    ease = card.ease
    interval = card.interval_days
    reps = card.reps
    lapses = card.lapses

    if grade == 1:
        # Lapse: reset progress, penalize ease.
        lapses += 1
        reps = 0
        interval = 0.0
        ease = max(EASE_FLOOR, ease - 0.2)
        new_state = "learning"
        next_interval = 1.0  # see it again tomorrow
    else:
        # Update ease using the SM-2 formula.
        ease = ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        ease = max(EASE_FLOOR, ease)
        reps += 1

        if reps == 1:
            next_interval = 1.0
        elif reps == 2:
            next_interval = 6.0
        else:
            next_interval = round(interval * ease, 2) if interval > 0 else 6.0

        interval = next_interval

        if interval > MASTERED_THRESHOLD_DAYS:
            new_state = "mastered"
        else:
            new_state = "review"

    due_date = (today + timedelta(days=max(1, round(next_interval)))).isoformat()

    return CardState(
        ease=round(ease, 4),
        interval_days=interval,
        due_date=due_date,
        reps=reps,
        lapses=lapses,
        state=new_state,
    )
