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
    # streamer clips only: the planned layout videos (format "layout") don't use the finder's daily cap
    return db.conn.execute(
        "SELECT COUNT(*) FROM events e LEFT JOIN clips c ON c.id = e.clip_id "
        "WHERE e.kind = 'created' AND e.at >= ? AND COALESCE(c.format, '') != 'layout'", (today,)
    ).fetchone()[0]


def recent_moments(db: DB, n: int = 60) -> list[str]:
    """Headings (+ why) of the last n kept clips, so the ranker never makes the same joke twice."""
    rows = db.conn.execute(
        "SELECT heading, moment_json FROM clips WHERE status NOT IN ('rejected','dropped') "
        "AND heading IS NOT NULL ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    out = []
    for r in rows:
        why = ""
        try:
            why = (json.loads(r["moment_json"] or "{}") or {}).get("why") or ""
        except (ValueError, TypeError):
            pass
        out.append(f"{r['heading']}" + (f" — {why}" if why else ""))
    return out


def is_repeat(heading: str, recent: list[str], ratio: float = 0.72) -> bool:
    """Same joke as a recent clip: near-identical heading (case/emoji-insensitive)."""
    import difflib
    import re
    norm = lambda t: re.sub(r"[^a-z0-9 ]", "", t.split(" — ")[0].lower()).strip()
    h = norm(heading)
    return bool(h) and any(difflib.SequenceMatcher(None, h, norm(r)).ratio() >= ratio for r in recent)


def next_source(db: DB):
    from datetime import timedelta
    wait = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(timespec="seconds")
    return db.conn.execute(
        "SELECT * FROM sources WHERE status = 'new' AND COALESCE(attempts, 0) < 3 "
        "AND NOT (COALESCE(error,'') LIKE 'not ready:%' AND COALESCE(updated_at,'') > ?) "
        "ORDER BY priority DESC, first_seen DESC LIMIT 1", (wait,)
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



# ---------- topic moments: easter eggs & beginner money tips --------------

TOPIC_WORDS = {
    "easter egg": ["easter egg", "easter eggs", "reference", "secret", "hidden", "did you see that",
                   "look at this", "they put", "rockstar put", "callback"],
    "money tip": ["money", "cash", "dollars", "rich", "make money", "free money", "money glitch",
                  "pro tip", "tip", "trick", "how to get", "best way", "beginner",
                  "paisa", "paise", "पैसा", "पैसे"],
    "car find": ["found a", "inside the container", "free car", "free supercar", "no tracker",
                 "where to find", "spawn", "supercar", "bugatti", "lambo", "mclaren"],
}


def topic_hits(words: list[tuple[float, str]], segs: list[list[float]], max_hits: int = 6,
               gap: float = 90) -> list[tuple[float, str]]:
    """[(second, topic)] where the stream talks about an easter egg or a money tip."""
    text = [(t, w.lower()) for t, w in words]
    hits = []
    for i, (t, _) in enumerate(text):
        if not any(a <= t <= b for a, b in segs):
            continue
        window = " ".join(w for _, w in text[i:i + 6])
        for topic, keys in TOPIC_WORDS.items():
            if any(window.startswith(k) or f" {k}" in f" {window[:len(k) + 20]}" for k in keys):
                if not hits or t - hits[-1][0] > gap:
                    hits.append((t, topic))
                break
    # strongest signals first: explicit "easter egg" / "money" before generic words
    hits.sort(key=lambda h: 0 if h[1] == "easter egg" else 1)
    return hits[:max_hits]


def topic_windows(row, segs: list[list[float]]) -> list[tuple[float, str]]:
    """Free (no GPU) — YouTube auto-captions searched for topic words."""
    if row["platform"] != "youtube":
        return []
    try:
        from .mission import caption_words
        words = caption_words(row["url"], row["lang"] or "en")
    except Exception as e:                      # noqa: BLE001 — topics are a bonus
        log.info("topic captions failed: %s", e)
        return []
    return topic_hits(words or [], segs)

# ---------- candidate building ----------------------------------------

def vod_candidates(row, cfg) -> list[dict]:
    segs = trim_segments(json.loads(row["segments_json"] or "[]"), cfg["max_vod_hours"])
    if not segs:
        raise SkipSource("no GTA VI part to scan")
    chat_path = None
    if row["platform"] == "youtube":
        chat_path = download.download_chat(row["url"], f"src{row['id']}")
    windows = []   # (abs_start, abs_end, score, audio_path, rel_start)
    spikes = []    # (abs_peak, seg_start, seg_end, audio_path, score) where chat exploded
    for k, (a, b) in enumerate(segs):
        audio = download.download_audio(row["url"], a, b, f"src{row['id']}_{k}")
        loud = signals.loudness_per_second(audio.path)
        chat = signals.chat_rate_per_second(chat_path, len(loud), offset=a) if chat_path else None
        curve = signals.hype_curve(loud, chat)
        for s, e, score in signals.pick_windows(curve, cfg["candidates_per_source"],
                                                 min_count=cfg.get("min_candidates", 6)):
            windows.append((a + s, a + e, score, audio.path, s))
        for p in signals.chat_peaks(chat):
            spikes.append((a + p, a, b, audio.path, float(curve[p]) if p < len(curve) else 0.0))
    windows.sort(key=lambda w: w[2], reverse=True)
    windows = [w + ("",) for w in windows[: cfg["candidates_per_source"]]]
    # chat explosions: the cause is in the 5–30 s BEFORE chat goes crazy, so make sure a
    # window covers that lead-up plus the reaction after it
    for P, a, b, path, score in spikes:
        if any(w[0] <= P - 25 and P + 5 <= w[1] for w in windows):
            continue
        s0, e0 = max(a, P - 45), min(b, P + 15)
        if e0 - s0 >= 20:
            windows.append((s0, e0, score, path, s0 - a, "chat spike"))
    # extra windows where the streamer finds an easter egg or explains a money tip
    paths = {k: download.download_audio(row["url"], a, b, f"src{row['id']}_{k}").path
             for k, (a, b) in enumerate(segs)}
    for t, topic in topic_windows(row, segs):
        if any(w[0] - 10 <= t <= w[1] for w in windows):
            continue
        k = next(k for k, (a, b) in enumerate(segs) if a <= t <= b)
        a, b = segs[k]
        s0, e0 = max(a, t - 15), min(b, t + 35)
        if e0 - s0 >= 20:
            windows.append((s0, e0, 0.0, paths[k], s0 - a, topic))
    cands = []
    for i, (abs_s, abs_e, score, path, rel, topic) in enumerate(windows):
        tr = transcribe.transcribe(path, start=rel, end=rel + (abs_e - abs_s))
        peak = next((P - abs_s for P, *_ in spikes if abs_s <= P <= abs_e), None)
        cands.append({"id": i, "abs_start": abs_s, "length": abs_e - abs_s, "hype": score,
                      "chat_peak": None if peak is None else round(peak),
                      "topic": topic, "language": tr["language"], "words": tr["words"],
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
        recent = recent_moments(db)
        src = dict(row)
        src["already_made"] = recent
        moments = rank_fn(src, cands, mode)
        by_id = {c["id"]: c for c in cands}
        log.info("ranker scores: %s", [(m["candidate"], m["hook_score"], m["heading"]) for m in moments])
        keep = []
        # viewer-made clips are already crowd-validated → 1 point lower bar
        base = cfg.get("min_hook_score_hi", cfg["min_hook_score"]) if row["lang"] == "hi" else cfg["min_hook_score"]
        bar = base - (1 if row["kind"] == "clip" else 0)

        def fit(m, need):
            """(m, c, s, e) if moment m clears `need` and makes a usable window, else None."""
            c = by_id.get(m["candidate"])
            if not c or m["hook_score"] < need:
                return None
            if is_repeat(m["heading"], recent + [k[0]["heading"] for k in keep]):
                log.info("skip repeat: %s", m["heading"])
                return None
            s = max(0.0, min(float(m["start"]), c["length"]))
            e = max(s, min(float(m["end"]), c["length"] + 2))
            if e - s < cfg["min_seconds"]:
                # too short: grow forward, then back into the lead-up if the window ends
                e = min(c["length"] + 2, s + cfg["min_seconds"])
                s = max(0.0, min(s, e - cfg["min_seconds"]))
            e = min(e, s + cfg["max_seconds"])
            if e - s < min(15, cfg["min_seconds"] - 2):   # short viewer-made clips still count
                return None
            return (m, c, s, e)

        for m in moments:
            c = by_id.get(m["candidate"])
            # plain reactions are closest to a repost (Meta "unoriginal content"): they need 1 point
            # more, except non-English streams, where our translated captions are the added value
            extra = 1 if c and m.get("style") == "reaction" and (c.get("language") or row["lang"]) == "en" else 0
            k = fit(m, bar + extra)
            if k:
                keep.append(k)
        # user, 10 Dec: if nothing reaches the bar (8), take the single best moment at the fallback (7)
        floor = cfg.get("min_hook_score_fallback")
        if not keep and floor is not None and floor < bar:
            for m in sorted(moments, key=lambda m: -m["hook_score"]):
                k = fit(m, floor)
                if k:
                    log.info("no moment reached %s: using the best %s-scorer: %s", bar, m["hook_score"], m["heading"])
                    keep.append(k)
                    break
        keep = keep[: cfg["clips_per_source"]]

        # download every kept moment first: if YouTube isn't ready yet, no half-made set of clips
        room = max(0, cfg["max_clips_per_day"] - clips_today(db))
        if len(keep) > room:
            log.info("daily clip cap reached")
            keep = keep[:room]
        segs = [clip_seg or download.download_section(row["url"], c["abs_start"] + s, c["abs_start"] + e,
                                                      f"src{row['id']}_m{i}")
                for i, (m, c, s, e) in enumerate(keep)]

        new_ids = []
        for i, (m, c, s, e) in enumerate(keep):
            abs_s, abs_e = c["abs_start"] + s, c["abs_start"] + e
            seg = segs[i]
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
    except download.DownloadIncomplete as e:
        # not the source's fault: retry in a few hours without using up an attempt
        log.info("source %s not ready: %s", row["id"], e)
        db.conn.execute("UPDATE sources SET status='new', error=?, attempts=MAX(0, COALESCE(attempts,1)-1), "
                        "updated_at=? WHERE id=?", (str(e)[:300], now(), row["id"]))
        db.conn.commit()
        return []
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
