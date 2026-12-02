"""View tracker: records each YouTube Short's views 1 h / 6 h / 24 h / 72 h after it goes
public, so posting slots, audiences and streamers can be compared fairly (same age)."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import youtube
from .config import settings
from .db import DB

CHECKPOINTS = [1, 6, 24, 72]      # hours after going public
LATE = 1.5                        # a snapshot taken later than 1.5× its checkpoint doesn't count

SCHEMA = """
CREATE TABLE IF NOT EXISTS yt_views (
    video_id  TEXT NOT NULL,
    clip_id   INTEGER,
    hours     INTEGER NOT NULL,   -- checkpoint
    age_h     REAL NOT NULL,      -- actual age when taken
    views     INTEGER, likes INTEGER, comments INTEGER,
    taken_at  TEXT NOT NULL,
    PRIMARY KEY (video_id, hours)
);
"""


def _ensure(db: DB) -> None:
    db.conn.executescript(SCHEMA)


def _tz():
    return ZoneInfo(settings()["schedule"]["timezone"])


def snapshot(db: DB, service=None, now: datetime | None = None) -> int:
    """Takes the snapshots that are due. Cheap: 1 API unit per 50 videos."""
    _ensure(db)
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(hours=max(CHECKPOINTS) * LATE + 24)).isoformat()
    rows = db.conn.execute(
        "SELECT p.remote_id, p.clip_id FROM posts p JOIN clips c ON c.id = p.clip_id "
        "WHERE p.platform='yt' AND p.status='posted' AND p.remote_id IS NOT NULL "
        "AND COALESCE(c.scheduled_at, p.posted_at) >= ?", (since,)).fetchall()
    have = {(r[0], r[1]) for r in db.conn.execute("SELECT video_id, hours FROM yt_views")}
    todo = {r["remote_id"]: r["clip_id"] for r in rows
            if any((r["remote_id"], h) not in have for h in CHECKPOINTS)}
    if not todo:
        return 0
    yt = service or youtube._service()
    ids, n = list(todo), 0
    for i in range(0, len(ids), 50):
        resp = yt.videos().list(part="statistics,status,snippet", id=",".join(ids[i:i + 50])).execute()
        for it in resp.get("items", []):
            if it.get("status", {}).get("privacyStatus") != "public":
                continue            # still waiting for its publish time
            pub = datetime.fromisoformat(it["snippet"]["publishedAt"].replace("Z", "+00:00"))
            age = (now - pub).total_seconds() / 3600
            st = it.get("statistics", {})
            for h in CHECKPOINTS:
                if (it["id"], h) in have or age < h:
                    continue
                db.conn.execute(
                    "INSERT OR IGNORE INTO yt_views VALUES (?,?,?,?,?,?,?,?)",
                    (it["id"], todo[it["id"]], h, round(age, 2), int(st.get("viewCount", 0)),
                     int(st.get("likeCount", 0)), int(st.get("commentCount", 0)), now.isoformat()))
                n += 1
    db.conn.commit()
    return n


def table(db: DB, hours: int = 24) -> list[dict]:
    """One row per Short with a fair (on-time) snapshot at `hours`."""
    _ensure(db)
    from .review import audience_of
    out = []
    for r in db.conn.execute(
            "SELECT v.video_id, v.views, v.likes, v.comments, c.* FROM yt_views v "
            "JOIN clips c ON c.id = v.clip_id WHERE v.hours = ? AND v.age_h <= ?",
            (hours, hours * LATE)).fetchall():
        m = json.loads(r["moment_json"] or "{}") if r["moment_json"] else {}
        slot = (datetime.fromisoformat(r["scheduled_at"]).astimezone(_tz()).strftime("%H:%M")
                if r["scheduled_at"] else "?")
        out.append({"clip": r["id"], "views": r["views"], "slot": slot, "aud": audience_of(r),
                    "streamer": r["streamer"] or "?", "kind": "compare" if m.get("type") == "compare" else "single"})
    return out


def _group(rows: list[dict], key: str) -> list[tuple[str, int, float]]:
    g = defaultdict(list)
    for r in rows:
        g[r[key]].append(r["views"])
    return sorted(((k, len(v), sum(v) / len(v)) for k, v in g.items()), key=lambda x: -x[2])


def report(db: DB) -> str:
    """/views — average views per slot / audience / streamer at the same age."""
    lines = ["📈 YouTube views at the same age (fair comparison)"]
    for h in (24, 6):
        rows = table(db, h)
        if not rows:
            continue
        lines.append(f"\n⏱ {h} h after going public — {len(rows)} Shorts")
        for title, key, top in (("🕒 Slot (IST)", "slot", 8), ("🌍 Audience", "aud", 2),
                                ("🎬 Type", "kind", 2), ("👤 Streamer", "streamer", 6)):
            lines.append(title)
            lines += [f"   {k}: {avg:.0f} views (n={n})" for k, n, avg in _group(rows, key)[:top]]
        break                       # show the longest checkpoint with data
    if len(lines) == 1:
        lines.append("No snapshots yet — each Short is measured 1 h, 6 h, 24 h and 72 h after it goes public.")
    return "\n".join(lines)
