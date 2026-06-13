# translator

A personal language-learning pipeline. Record yourself speaking
"Chinglish" (code-switched English + Mandarin), drop the audio in
`inbox/`, and `translator` will:

1. **Transcribe** it locally (whisper.cpp — no cloud STT).
2. **Analyze** the transcript with Claude to figure out the natural
   Mandarin you *should* have said, and mine the specific vocab/grammar
   you were missing (the words you fell back to English for).
3. **Track** those gaps over time in SQLite, deduped and counted by how
   often you miss them.
4. **Drill** them with a spaced-repetition (SM-2 / Anki-style) study deck.

## Pipeline

```
 audio file (.m4a/.mp3/.wav/.aac/.flac)
        |
        v
  ffmpeg -> 16kHz mono wav
        |
        v
  whisper-cli (whisper.cpp)  --------->  transcript (verbatim, Chinglish kept as-is)
        |
        v
  Claude (ClaudeAnalyzer)
    - segments into utterances
    - natural_zh + english_gloss per utterance
    - extracts "gaps": vocab/grammar/measure_word/collocation/idiom
        |
        v
  SQLite (sessions, utterances, gaps, srs)
        |
        v
  translator review   -> review/YYYY-MM-DD.md (top gaps + due cards)
  translator drill    -> terminal SM-2 study session
  translator stats    -> gaps by times_missed, mastery breakdown
```

## Setup

```bash
cd ~/projects/translator
./scripts/setup.sh        # brew install whisper-cpp ffmpeg; downloads ggml-large-v3 model
cp .env.example .env       # then edit .env and set ANTHROPIC_API_KEY

uv venv
uv pip install -e .
```

`.env` keys:

- `ANTHROPIC_API_KEY` — required for analysis.
- `ANALYZER_MODEL` — defaults to `claude-sonnet-4-6`.
- `INBOX_DIR` — defaults to `./inbox`.
- `WHISPER_BIN` — `whisper-cli` (or `main` for older whisper.cpp builds).
- `WHISPER_MODEL` — path to a ggml model, defaults to `./models/ggml-large-v3.bin`.

## Day-to-day loop

1. Record yourself talking (notes app, voice memo, whatever) and drop the
   audio file into `inbox/`.
2. Either:
   - `translator watch` — leave this running; it picks up new files
     automatically, or
   - `translator process inbox/` — one-shot batch processing of everything
     in a folder (or `translator process path/to/file.m4a` for a single file).
3. `translator review` — generates `review/YYYY-MM-DD.md` with your top
   recurring gaps and a count of cards due today, and prints a summary.
4. `translator drill` — terminal SRS session: shows the English/context,
   you try to recall the Mandarin, reveal the answer, grade yourself
   1 (again) / 2 (hard) / 3 (good) / 4 (easy).
5. `translator stats` — see your full gap list ranked by how often you've
   missed it, and your mastery breakdown (new/learning/review/mastered).

Processing is idempotent: each audio file's sha256 is recorded in
`sessions`, so re-running `process` or re-dropping a file into `inbox/`
never reprocesses it.

## Watching a Google Drive folder

`translator watch` defaults to a **polling** watcher rather than the
FSEvents-based (`watchdog`) one, because macOS FSEvents does not reliably
fire for files that arrive via cloud sync (e.g. an audio file recorded on
your iPhone with Plaud, uploaded to Drive, and synced down to this Mac).
Google Drive for Desktop can also present files as online-only placeholders
or write them incrementally while syncing.

To use this:

- Set `INBOX_DIR` in `.env` to a folder inside your Google Drive for Desktop
  mount, e.g.:
  ```
  INBOX_DIR=/Users/<you>/Library/CloudStorage/GoogleDrive-<acct>/My Drive/Translator
  ```
- Run `translator watch` (polling is the default, every 15s — override with
  `--interval`).
- Drop audio into that Drive folder from any device. Once it finishes
  syncing down to this Mac, the watcher picks it up automatically.

The polling watcher applies a **file-stability guard**: a file is only
considered "ready" once its size is unchanged across two consecutive scans,
and files with sync-in-progress suffixes (`.tmp`, `.partial`,
`.crdownload`, `.driveupload`, `.drivedownload`) or `0` bytes are ignored.
This avoids transcribing a half-synced file.

If you'd rather use the FSEvents-based watcher (e.g. for a local, non-cloud
`inbox/` folder), pass `--fsevents`.

## Data model

- **sessions** — one row per audio file processed (dedup key: sha256).
  `status`: `pending -> transcribed -> analyzed`, or `error`.
- **utterances** — per-session sentence-level breakdown: `raw_text`
  (verbatim Chinglish), `natural_zh` (what a native speaker would say),
  `english_gloss`.
- **gaps** — your accumulated vocabulary/grammar gap list, deduped by
  normalized hanzi. `times_missed` increments and `last_seen` updates
  every time the same gap shows up again.
- **srs** — one row per gap, SM-2 scheduling state (`ease`,
  `interval_days`, `due_date`, `reps`, `lapses`, `state`).

## Phase 2: realtime mode

Out of scope for now (`translator realtime` just prints a pointer to this
section). The planned approach:

- Capture mic audio in short rolling chunks (e.g. 5-10s windows).
- Run each chunk through whisper.cpp as it completes.
- Feed the rolling transcript to the analyzer (or a lighter/faster
  heuristic) to detect, live, when you're about to fall back to English.
- Display an on-screen caption suggesting the Mandarin word/phrase you're
  missing in near-real-time, so you can self-correct mid-sentence instead
  of after the fact.

This needs a streaming-friendly analyzer path and a UI layer, neither of
which exist yet — the current pipeline is batch/offline only.
