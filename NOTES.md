# NOTES — live state

> Working scratchpad. Update the top two sections every session so the next fresh `claude` run picks up exactly where you left off. Keep it short; move durable facts into `CLAUDE.md`.

## Last done (2026-06-13)
- Scaffolded the full project (15 modules, SQLite schema, SM-2 SRS, typer CLI, README, setup script). Committed on `main`.
- Verified: `translator --help` (7 commands), DB schema applies idempotently, SM-2 intervals advance + lapse + promote-to-mastered correctly.
- Added `CLAUDE.md` + this `NOTES.md` for cross-session context.
- **Hardened the analyzer (the brain), Opus-authored:** rewrote `analyze/prompt.py` with a sharp gap rubric + the key slip-vs-gap rule (don't flag basic words spoken in English, e.g. 三/贵) + a pinned worked few-shot example; switched `claude.py` to a multi-turn `build_messages()` (few-shot + transcript).
- **Built offline eval harness:** `tests/fixtures/*.txt` (4 realistic Chinglish transcripts: landlord, errands, feelings, restaurant) + `tests/fixtures/EXPECTED.md` (golden gaps, incl. what should NOT surface) + `tests/eval_analyzer.py` (dry mode w/o key checks prompt+parser+structure; live mode runs analyzer over fixtures). Dry eval passes.

## Next up (in order)
1. Run `./scripts/setup.sh` — installs whisper-cpp/ffmpeg, downloads ggml-large-v3 (~3GB). **Owner action.**
2. `cp .env.example .env`, set `ANTHROPIC_API_KEY`. **Owner action.**
3. **Tune the brain with NO audio needed:** `python tests/eval_analyzer.py` (with key set) → compare gaps vs `tests/fixtures/EXPECTED.md` → iterate on `analyze/prompt.py`. Do this before bothering with whisper.
4. Then record one short Chinglish snippet → `inbox/` → `translator process inbox/` for the first real transcribe→analyze→store run.
5. Decide whether to pin `-l zh` vs `-l auto` after seeing real transcription quality.

## Analyzer backend (fungible)
- `ANALYZER_BACKEND=openrouter|claude` in `.env`; default openrouter + `qwen/qwen-2.5-72b-instruct`. Adapters: `analyze/openrouter.py`, `analyze/claude.py`, picked by `analyze/factory.py:make_analyzer`.
- **Qwen-2.5-72b quality read (2026-06-13, live eval vs EXPECTED.md):** strong recall + clean structure, but weaker conservatism than rubric — flagged beginner slips that should be skipped (贵/expensive, 菜/dish, 付/pay, 休息/take-a-break). One pinyin bug: 包裹 → "guǒbāo" (should be bāoguǒ). Verdict: ~80% there, fine to start; Claude likely tighter. A/B later.
- **Two cheap levers to clean Qwen up (not yet done):** (1) strengthen/blocklist the conservatism instruction in `prompt.py`; (2) add a deterministic HSK1-2 stoplist post-filter in the pipeline (drop 贵/菜/三/两/付/你/我… before storage) — model-agnostic safety net, worth having regardless.

## Open questions / decisions pending
- Analyzer prompt quality is unproven on real Chinglish — expect to iterate after the first few sessions.
- Whether to keep raw audio in an archive dir after processing, or delete post-transcription (privacy vs. re-analysis later).
- Realtime mode (phase 2): not started; design sketch is in README.

## Don't forget
- Audio stays local; only text goes to Claude. Don't add a cloud STT.
- `times_missed` is the priority signal — frequency of a gap drives review order.
