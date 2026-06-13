"""Generate a daily markdown review of top gaps + due cards."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from translator.store import db

TOP_GAPS_LIMIT = 15


def generate_report(conn: sqlite3.Connection, review_dir: Path) -> tuple[Path, dict]:
    """Write `review/YYYY-MM-DD.md` and return (path, summary dict).

    summary contains: top_gaps (list of rows), due_count (int), today (str).
    """
    today = db.today_iso()
    review_dir.mkdir(parents=True, exist_ok=True)
    out_path = review_dir / f"{today}.md"

    top_gaps = db.gaps_by_times_missed(conn)[:TOP_GAPS_LIMIT]
    due = db.due_cards(conn, today)
    mastery = db.mastery_breakdown(conn)

    lines = [f"# Review — {today}", ""]

    lines.append(f"## Due cards: {len(due)}")
    lines.append("")
    if due:
        for row in due[:25]:
            lines.append(
                f"- **{row['hanzi']}** ({row['pinyin']}) — {row['english']} "
                f"[{row['category']}, missed {row['times_missed']}x, state={row['state']}]"
            )
    else:
        lines.append("_Nothing due. Nice work._")
    lines.append("")

    lines.append(f"## Top recurring gaps (top {TOP_GAPS_LIMIT} by times missed)")
    lines.append("")
    if top_gaps:
        lines.append("| Hanzi | Pinyin | English | Category | Times Missed | Last Seen |")
        lines.append("|---|---|---|---|---|---|")
        for g in top_gaps:
            lines.append(
                f"| {g['hanzi']} | {g['pinyin']} | {g['english']} | {g['category']} "
                f"| {g['times_missed']} | {g['last_seen'][:10]} |"
            )
    else:
        lines.append("_No gaps recorded yet. Run `translator process` on some audio first._")
    lines.append("")

    lines.append("## Mastery breakdown")
    lines.append("")
    if mastery:
        for state, count in mastery.items():
            lines.append(f"- {state}: {count}")
    else:
        lines.append("_No cards yet._")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")

    summary = {"top_gaps": top_gaps, "due_count": len(due), "today": today, "mastery": mastery}
    return out_path, summary
