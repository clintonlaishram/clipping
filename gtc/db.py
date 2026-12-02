"""SQLite storage for clips, posts, settings and custom bleep words."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import DATA

SCHEMA = """
CREATE TABLE IF NOT EXISTS clips (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,   -- also the public "Case #"
    status          TEXT NOT NULL DEFAULT 'ready',
        -- ready → in_review → approved/scheduled → posted
        --                   ↘ rejected            ↘ failed
        -- rerender (after /title, /bleep …) → ready again
    streamer        TEXT,
    source_url      TEXT,
    source_start    REAL,
    source_end      REAL,
    raw_path        TEXT,          -- cut source segment (before branding)
    video_path      TEXT,          -- final branded render
    heading         TEXT,
    caption         TEXT,
    spice           INTEGER DEFAULT 3,   -- Wanted Level 1-6
    format          TEXT DEFAULT 'single',
    checks_json     TEXT DEFAULT '{}',
    risk_level      TEXT DEFAULT 'unknown',
    bleeps_json     TEXT DEFAULT '[]',   -- list of [start, end] seconds
    platforms       TEXT DEFAULT 'yt,ig,fb',
    scheduled_at    TEXT,
    reject_reason   TEXT,
    tg_message_id   INTEGER,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS posts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    clip_id     INTEGER NOT NULL REFERENCES clips(id),
    platform    TEXT NOT NULL,           -- yt | ig | fb
    status      TEXT NOT NULL DEFAULT 'queued',   -- queued | posted | failed | deleted
    remote_id   TEXT,
    url         TEXT,
    error       TEXT,
    posted_at   TEXT,
    UNIQUE (clip_id, platform)
);
CREATE TABLE IF NOT EXISTS kv (
    key   TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS custom_words (
    word TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS sources (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    platform       TEXT NOT NULL,          -- youtube | twitch
    item_id        TEXT NOT NULL,
    streamer       TEXT NOT NULL,
    lang           TEXT,
    kind           TEXT NOT NULL,          -- vod | clip | live
    title          TEXT,
    url            TEXT NOT NULL,
    duration       REAL,
    views          INTEGER,
    segments_json  TEXT DEFAULT '[]',      -- GTA VI parts: [[start, end], …] seconds
    status         TEXT NOT NULL DEFAULT 'new',  -- new | live | picked | done | skipped
    skip_reason    TEXT,
    priority       REAL DEFAULT 0,
    first_seen     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    UNIQUE (platform, item_id)
);
CREATE TABLE IF NOT EXISTS events (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    clip_id  INTEGER,
    kind     TEXT NOT NULL,
    detail   TEXT,
    at       TEXT NOT NULL
);

-- Phase 7: a specific story mission (e.g. Mandy) located inside creators' streams
CREATE TABLE IF NOT EXISTS mission_scans (
    mission   TEXT NOT NULL,
    url       TEXT NOT NULL,
    streamer  TEXT,
    status    TEXT NOT NULL,          -- found | not_found | error
    method    TEXT,                   -- captions | whisper
    scanned_s REAL,                   -- seconds of the stream searched
    note      TEXT,
    at        TEXT NOT NULL,
    PRIMARY KEY (mission, url)
);
CREATE TABLE IF NOT EXISTS mission_hits (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    mission   TEXT NOT NULL,
    streamer  TEXT NOT NULL,
    lang      TEXT,
    platform  TEXT,
    url       TEXT NOT NULL,
    title     TEXT,
    t_anchor  REAL NOT NULL,          -- stream second where the scene's key line is said
    anchors   TEXT,                   -- which lines matched (JSON)
    method    TEXT,
    used      INTEGER DEFAULT 0,      -- how many comparison videos used it
    at        TEXT NOT NULL,
    UNIQUE (mission, url)
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DB:
    def __init__(self, path: Path | str | None = None):
        path = Path(path) if path else DATA / "gtc.sqlite3"
        if str(path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA busy_timeout = 10000")
        if str(path) != ":memory:":
            self.conn.execute("PRAGMA journal_mode = WAL")  # bot + scanner write at once
        self.conn.executescript(SCHEMA)
        self._migrate()

    # Columns added after the first release — added in place on old databases.
    MIGRATIONS = {
        "clips": {"raw_start": "REAL", "raw_end": "REAL", "transcript_json": "TEXT",
                  "moment_json": "TEXT", "source_id": "INTEGER", "lang": "TEXT",
                  "layout_json": "TEXT", "captions_json": "TEXT", "punch_at": "REAL",
                  "prepared": "INTEGER DEFAULT 0", "checked": "INTEGER DEFAULT 0",
                  "fix_attempts": "INTEGER DEFAULT 0"},
        "sources": {"error": "TEXT", "attempts": "INTEGER DEFAULT 0"},
        "posts": {"attempts": "INTEGER DEFAULT 0", "next_try": "TEXT"},
        "mission_hits": {"t_beat": "REAL", "used_single": "INTEGER DEFAULT 0"},
    }

    def _migrate(self) -> None:
        for table, cols in self.MIGRATIONS.items():
            have = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})")}
            for col, typ in cols.items():
                if col not in have:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        self.conn.commit()

    # ---- clips -------------------------------------------------------
    def add_clip(self, **fields) -> int:
        fields.setdefault("created_at", now())
        fields.setdefault("updated_at", fields["created_at"])
        for k in ("checks_json", "bleeps_json"):
            if k in fields and not isinstance(fields[k], str):
                fields[k] = json.dumps(fields[k])
        cols = ", ".join(fields)
        marks = ", ".join("?" for _ in fields)
        cur = self.conn.execute(
            f"INSERT INTO clips ({cols}) VALUES ({marks})", tuple(fields.values())
        )
        self.conn.commit()
        self.log(cur.lastrowid, "created")
        return cur.lastrowid

    def get_clip(self, clip_id: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()

    def update_clip(self, clip_id: int, **fields) -> None:
        fields["updated_at"] = now()
        for k in ("checks_json", "bleeps_json"):
            if k in fields and not isinstance(fields[k], str):
                fields[k] = json.dumps(fields[k])
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.conn.execute(
            f"UPDATE clips SET {sets} WHERE id = ?", (*fields.values(), clip_id)
        )
        self.conn.commit()

    def clips_with_status(self, *statuses: str) -> list[sqlite3.Row]:
        marks = ", ".join("?" for _ in statuses)
        return self.conn.execute(
            f"SELECT * FROM clips WHERE status IN ({marks}) ORDER BY id", statuses
        ).fetchall()

    def booked(self, now=None) -> list[sqlite3.Row]:
        """Clips holding a future posting slot: 'scheduled', or already uploaded to
        YouTube's own scheduler ('posted' with the slot still ahead) — IG/FB still to go."""
        from datetime import datetime, timezone
        now = now or datetime.now(timezone.utc)
        return [r for r in self.clips_with_status("scheduled", "posted")
                if r["scheduled_at"] and datetime.fromisoformat(r["scheduled_at"]) > now
                or (r["status"] == "scheduled" and not r["scheduled_at"])]

    def status_counts(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT status, COUNT(*) n FROM clips GROUP BY status")
        return {r["status"]: r["n"] for r in rows}

    # ---- posts -------------------------------------------------------
    def queue_posts(self, clip_id: int, platforms: list[str]) -> None:
        self.conn.execute(
            "DELETE FROM posts WHERE clip_id = ? AND status = 'queued'", (clip_id,)
        )
        self.conn.executemany(
            "INSERT OR IGNORE INTO posts (clip_id, platform) VALUES (?, ?)",
            [(clip_id, p) for p in platforms],
        )
        self.conn.commit()

    def clear_queued_posts(self, clip_id: int) -> None:
        self.conn.execute(
            "DELETE FROM posts WHERE clip_id = ? AND status = 'queued'", (clip_id,)
        )
        self.conn.commit()

    def posts_for(self, clip_id: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM posts WHERE clip_id = ? ORDER BY platform", (clip_id,)
        ).fetchall()

    # ---- key/value settings -----------------------------------------
    def get(self, key: str, default: str | None = None) -> str | None:
        row = self.conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO kv (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        self.conn.commit()

    # ---- custom bleep words -----------------------------------------
    def add_word(self, word: str) -> bool:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO custom_words (word) VALUES (?)", (word.lower(),)
        )
        self.conn.commit()
        return cur.rowcount > 0

    def words(self) -> list[str]:
        return [r["word"] for r in self.conn.execute("SELECT word FROM custom_words ORDER BY word")]

    # ---- events ------------------------------------------------------
    def log(self, clip_id: int | None, kind: str, detail: str = "") -> None:
        self.conn.execute(
            "INSERT INTO events (clip_id, kind, detail, at) VALUES (?, ?, ?, ?)",
            (clip_id, kind, detail, now()),
        )
        self.conn.commit()
