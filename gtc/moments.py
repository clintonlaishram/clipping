"""Phase 3 — Moment finder.

source (stream / clip) → hype scan (audio loudness + chat rate) → top candidate
windows → Whisper transcripts → Claude picks the best moments and writes the
heading/caption/spice → video segment downloaded → clip queued for render +
Telegram review.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np

from . import DATA, download, ranker, signals, transcribe
from .config import settings
from .db import DB, now
from .sources import find_streamer, permission

log = logging.getLogger("gtc.moments")


class SkipSource(RuntimeError):
    """Source can't be processed (yet); recorded and skipped."""


# ---------- helpers ----------------------------------------------------

def clips_today(db: DB) -> int:
    today = datetime.now(timezone.utc).date().isoformat()
    return db.conn.execute(
        "SELECT COUNT(*) FROM events WHERE kind = 'created' AND at >= ?", (today,)
    ).fetchone()[0]


def next_source(db: DB):
    return db.conn.execute(
        "SELECT * FROM sources WHERE status = 'new' AND COALESCE(attempts, 0) < 3 "
        "ORDER BY priority DESC, first_seen DESC LIMIT 1"
    ).fetchone()


def trim_segments(segs: list[list[float]], max_hours: float) -> list[list[float]]:
    out, left = [], max_hours * 3600
    for a, b in segs:
        if left <= 0:
            break
        b = min(b, a + left)
        if b - a >= 30:
            out.append([a, b])
            left -= b - a
    return out


def timestamped_url(row, t: float) -> str:
    t = int(t)
    if row["platform"] == "youtube":
        return f"{row['url']}&t={t}s"
    if row["kind"] == "vod":
        return f"{row['url']}?t={t // 3600}h{t % 3600 // 60}m{t % 60}s"
    return row["url"]


def risk_for(perm: str, flags: list[str]) -> str:
    level = {"campaign": 0, "allowed": 0, "unknown": 1}.get(perm, 2)
    level += sum(1 for f in flags if f in ("music", "sensitive", "bystander", "misleading_risk"))
    return ["low", "medium", "high"][min(level, 2)]


def words_between(words: list[dict], start: float, end: float) -> list[dict]:
    return [{"w": w["w"], "s": round(w["s"] - start, 2), "e": round(w["e"] - start, 2)}
            for w in words if w["s"] >= start - 0.05 and w["e"] <= end + 0.3]


# ---------- candidate building ----------------------------------------

def vod_candidates(row, cfg) -> list[dict]:
    segs = trim_segments(json.loads(row["segments_json"] or "[]"), cfg["max_vod_hours"])
    if not segs:
        raise SkipSource("no GTA VI part to scan")
    chat_path = None
    if row["platform"] == "youtube":
        chat_path = download.download_chat(row["url"], f"src{row['id']}")
    windows = []   # (abs_start, abs_end, score, audio_path, rel_start)
    for k, (a, b) in enumerate(segs):
        audio = download.download_audio(row["url"], a, b, f"src{row['id']}_{k}")
        loud = signals.loudness_per_second(audio.path)
        chat = signals.chat_rate_per_second(chat_path, len(loud), offset=a) if chat_path else None
        curve = signals.hype_curve(loud, chat)
        for s, e, score in signals.pick_windows(curve, cfg["candidates_per_source"],
                                                 min_count=cfg.get("min_candidates", 6)):
            windows.append((a + s, a + e, score, audio.path, s))
    windows.sort(key=lambda w: w[2], reverse=True)
    cands = []
    for i, (abs_s, abs_e, score, path, rel) in enumerate(windows[: cfg["candidates_per_source"]]):
        tr = transcribe.transcribe(path, start=rel, end=rel + (abs_e - abs_s))
        cands.append({"id": i, "abs_start": abs_s, "length": abs_e - abs_s, "hype": score,
                      "language": tr["language"], "words": tr["words"],
                      "lines": transcribe.timed_lines(tr["words"])})
    return cands


def clip_candidates(row) -> tuple[list[dict], download.Segment]:
    seg = download.download_clip(row["url"], f"src{row['id']}")
    loud = signals.loudness_per_second(seg.path)
    tr = transcribe.transcribe(seg.path)
    hype = round(float(np.max(signals.hype_curve(loud))) if len(loud) else 0.0, 2)
    return [{"id": 0, "abs_start": 0.0, "length": float(len(loud)), "hype": hype,
             "language": tr["language"], "words": tr["words"],
             "lines": transcribe.timed_lines(tr["words"])}], seg


# ---------- main -------------------------------------------------------

