-- translator database schema
-- sqlite3, applied idempotently via CREATE TABLE IF NOT EXISTS

CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file TEXT NOT NULL,
    sha256      TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL,
    duration_sec REAL,
    transcript  TEXT,
    status      TEXT NOT NULL DEFAULT 'pending'  -- pending|transcribed|analyzed|error
);

CREATE TABLE IF NOT EXISTS utterances (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    idx         INTEGER NOT NULL,
    raw_text    TEXT,
    natural_zh  TEXT,
    english_gloss TEXT
);

CREATE TABLE IF NOT EXISTS gaps (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    hanzi           TEXT NOT NULL UNIQUE,
    pinyin          TEXT,
    english         TEXT,
    pos             TEXT,
    category        TEXT,  -- vocab|grammar|measure_word|collocation|idiom
    natural_example TEXT,
    your_attempt    TEXT,
    first_seen      TEXT NOT NULL,
    times_missed    INTEGER NOT NULL DEFAULT 1,
    last_seen       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS srs (
    gap_id        INTEGER PRIMARY KEY REFERENCES gaps(id) ON DELETE CASCADE,
    ease          REAL NOT NULL DEFAULT 2.5,
    interval_days REAL NOT NULL DEFAULT 0,
    due_date      TEXT,
    reps          INTEGER NOT NULL DEFAULT 0,
    lapses        INTEGER NOT NULL DEFAULT 0,
    last_reviewed TEXT,
    state         TEXT NOT NULL DEFAULT 'new'  -- new|learning|review|mastered
);

CREATE INDEX IF NOT EXISTS idx_utterances_session ON utterances(session_id);
CREATE INDEX IF NOT EXISTS idx_gaps_times_missed ON gaps(times_missed DESC);
CREATE INDEX IF NOT EXISTS idx_srs_due_date ON srs(due_date);
