# translator — project context

Personal Mandarin-learning tool. The owner is conversationally fluent but has weak vocab and drops into English ("Chinglish") whenever he lacks a word. This tool mines exactly those gaps from his own recordings and grows a spaced-repetition deck of his real weaknesses over time. **His own speech is the curriculum.**

> Read this file + `NOTES.md` at the start of every session. `NOTES.md` holds live state (what was last done / what's next). Update `NOTES.md` as you work — that's how context survives between sessions without replaying a transcript.

## Account anchor — IMPORTANT

This project anchors to the owner's **personal** Google account — a separate **landlord/property-management** Google account is used for other projects and must never be used here (it can't see this project's Drive files; calls to it will 404).

Account-specific details (which account, the real Drive mount path) are kept out of this repo. They live in `account.md` inside this project's Drive folder — the same folder set as `INBOX_DIR` in `.env`, synced across devices — read that file at the start of a session for the actual paths/identifiers. `.env` (gitignored) also has `INBOX_DIR` pointing at the real mount.

## Pipeline (offline-first, file-in / deck-out)

```
inbox/ (drop iPhone Voice Memos / Plaud exports)
  → transcribe/  whisper.cpp, local, verbatim EN+ZH (the Chinglish IS the signal — never "clean" it)
  → analyze/     Claude reconstructs the natural Mandarin he should've said, diffs it, extracts missing vocab/grammar as structured gaps
  → store/       SQLite: dedup gaps by hanzi, times_missed = priority
  → srs/ review/ SM-2 scheduling + daily markdown review under review/
```

## File map

- `config.py` (project root) — loads `.env` + defaults into a Config dataclass. Imported via a small sys.path shim in `cli.py`.
- `src/translator/cli.py` — typer app, entrypoint `translator`. Commands: `setup process watch review drill stats realtime`.
- `src/translator/ingest/watcher.py` — `process_path()` (batch) + `watch_inbox()` (watchdog). sha256 dedup so a file is never reprocessed.
- `src/translator/transcribe/whisper.py` — ffmpeg → 16kHz mono wav → `whisper-cli` → `.txt`. Binary name configurable via `WHISPER_BIN`.
- `src/translator/analyze/` — `base.py` (Analyzer protocol + Gap/Utterance dataclasses), `claude.py` (ClaudeAnalyzer), `prompt.py` (the tutor prompt). Pluggable so a local/Ollama analyzer can be added later.
- `src/translator/store/` — `db.py` (CRUD, hanzi-dedup upsert), `schema.sql` (sessions/utterances/gaps/srs).
- `src/translator/srs/scheduler.py` — SM-2 (ease floor 1.3, new→learning→review→mastered>60d).
- `src/translator/review/report.py` — writes `review/YYYY-MM-DD.md`.

## Conventions

- Python 3.14, `uv` for env/deps, `typer` for CLI. Venv at `.venv` (`source .venv/bin/activate`).
- Lowercase kebab dir names. Solo repo → commit directly to `main`, no PR. Don't push unless asked.
- Only transcribed **text** goes to Claude; **audio never leaves the machine**. Keep it that way.
- Analyzer model default `claude-sonnet-4-6` (in `.env`). Keep the analysis judgment-heavy work on Claude; local models are too weak at nuanced Mandarin.

## Gotchas

- whisper.cpp `-l auto` can mis-detect language on heavily code-switched audio. If detection wobbles on real snippets, pin `-l zh` in `transcribe/whisper.py`.
- Needs one-time setup before any real run: `./scripts/setup.sh` (brew whisper-cpp/ffmpeg + ~3GB ggml-large-v3 model) and `ANTHROPIC_API_KEY` in `.env`.

## Status

Scaffolded 2026-06-13. CLI/DB/SM-2 verified. Full audio→whisper→Claude path NOT yet run end-to-end (awaiting model download + API key + first real recording). **Realtime mode is phase 2 — not built.** See `NOTES.md` for current state.