def process_source(db: DB, row, rank_fn: Callable = ranker.rank) -> list[int]:
    """Processes one source end-to-end. Returns the new clip ids (Case #s)."""
    cfg = settings()["moments"]
    streamer = find_streamer(row["streamer"]) or {"name": row["streamer"], "permission": "unknown"}
    perm = permission(db, streamer)
    db.conn.execute("UPDATE sources SET status='picked', attempts=COALESCE(attempts,0)+1, "
                    "updated_at=? WHERE id=?", (now(), row["id"]))
    db.conn.commit()
    try:
        clip_seg = None
        if row["kind"] == "clip":
            cands, clip_seg = clip_candidates(row)
        elif row["kind"] == "vod":
            cands = vod_candidates(row, cfg)
        else:
            raise SkipSource("still live")
        cands = [c for c in cands if c["words"]]
        if not cands:
            raise SkipSource("no hype moments with speech")

        mode = db.get("mode", "normal")
        moments = rank_fn(dict(row), cands, mode)
        by_id = {c["id"]: c for c in cands}
        log.info("ranker scores: %s", [(m["candidate"], m["hook_score"], m["heading"]) for m in moments])
        keep = []
        # viewer-made clips are already crowd-validated → 1 point lower bar
        bar = cfg["min_hook_score"] - (1 if row["kind"] == "clip" else 0)
        for m in moments:
            c = by_id.get(m["candidate"])
            if not c or m["hook_score"] < bar:
                continue
            s = max(0.0, min(float(m["start"]), c["length"]))
            e = max(s, min(float(m["end"]), c["length"] + 2))
            if e - s < cfg["min_seconds"]:
                # too short: grow forward, then back into the lead-up if the window ends
                e = min(c["length"] + 2, s + cfg["min_seconds"])
                s = max(0.0, min(s, e - cfg["min_seconds"]))
            e = min(e, s + cfg["max_seconds"])
            if e - s < cfg["min_seconds"] - 2:
                continue
            keep.append((m, c, s, e))
        keep = keep[: cfg["clips_per_source"]]

        new_ids = []
        for i, (m, c, s, e) in enumerate(keep):
            if clips_today(db) >= cfg["max_clips_per_day"]:
                log.info("daily clip cap reached")
                break
            abs_s, abs_e = c["abs_start"] + s, c["abs_start"] + e
            if clip_seg:
                seg = clip_seg
            else:
                seg = download.download_section(row["url"], abs_s, abs_e, f"src{row['id']}_m{i}")
            tags = " ".join(h if h.startswith("#") else f"#{h}" for h in m["hashtags"])
            lang = c.get("language") or row["lang"]
            cid = db.add_clip(
                status="rerender", source_id=row["id"], streamer=row["streamer"], lang=lang,
                source_url=timestamped_url(row, abs_s), source_start=abs_s, source_end=abs_e,
                raw_path=str(seg.path), raw_start=abs_s - seg.offset, raw_end=abs_e - seg.offset,
                heading=m["heading"], caption=f"{m['caption']}\n\n{tags}",
                spice=max(1, min(6, int(m["spice"]))),
                format="world_heist" if lang and lang != "en" else "single",
                risk_level=risk_for(perm, m["risk_flags"]),
                transcript_json=json.dumps(words_between(c["words"], s, e)),
                moment_json=json.dumps(m),
                checks_json={
                    "content": {"ok": True, "note": f"AI pick · hook {m['hook_score']}/10 — {m['why']}"[:160]},
                    "quality": {"ok": True, "note": f"{e - s:.0f}s · full checks in Phase 5"},
                    "risk": {"ok": True, "note": f"permission: {perm}"
                             + (f" · flags: {', '.join(m['risk_flags'])}" if m["risk_flags"] else "")},
                },
            )
            new_ids.append(cid)
        db.conn.execute("UPDATE sources SET status='done', error=NULL, updated_at=? WHERE id=?",
                        (now(), row["id"]))
        db.conn.commit()
        db.log(None, "processed", f"source {row['id']}: {len(cands)} candidates → {len(new_ids)} clips")
        return new_ids
    except SkipSource as e:
        db.conn.execute("UPDATE sources SET status='skipped', skip_reason=?, updated_at=? WHERE id=?",
                        (str(e), now(), row["id"]))
        db.conn.commit()
        return []
    except Exception as e:
        # back to the queue; gives up after 3 attempts (see next_source)
        db.conn.execute("UPDATE sources SET status='new', error=?, updated_at=? WHERE id=?",
                        (str(e)[:300], now(), row["id"]))
        db.conn.commit()
        raise
    finally:
        for p in (DATA / "audio").glob(f"src{row['id']}_*"):
            p.unlink(missing_ok=True)


def process_next(db: DB, rank_fn: Callable = ranker.rank) -> tuple[object, list[int]] | None:
    if clips_today(db) >= settings()["moments"]["max_clips_per_day"]:
        return None
    row = next_source(db)
    if not row:
        return None
    return row, process_source(db, row, rank_fn)
