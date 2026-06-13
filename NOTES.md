# NOTES — live state

> Working scratchpad. Update the top two sections every session so the next fresh `claude` run picks up exactly where you left off. Keep it short; move durable facts into `CLAUDE.md`.

## Last done (2026-06-13)
- Scaffolded the full project (15 modules, SQLite schema, SM-2 SRS, typer CLI, README, setup script). Committed on `main`.
- Verified: `translator --help` (7 commands), DB schema applies idempotently, SM-2 intervals advance + lapse + promote-to-mastered correctly.
- Added `CLAUDE.md` + this `NOTES.md` for cross-session context.

## Next up (in order)
1. Run `./scripts/setup.sh` — installs whisper-cpp/ffmpeg, downloads ggml-large-v3 (~3GB). **Owner action.**
2. `cp .env.example .env`, set `ANTHROPIC_API_KEY`. **Owner action.**
3. Record one short Chinglish snippet, drop in `inbox/`, run `translator process inbox/` — first real end-to-end test of transcribe → analyze → store.
4. Eyeball the mined gaps for quality; tune the analyzer prompt in `src/translator/analyze/prompt.py` if gaps are noisy or missing real ones.
5. Decide whether to pin `-l zh` vs `-l auto` after seeing real transcription quality.

## Open questions / decisions pending
- Analyzer prompt quality is unproven on real Chinglish — expect to iterate after the first few sessions.
- Whether to keep raw audio in an archive dir after processing, or delete post-transcription (privacy vs. re-analysis later).
- Realtime mode (phase 2): not started; design sketch is in README.

## Don't forget
- Audio stays local; only text goes to Claude. Don't add a cloud STT.
- `times_missed` is the priority signal — frequency of a gap drives review order.
