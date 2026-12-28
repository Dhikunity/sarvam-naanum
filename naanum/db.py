"""The database: one file inside the private data folder."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS story (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- ids are never reused, so an old link cannot open a new story
    nickname TEXT NOT NULL,
    language TEXT NOT NULL,
    theme TEXT NOT NULL,
    title_en TEXT NOT NULL,
    summary_en TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'review', 'published', 'declined')),
    is_sample INTEGER NOT NULL,
    show_help INTEGER NOT NULL DEFAULT 0,
    flagged INTEGER NOT NULL DEFAULT 0,
    video_ok INTEGER NOT NULL,
    consent_at TEXT,
    token TEXT NOT NULL UNIQUE,
    revision INTEGER NOT NULL DEFAULT 0,  -- goes up whenever the content changes
    source TEXT NOT NULL DEFAULT 'admin' CHECK (source IN ('admin', 'invited', 'visitor')),
    created TEXT NOT NULL,
    described INTEGER,  -- the revision the administrator wrote the title and summary for; empty if they were drafted
    other_voice INTEGER NOT NULL DEFAULT 0,  -- a computer voice reads their words, and their recordings are never kept
    own_voice TEXT,  -- the day they agreed that a copy of their voice may read their translations; empty means no
    answers TEXT,  -- the shared question this is a quick answer to; empty for a whole story
    replies_to INTEGER  -- the voice this responds to. It stays when that voice is removed, so that the response is never mistaken for one
);
CREATE TABLE IF NOT EXISTS clip (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id INTEGER NOT NULL REFERENCES story ON DELETE CASCADE,
    prompt INTEGER NOT NULL,
    audio TEXT NOT NULL,
    transcript TEXT NOT NULL,
    gist_en TEXT NOT NULL,
    computer_voice INTEGER NOT NULL,
    unsure INTEGER NOT NULL  -- the Kind Filter could not decide, so the administrator should listen closely
);
CREATE TABLE IF NOT EXISTS preloaded (  -- samples that came with the app, so that one the administrator removed never comes back
    nickname TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS invite (  -- private links that nobody has used yet
    token TEXT PRIMARY KEY,
    made TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS caption (
    clip_id INTEGER NOT NULL REFERENCES clip ON DELETE CASCADE,
    language TEXT NOT NULL,
    text TEXT NOT NULL,
    softened INTEGER NOT NULL,
    checked INTEGER NOT NULL,
    PRIMARY KEY (clip_id, language)
);
CREATE TABLE IF NOT EXISTS voiced (  -- translations read in a copy of the storyteller's own voice, only while they agree
    clip_id INTEGER NOT NULL REFERENCES clip ON DELETE CASCADE,
    language TEXT NOT NULL,
    audio BLOB NOT NULL,  -- kept in here, so that it goes when the clip, the translation or the yes goes
    PRIMARY KEY (clip_id, language)
);
CREATE TABLE IF NOT EXISTS signed (  -- a voice in Indian Sign Language, made for the first person who asked
    clip_id INTEGER NOT NULL REFERENCES clip ON DELETE CASCADE,
    language TEXT NOT NULL,  -- of the words that stand beside the signs
    text TEXT NOT NULL,  -- the words they were made from, and the list of signs. If either changes, they are made again
    book TEXT NOT NULL,
    signs TEXT NOT NULL,
    PRIMARY KEY (clip_id, language)
);
CREATE TABLE IF NOT EXISTS question (  -- only questions that passed both checks are ever stored
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id INTEGER NOT NULL REFERENCES story ON DELETE CASCADE,
    browser_id TEXT,  -- who asked; emptied once they have heard the reply
    text TEXT NOT NULL,
    language TEXT NOT NULL,
    heard TEXT NOT NULL,  -- the question in the storyteller's language
    text_en TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'review', 'published')),
    returned INTEGER NOT NULL DEFAULT 0,  -- the administrator asked for another reply
    revision INTEGER NOT NULL DEFAULT 0,  -- goes up whenever the reply changes, and never starts again
    clip_id INTEGER REFERENCES clip ON DELETE SET NULL,
    changed TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reply (  -- kept apart from clips until both approvals, so nothing public can reach it
    question_id INTEGER PRIMARY KEY REFERENCES question ON DELETE CASCADE,
    audio TEXT NOT NULL,
    transcript TEXT NOT NULL,
    gist_en TEXT NOT NULL,
    captions TEXT NOT NULL,
    computer_voice INTEGER NOT NULL,
    unsure INTEGER NOT NULL,
    flagged INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS waiting (  -- recordings held until the speaker chooses, for a day at most
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id INTEGER NOT NULL REFERENCES story ON DELETE CASCADE,
    prompt INTEGER NOT NULL,
    wav BLOB NOT NULL,
    prepared TEXT NOT NULL,
    since TEXT NOT NULL,
    question_id INTEGER REFERENCES question ON DELETE CASCADE,  -- set when this is a reply to a question
    UNIQUE (story_id, prompt, question_id)
);
CREATE TABLE IF NOT EXISTS reach (
    story_id INTEGER NOT NULL REFERENCES story ON DELETE CASCADE,
    browser_id TEXT NOT NULL,
    language TEXT,  -- the one they read in
    PRIMARY KEY (story_id, browser_id)
);
CREATE TABLE IF NOT EXISTS mark (  -- one tap on a voice: "Naanum" (me too), saved for later, or passed on
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- so that a timeline can show the newest first
    story_id INTEGER NOT NULL REFERENCES story ON DELETE CASCADE,
    browser_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('naanum', 'saved', 'reposted')),
    UNIQUE (story_id, browser_id, kind)
);
CREATE TABLE IF NOT EXISTS timeline (  -- the public address of someone's reposts. It never gives away their browser.
    link TEXT PRIMARY KEY,
    browser_id TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS feeling (
    answer TEXT PRIMARY KEY CHECK (answer IN ('yes', 'little', 'no')),
    total INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS talk (  -- live talks: when and why they ended, never what was said
    room TEXT NOT NULL,
    started TEXT NOT NULL,
    ended TEXT NOT NULL,
    reason TEXT NOT NULL,
    seeker_report TEXT,
    teller_report TEXT
);
CREATE TABLE IF NOT EXISTS pass_key (  -- one random value that signs the administrator's pass, kept so that it outlives a server
    id INTEGER PRIMARY KEY CHECK (id = 1),
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS push_key (  -- the key phones know Naanum's notifications by. A new one would silence them all.
    id INTEGER PRIMARY KEY CHECK (id = 1),
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS phone (  -- where notifications go, only while someone wants them
    browser_id TEXT PRIMARY KEY,
    endpoint TEXT NOT NULL UNIQUE,
    p256dh TEXT NOT NULL,
    auth TEXT NOT NULL,
    language TEXT NOT NULL,
    site TEXT NOT NULL,  -- Naanum's own address, as this phone knows it
    asked TEXT  -- the last day it was told about someone new
);
CREATE TABLE IF NOT EXISTS follow (  -- which voices are theirs. Nothing else connects a browser with a story, so it goes when they turn this off.
    browser_id TEXT NOT NULL REFERENCES phone ON DELETE CASCADE,
    story_id INTEGER NOT NULL REFERENCES story ON DELETE CASCADE,
    told INTEGER NOT NULL DEFAULT 0,  -- how many people had said Naanum when they last heard about it
    PRIMARY KEY (browser_id, story_id)
);
CREATE TABLE IF NOT EXISTS spending (
    day TEXT NOT NULL,
    browser_id TEXT NOT NULL,
    paise REAL NOT NULL,
    PRIMARY KEY (day, browser_id)
);
"""


def connect(data_dir: Path) -> sqlite3.Connection:
    data_dir.mkdir(parents=True, exist_ok=True)
    # The app is one worker on one event loop, so one shared connection is enough.
    # Routes and dependencies must therefore be `async def`. tests/test_limits.py checks that.
    conn = sqlite3.connect(data_dir / "naanum.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    prepare(conn)
    return conn


def prepare(conn: sqlite3.Connection) -> None:
    """Makes the tables, and brings a database from an earlier version up to date."""
    conn.execute("PRAGMA foreign_keys = ON")
    # Removed words are overwritten in the file, not just hidden.
    conn.execute("PRAGMA secure_delete = ON")
    conn.executescript(SCHEMA)
    for table, column, kind in (("story", "own_voice", "TEXT"), ("story", "answers", "TEXT"), ("reach", "language", "TEXT"),
                                ("story", "replies_to", "INTEGER")):  # added on 26 December
        if column not in {known["name"] for known in conn.execute(f"PRAGMA table_info({table})")}:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
