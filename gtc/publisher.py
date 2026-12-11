"""Phase 6 — Posting. Approved clips are posted at their scheduled time,
staggered per platform, with retries; results and links go to Telegram.
Also: YouTube copyright/rejection monitor, /claim and /delete."""

from __future__ import annotations

import json
import logging
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import meta, youtube
from .config import settings
from .db import DB, now

log = logging.getLogger("gtc.publisher")

NAMES = {"yt": "YouTube", "ig": "Instagram", "fb": "Facebook"}
MAX_ATTEMPTS = 3


def cfg() -> dict:
    return settings().get("posting", {})


def native_yt() -> bool:
    """YouTube holds the upload as a scheduled video (like Meta Business Suite) instead of the bot waiting."""
    return bool(cfg().get("youtube_native_schedule", True))


# ---------- per-platform texts -----------------------------------------

# search keywords the top GTA 6 Shorts rank for (researched late Nov 2026)
YT_KEYWORDS = ["GTA VI", "Grand Theft Auto 6", "GTA 6 gameplay", "GTA 6 funny moments",
               "GTA 6 shorts", "Rockstar Games", "Vice City"]


def tags_of(caption: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"#\w+", caption or "")))


def yt_title(heading: str, names: list[str]) -> str:
    """'<hook> | <streamer(s)> GTA 6 #Shorts' — the hook grabs, the names and game are what
    fans search for. Names already in the hook aren't repeated; trimmed to YouTube's 100."""
    names = [n for n in names if n and n.lower() not in heading.lower()]
    who = (", ".join(names[:-1]) + " & " + names[-1]) if len(names) > 1 else "".join(names)
    for t in (f"{heading} | {who} GTA 6 #Shorts #GTA6" if who else f"{heading} | GTA 6 #Shorts #GTA6",
              f"{heading} | {who} GTA 6 #Shorts" if who else f"{heading} | GTA 6 #Shorts",
              f"{heading} | GTA 6 #Shorts", f"{heading} #Shorts", heading):
        if len(t) <= 100:
            return t
    return heading[:100]


def texts(clip) -> dict[str, dict]:
    caption = (clip["caption"] or "").strip()
    streamer = clip["streamer"] or "the streamer"
    credit = f"🎥 Credit: {streamer}"
    src = clip["source_url"] or ""
    moment = json.loads(clip["moment_json"] or "{}") if "moment_json" in clip.keys() else {}
    if moment.get("type") == "compare":                 # credit every creator + their stream
        credit = "🎥 Credits: " + ", ".join(x["streamer"] for x in moment["segments"])
        src = " · ".join(x["url"] for x in moment["segments"])
    tags = tags_of(caption) or ["#GTA6"]
    if "#GTA6" not in tags:
        tags.insert(0, "#GTA6")
    names = [x["streamer"] for x in moment["segments"]] if moment.get("type") == "compare" else [streamer]
    title = yt_title((clip["heading"] or "GTA VI moment").strip(), names)
    yt_desc = f"{caption}\n\n{credit}" + (f" — original stream: {src}" if src else "") + "\n\n#GTA6 #Shorts"
    return {
        "yt": {"title": title, "description": yt_desc, "tags": tags + ["Shorts", "GTA 6", streamer] + YT_KEYWORDS},
        "ig": {"caption": f"{caption}\n\n{credit}"},
        "fb": {"description": f"{caption}\n\n{credit}" + (f"\n{src}" if src else "")},
    }


# ---------- due posts ---------------------------------------------------

def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def due(db: DB, at: datetime | None = None) -> list:
    at = at or datetime.now(timezone.utc)
    offsets = cfg().get("platform_offsets_min", {"yt": 0, "ig": 7, "fb": 15})
    rows = db.conn.execute(
        "SELECT p.*, c.scheduled_at FROM posts p JOIN clips c ON c.id = p.clip_id "
        "WHERE c.status = 'scheduled' AND p.status IN ('queued', 'retry') ORDER BY c.scheduled_at, p.id"
    ).fetchall()
    out = []
    for r in rows:
        if not r["scheduled_at"]:
            continue
        when = datetime.fromisoformat(r["scheduled_at"]) + timedelta(minutes=offsets.get(r["platform"], 0))
        if r["platform"] == "yt" and native_yt():
            when = datetime.min.replace(tzinfo=timezone.utc)   # upload now; YouTube publishes at the slot
        if when <= at and (not r["next_try"] or datetime.fromisoformat(r["next_try"]) <= at):
            out.append(r)
    return out


OFFLINE = ("NameResolution", "Failed to resolve", "Max retries exceeded", "ConnectionError",
           "Connection aborted", "Connection reset", "timed out", "Temporary failure in name resolution",
           "Network is unreachable", "nodename nor servname")


def _offline(e: Exception) -> bool:
    """Network outage (no internet), as opposed to the platform rejecting the video."""
    import socket
    return isinstance(e, (ConnectionError, TimeoutError, socket.gaierror)) or any(k in str(e) for k in OFFLINE)


def post_one(db: DB, post, uploaders: dict | None = None) -> dict:
    """Posts one clip to one platform. Returns {"ok", "url"|"error", "note"}."""
    up = uploaders or {}
    clip = db.get_clip(post["clip_id"])
    video = Path(clip["video_path"] or "")
    plat = post["platform"]
    connected = {"yt": youtube.connected, "ig": meta.connected, "fb": meta.connected}[plat]
    if not up.get(plat) and not connected():
        # wait (don't fail) until the account is connected
        return {"ok": False, "error": f"{NAMES[plat]} not connected", "final": False, "waiting": plat}
    t = texts(clip)[plat]
    try:
        if not video.exists():
            raise RuntimeError("rendered video file is missing")
        if plat == "yt":
            kw = {}
            if settings()["video"].get("master_4k", {}).get("enabled"):
                try:   # YouTube gets the 4K master (IG/FB cap at 1080p, so they keep the 1080p file)
                    from .render import make_master_4k
                    video = make_master_4k(video)
                except Exception as e:  # never block a post on the upscale
                    log.warning("4K master failed, uploading 1080p: %s", e)
            slot = datetime.fromisoformat(clip["scheduled_at"]) if clip["scheduled_at"] else None
            if not up.get("yt") and native_yt() and slot and slot > datetime.now(timezone.utc) + timedelta(minutes=5):
                kw["publish_at"] = _iso(slot)
            res = (up.get("yt") or youtube.upload)(video, t["title"], t["description"], t["tags"], **kw)
        elif plat == "ig":
            res = (up.get("ig") or meta.post_instagram)(video, t["caption"])
        else:
            res = (up.get("fb") or meta.post_facebook)(video, t["description"])
    except Exception as e:                      # noqa: BLE001 — every failure is retried / reported
        attempts = (post["attempts"] or 0) + 1
        final = attempts >= MAX_ATTEMPTS
        nxt = _iso(datetime.now(timezone.utc) + timedelta(minutes=10 * attempts))
        if "exceeded the number of videos" in str(e):   # YouTube's daily upload cap: wait it out, don't burn attempts
            attempts, final = post["attempts"] or 0, False
            nxt = _iso(datetime.now(timezone.utc) + timedelta(hours=2))
        elif _offline(e):                               # Mac asleep / Wi-Fi down: not the video's fault
            attempts, final = post["attempts"] or 0, False
            nxt = _iso(datetime.now(timezone.utc) + timedelta(minutes=10))
        db.conn.execute("UPDATE posts SET status=?, error=?, attempts=?, next_try=? WHERE id=?",
                        ("failed" if final else "retry", str(e)[:300], attempts, nxt, post["id"]))
        db.conn.commit()
        db.log(clip["id"], "post_failed", f"{plat}: {e}"[:300])
        return {"ok": False, "error": str(e)[:200], "final": final}
    note = ""
    if plat == "yt" and not up.get("yt") and cfg().get("youtube_thumbnail", True):
        try:
            from . import thumbnail
            youtube.set_thumbnail(res["id"], thumbnail.make(clip))
        except Exception as e:                  # noqa: BLE001 — the video is up; thumbnail is a bonus
            note = f"thumbnail not set: {e}"[:200]
    if plat == "yt" and not up.get("yt") and cfg().get("youtube_playlists", True):
        try:
            add_to_playlists(db, clip, res["id"])
        except Exception as e:                  # noqa: BLE001 — the video is up; playlists are a bonus
            note = (note + " · " if note else "") + f"playlist not set: {e}"[:200]
    if plat == "yt" and res.get("privacy") == "private" and cfg().get("youtube_privacy", "public") == "public":
        note = (note + " · " if note else "") + "YouTube kept it PRIVATE (API project not verified yet — make it public in YouTube Studio)"
    db.conn.execute("UPDATE posts SET status='posted', remote_id=?, url=?, posted_at=?, error=? WHERE id=?",
                    (res["id"], res["url"], now(), note or None, post["id"]))
    db.conn.commit()
    db.log(clip["id"], "posted", f"{plat} {res['url']}")
    return {"ok": True, "url": res["url"], "note": note}


def playlists_for(clip) -> list[tuple[str, str]]:
    """[(title, description)] — one playlist per streamer and one per story mission,
    so a viewer who likes one Short binges the rest (and search finds the playlist)."""
    moment = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    out = []
    if moment.get("type") == "compare":
        mission = moment.get("mission") or ""
        mtitle = ((settings().get("missions") or {}).get(mission) or {}).get("title") or mission.title()
        name = mtitle.split("(")[0].strip() or "Story"
        out.append((f"GTA 6 {name} — Every Streamer's Reaction",
                    f"Every streamer's reaction to the {mtitle} scene in GTA 6, side by side. #GTA6 #GTAVI"))
        names = [x["streamer"] for x in moment.get("segments", [])]
    else:
        names = [clip["streamer"]] if clip["streamer"] else []
    for n in dict.fromkeys(names):
        out.append((f"{n} GTA 6 Funniest Moments",
                    f"The best, funniest and craziest GTA 6 moments from {n}'s streams. 🎥 Credit: {n} #GTA6 #GTAVI"))
    return out


def add_to_playlists(db: DB, clip, video_id: str, service=None) -> list[str]:
    """Adds an uploaded Short to its playlists; playlist ids are remembered in kv."""
    done = []
    for title, desc in playlists_for(clip):
        key = f"yt_playlist:{title.lower()}"
        pid = db.get(key)
        if not pid:
            pid = youtube.ensure_playlist(title, desc, service=service)
            db.set(key, pid)
        youtube.add_to_playlist(pid, video_id, service=service)
        done.append(title)
    return done


def finalize(db: DB, clip_id: int) -> str | None:
    """Marks the clip posted/failed once no posts are pending. Returns a Telegram summary."""
    posts = db.posts_for(clip_id)
    if not posts or any(p["status"] in ("queued", "retry") for p in posts):
        return None
    ok = [p for p in posts if p["status"] == "posted"]
    db.update_clip(clip_id, status="posted" if ok else "failed")
    clip = db.get_clip(clip_id)
    lines = [f"{'✅' if ok else '❌'} Case #{clip_id} — {clip['heading']}"]
    for p in posts:
        if p["status"] == "posted":
            lines.append(f"  {NAMES[p['platform']]}: {p['url']}" + (f"\n    ⚠️ {p['error']}" if p["error"] else ""))
        else:
            lines.append(f"  {NAMES[p['platform']]}: {p['status']} — {p['error'] or ''}")
    return "\n".join(lines)


def run_due(db: DB, uploaders: dict | None = None, at: datetime | None = None) -> list[str]:
    """Posts everything that's due. Returns Telegram messages."""
    messages = []
    touched = set()
    waiting: dict[str, int] = {}
    for post in due(db, at):
        res = post_one(db, post, uploaders)
        if res.get("waiting"):
            waiting[res["waiting"]] = waiting.get(res["waiting"], 0) + 1
            continue
        touched.add(post["clip_id"])
        if not res["ok"] and not res.get("final"):
            log.warning("post %s %s will retry: %s", post["clip_id"], post["platform"], res["error"])
    t = datetime.now(timezone.utc)
    for plat, n in waiting.items():
        last = db.get(f"warned_{plat}")
        if not last or t - datetime.fromisoformat(last) > timedelta(hours=6):
            db.set(f"warned_{plat}", _iso(t))
            login = "youtube-login" if plat == "yt" else "meta-login"
            messages.append(f"⏳ {n} approved post(s) waiting for {NAMES[plat]} — it isn't connected yet "
                            f"(run: python -m gtc {login}). They'll post automatically once it is.")
    for cid in sorted(touched):
        msg = finalize(db, cid)
        if msg:
            messages.append(msg)
    return messages


# ---------- copyright monitor / claims / delete -------------------------

def record_claim(db: DB, clip_id: int, platform: str, note: str = "") -> str:
    clip = db.get_clip(clip_id)
    if not clip:
        raise ValueError(f"Case #{clip_id} not found")
    streamer = clip["streamer"] or "unknown"
    db.log(clip_id, "claim", f"{streamer}: {platform} {note}".strip())
    n = db.conn.execute("SELECT COUNT(*) FROM events WHERE kind='claim' AND detail LIKE ?",
                        (f"{streamer}:%",)).fetchone()[0]
    return streamer, n


def monitor_youtube(db: DB, service=None) -> list[str]:
    if not (service or youtube.connected()):
        return []
    since = _iso(datetime.now(timezone.utc) - timedelta(days=30))
    rows = db.conn.execute("SELECT * FROM posts WHERE platform='yt' AND status='posted' "
                           "AND posted_at >= ? AND remote_id IS NOT NULL", (since,)).fetchall()
    if not rows:
        return []
    states = youtube.status([r["remote_id"] for r in rows], service=service)
    msgs = []
    for r in rows:
        problem = (states.get(r["remote_id"]) or {}).get("problem")
        if not problem:
            continue
        db.conn.execute("UPDATE posts SET status='problem', error=? WHERE id=?", (problem, r["id"]))
        db.conn.commit()
        if any(k in problem for k in ("copyright", "claim", "blocked", "rejected")):
            streamer, n = record_claim(db, r["clip_id"], "yt", problem)
            msgs.append(f"🚨 Case #{r['clip_id']} on YouTube: {problem}\n"
                        f"   {streamer} now has {n} claim(s) — their clips get a higher risk score"
                        + (" and will be dropped." if n >= 2 else "."))
        else:
            msgs.append(f"⚠️ Case #{r['clip_id']} on YouTube: {problem}")
    return msgs


def delete_everywhere(db: DB, clip_id: int, deleters: dict | None = None) -> list[str]:
    d = deleters or {}
    out = []
    for p in db.posts_for(clip_id):
        if p["status"] not in ("posted", "problem") or not p["remote_id"]:
            continue
        try:
            if p["platform"] == "yt":
                (d.get("yt") or youtube.delete)(p["remote_id"])
            elif p["platform"] == "fb":
                (d.get("fb") or meta.delete_facebook)(p["remote_id"])
            else:
                out.append(f"Instagram: Meta's API can't delete posts — delete it in the app: {p['url']}")
                continue
            db.conn.execute("UPDATE posts SET status='deleted' WHERE id=?", (p["id"],))
            db.conn.commit()
            out.append(f"{NAMES[p['platform']]}: deleted")
        except Exception as e:  # noqa: BLE001
            out.append(f"{NAMES[p['platform']]}: delete failed — {str(e)[:120]}")
    db.log(clip_id, "deleted", "; ".join(out))
    return out


# ---------- manual Meta pack (until the Meta API is approved) ----------------

def _is_compare(c) -> bool:
    try:
        return json.loads(c["moment_json"] or "{}").get("type") == "compare"
    except (ValueError, TypeError):
        return False


def meta_booked(db: DB) -> list[dict]:
    """Posts already scheduled by hand in Meta Business Suite (kv `meta_booked`):
    [{"at": ISO time, "platform": "ig"|"fb", "clip": id or null}]. The pack plans around them."""
    try:
        return [b for b in json.loads(db.get("meta_booked") or "[]") if b.get("at")]
    except (ValueError, TypeError):
        return []


def _ig_free_slots(day, taken: list[datetime], now: datetime | None = None) -> list[datetime]:
    """The day's Instagram reel slots (settings posting.ig_times, e.g. morning/noon/evening/night)
    that are still in the future (30 min to schedule) and not within 60 min of a reel already booked."""
    from .review import tz
    now = now or datetime.now(tz())
    slots = []
    for hhmm in cfg().get("ig_times") or []:
        hh, mm = map(int, str(hhmm).split(":"))
        at = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz())
        if at > now + timedelta(minutes=30) and all(abs((at - t).total_seconds()) >= 3600 for t in taken):
            slots.append(at)
    return slots


def ig_slot_times(clips, picks: set[int], booked: list[dict] | None = None,
                  now: datetime | None = None) -> dict[int, datetime]:
    """When each Instagram pick goes out, with `posting.ig_times` set: one reel per slot per day
    (morning / noon / evening / night). The day's picks, in clip order, take the day's free slots in
    the order they are listed in settings (so with fewer clips than slots the later-listed ones stay empty)."""
    from .review import tz
    if not cfg().get("ig_times"):
        return {}
    taken: dict = {}
    for b in booked or []:
        if b.get("platform", "ig") == "ig":
            when = datetime.fromisoformat(b["at"]).astimezone(tz())
            taken.setdefault(when.date(), []).append(when)
    days: dict = {}
    for c in clips:
        if c["id"] in picks:
            days.setdefault(datetime.fromisoformat(c["scheduled_at"]).astimezone(tz()).date(), []).append(c)
    out: dict[int, datetime] = {}
    for day, items in days.items():
        free = _ig_free_slots(day, taken.get(day, []), now)[:len(items)]
        items = sorted(items, key=lambda c: c["scheduled_at"])
        for c, at in zip(items, sorted(free)):
            out[c["id"]] = at
    return out


def ig_picks(clips, max_per_day: int | None = None, min_gap_h: float | None = None,
             booked: list[dict] | None = None, now: datetime | None = None) -> set[int]:
    """Which clips also go to Instagram: at most `max_per_day` per IST day, at least
    `min_gap_h` hours apart, streamer comparisons first, then the strongest hooks.
    Instagram posts already `booked` in Meta count towards the day and the gap, and their clips
    aren't picked again. (Instagram punished 2 reels close together; Facebook didn't, so FB gets everything.)"""
    from .review import tz
    by_slots = bool(cfg().get("ig_times")) and max_per_day is None and min_gap_h is None
    max_per_day = cfg().get("ig_max_per_day", 3) if max_per_day is None else max_per_day
    min_gap_h = cfg().get("ig_min_gap_hours", 4) if min_gap_h is None else min_gap_h
    days: dict = {}
    for c in clips:
        when = datetime.fromisoformat(c["scheduled_at"]).astimezone(tz())
        days.setdefault(when.date(), []).append((when, c))

    def rank(item):
        when, c = item
        m = json.loads(c["moment_json"] or "{}") if c["moment_json"] else {}
        return (not _is_compare(c), -(m.get("hook_score") or 0), -(m.get("spice") or 0), when)

    from .commentary import enabled, has_commentary
    if enabled():   # Instagram flagged plain reposts as duplicated content: only our narrated edits go there
        days = {k: [(w, c) for w, c in v if has_commentary(c)] for k, v in days.items()}
    taken: dict = {}
    done: set = set()
    for b in booked or []:
        if b.get("platform", "ig") == "ig":
            when = datetime.fromisoformat(b["at"]).astimezone(tz())
            taken.setdefault(when.date(), []).append(when)
            done.add(b.get("clip"))
    picks: set[int] = set()
    for day, items in days.items():
        if by_slots:   # one reel per posting slot (settings posting.ig_times): as many picks as free slots
            room = len(_ig_free_slots(day, taken.get(day, []), now))
            ranked = [c for _, c in sorted(items, key=rank) if c["id"] not in done]
            picks.update(c["id"] for c in ranked[:room])
            continue
        chosen: list[datetime] = list(taken.get(day, []))
        for when, c in sorted(items, key=rank):
            if c["id"] in done:
                continue
            if len(chosen) >= max_per_day:
                break
            if all(abs((when - t).total_seconds()) >= min_gap_h * 3600 for t in chosen):
                chosen.append(when)
                picks.add(c["id"])
    return picks


def meta_pack(db: DB, out_dir: Path | None = None, now_dt: datetime | None = None) -> Path:
    """Copies every scheduled, not-yet-posted clip into a folder with its caption and
    times, for scheduling by hand in Meta Business Suite. Every clip goes to Facebook;
    only the `ig_picks` go to Instagram, plus one photo meme and one fully original carousel every other day."""
    import shutil
    from . import DATA
    from .review import tz
    now_dt = now_dt or datetime.now(timezone.utc)
    out = out_dir or DATA / "meta_pack"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    clips = [c for c in sorted(db.booked(), key=lambda c: c["scheduled_at"] or "")
             if c["scheduled_at"] and datetime.fromisoformat(c["scheduled_at"]) > now_dt and c["video_path"]]
    booked = meta_booked(db)
    ig = ig_picks(clips, booked=booked)
    ig_at = ig_slot_times(clips, ig, booked)     # with posting.ig_times: the slot each pick takes
    rows = []
    for c in clips:
        when = datetime.fromisoformat(c["scheduled_at"]).astimezone(tz())
        name = f"{when:%m%d_%H%M}_case{c['id']}"
        shutil.copy2(c["video_path"], out / f"{name}.mp4")
        cap = texts(c)["ig"]["caption"]
        (out / f"{name}.txt").write_text(cap + "\n", encoding="utf-8")
        fb = cfg().get("fb_times", {}).get(f"{when:%H:%M}", f"{when:%H:%M}")
        mine = {b.get("platform", "ig"): datetime.fromisoformat(b["at"]).astimezone(tz())
                for b in booked if b.get("clip") == c["id"]}
        if "fb" in mine:
            fb = f"ALREADY SCHEDULED {mine['fb']:%d %b %H:%M}"
        if "ig" in mine:
            insta = f"Instagram ALREADY SCHEDULED {mine['ig']:%d %b %H:%M} IST"
        elif c["id"] in ig:
            insta = f"Instagram {(ig_at.get(c['id']) or when):%H:%M} IST"   # no Trial reels: Instagram blocks them on flagged accounts
        else:
            insta = "Instagram: skip"
        rows.append(f"## {when:%a %d %b} — Facebook {fb} IST · {insta} — "
                    f"Case #{c['id']} · {c['streamer']}\n"
                    f"Video: {name}.mp4\n\n{cap}\n")
    rows += _photo_rows(clips, ig, out)
    rows += _carousel_rows(db, clips, ig, out)
    rows += _glamour_rows(db, clips, out)
    rows += _couple_rows(db, clips, out)
    (out / "SCHEDULE.md").write_text(
        "# Meta Business Suite — Reels to schedule\n\n"
        "Every clip → Facebook. Instagram only where a time is given ("
        + (f"one reel per slot: {', '.join(map(str, cfg()['ig_times']))}). " if cfg().get("ig_times") else
           f"max {cfg().get('ig_max_per_day', 3)} a day, {cfg().get('ig_min_gap_hours', 4)} h+ apart). ")
        + "Post Instagram reels as normal reels (Trial reels are off while the account is flagged). "
        "🎠 Carousels are 100% our own — check the facts against each folder's sources.txt before posting.\n\n"
        + "\n---\n\n".join(rows),
        encoding="utf-8")
    return out


def photo_picks(clips, ig: set[int]) -> dict:
    """One photo meme post a day (IST): the strongest-hook clip of the day that isn't already an
    Instagram reel, at the first hour 09:00–22:00 that is `ig_min_gap_hours` from that day's reels."""
    from .review import tz
    if not cfg().get("photo_posts", True):
        return {}
    gap = cfg().get("ig_min_gap_hours", 4) * 3600
    days: dict = {}
    for c in clips:
        days.setdefault(datetime.fromisoformat(c["scheduled_at"]).astimezone(tz()).date(), []).append(c)
    picks = {}
    for day, items in days.items():
        def hook(c):
            return json.loads(c["moment_json"] or "{}").get("hook_score") or 0 if c["moment_json"] else 0
        from .commentary import enabled
        if enabled():   # photos are judged for originality too: only ones with our own breakdown line
            items = [c for c in items if c["moment_json"] and json.loads(c["moment_json"]).get("breakdown")]
            if not items:
                continue
        pool = [c for c in items if c["id"] not in ig and not _is_compare(c)] or items
        best = max(pool, key=hook)
        reels = [datetime.fromisoformat(c["scheduled_at"]).astimezone(tz()) for c in items if c["id"] in ig]
        if cfg().get("photo_time"):         # fixed daily time (settings.yaml posting.photo_time)
            hh, mm = map(int, cfg()["photo_time"].split(":"))
            at = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz())
            if at > datetime.now(tz()) + timedelta(minutes=30):
                picks[best["id"]] = at
            continue
        for h in range(9, 23):
            at = datetime(day.year, day.month, day.day, h, tzinfo=tz())
            if all(abs((at - r).total_seconds()) >= gap for r in reels):
                picks[best["id"]] = at
                break
    return picks


def _photo_rows(clips, ig: set[int], out: Path) -> list[str]:
    from .photo import insight_card
    rows = []
    for cid, at in sorted(photo_picks(clips, ig).items(), key=lambda kv: kv[1]):
        c = next(c for c in clips if c["id"] == cid)
        name = f"{at:%m%d_%H%M}_photo_case{cid}"
        kind = "IMAGE post"
        still = None
        if cfg().get("still_posts", True):
            from .carousel import is_fashion_day
            from .stills import post_for_day
            still = post_for_day(DB(), at.date(), fashion=is_fashion_day(at.date()))
        if still is not None:   # tweet card: Rockstar screenshot or gameplay still, never our reels
            shutil.copy(still / "post.jpg", out / f"{name}.jpg")
            cap = (still / "caption.txt").read_text(encoding="utf-8").strip()
            meta = json.loads((still / "meta.json").read_text(encoding="utf-8"))
            src = meta.get("credit", "")
        else:
            try:
                insight_card(c, out / f"{name}.jpg", DB())     # original design, no video frame
            except Exception as e:  # noqa: BLE001
                log.warning("photo post for case %s failed: %s", cid, e)
                continue
            cap = texts(c)["ig"]["caption"]
            kind, src = "INSIGHT post (original image)", f"Case #{cid} · {c['streamer']}"
        (out / f"{name}.txt").write_text(cap + "\n", encoding="utf-8")
        fb = cfg().get("fb_photo_time") or f"{at:%H:%M}"
        rows.append(f"## {at:%a %d %b} — 📸 {kind}, Instagram {at:%H:%M} IST · "
                    f"Facebook {fb} IST — {src}\nPhoto: {name}.jpg\n\n{cap}\n")
    return rows


def carousel_times(clips, ig: set[int], now: datetime | None = None) -> dict:
    """One original carousel every `carousel.every_days` days (IST), in the evening when possible, at least `ig_min_gap_hours`
    from that day's Instagram reels and photo post (falls back to 2 h if the day is full).
    Never a time that has already passed (needs 30 min to schedule it)."""
    from .carousel import enabled, is_carousel_day
    from .review import tz
    if not enabled():
        return {}
    gap = cfg().get("ig_min_gap_hours", 4) * 3600
    busy: dict = {}
    for c in clips:
        when = datetime.fromisoformat(c["scheduled_at"]).astimezone(tz())
        busy.setdefault(when.date(), [])
        if c["id"] in ig:
            busy[when.date()].append(when)
    for at in photo_picks(clips, ig).values():
        busy.setdefault(at.date(), []).append(at)
    busy = {d: t for d, t in busy.items() if is_carousel_day(d)}
    soon = (now or datetime.now(tz())) + timedelta(minutes=30)
    times = {}
    if cfg().get("carousel_time"):          # fixed daily time (settings.yaml posting.carousel_time)
        hh, mm = map(int, cfg()["carousel_time"].split(":"))
        for day in busy:
            at = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz())
            if at > soon:
                times[day] = at
        return times
    for day, taken in busy.items():
        for g in (gap, 2 * 3600):
            for h in (19, 20, 21, 18, 13, 12, 14, 17, 22, 11, 10, 15, 16, 9):
                at = datetime(day.year, day.month, day.day, h, tzinfo=tz())
                if at > soon and all(abs((at - t).total_seconds()) >= g for t in taken):
                    times[day] = at
                    break
            if day in times:
                break
    return times


def _carousel_rows(db: DB, clips, ig: set[int], out: Path) -> list[str]:
    import shutil
    from .carousel import for_day
    rows = []
    for day, at in sorted(carousel_times(clips, ig).items()):
        src = for_day(db, day)
        if not src:
            continue
        name = f"{at:%m%d_%H%M}_carousel"
        dest = out / name
        shutil.copytree(src, dest)
        cap = (src / "caption.txt").read_text(encoding="utf-8").strip()
        slides = sorted(p.name for p in dest.glob("*.jpg"))
        fb = cfg().get("fb_carousel_time") or f"{at:%H:%M}"
        rows.append(f"## {at:%a %d %b} — 🎠 CAROUSEL ({len(slides)} slides), Instagram {at:%H:%M} IST · "
                    f"Facebook {fb} IST — original post\nFolder: {name}/ ({', '.join(slides)}) · "
                    f"facts: {name}/sources.txt\n\n{cap}\n")
    return rows


def glamour_times(clips, now: datetime | None = None) -> dict:
    """A "women of Leonida" glamour post on every day without a carousel, in the carousel's slot."""
    from .carousel import is_carousel_day
    from .review import tz
    if not cfg().get("glamour_posts", True):
        return {}
    hh, mm = map(int, (cfg().get("carousel_time") or "21:30").split(":"))
    soon = (now or datetime.now(tz())) + timedelta(minutes=30)
    days = {datetime.fromisoformat(c["scheduled_at"]).astimezone(tz()).date() for c in clips}
    times = {}
    for day in sorted(days):
        at = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz())
        if not is_carousel_day(day) and at > soon:
            times[day] = at
    return times


def _glamour_rows(db: DB, clips, out: Path) -> list[str]:
    import shutil
    from .stills import glamour_post_for_day
    rows = []
    for day, at in glamour_times(clips).items():
        src = glamour_post_for_day(db, day)
        if not src:
            continue
        name = f"{at:%m%d_%H%M}_glamour"
        shutil.copy(src / "post.jpg", out / f"{name}.jpg")
        cap = (src / "caption.txt").read_text(encoding="utf-8").strip()
        (out / f"{name}.txt").write_text(cap + "\n", encoding="utf-8")
        fb = cfg().get("fb_carousel_time") or f"{at:%H:%M}"
        rows.append(f"## {at:%a %d %b} — 💅 GLAMOUR post, Instagram {at:%H:%M} IST · Facebook {fb} IST — "
                    f"Screenshot: Rockstar Games\nPhoto: {name}.jpg\n\n{cap}\n")
    return rows


def couple_times(clips, now: datetime | None = None) -> dict:
    """A Jason & Lucia couple meme on every carousel day (glamour has the other days), at couple_time."""
    from .carousel import is_carousel_day
    from .review import tz
    if not cfg().get("couple_posts", True):
        return {}
    hh, mm = map(int, (cfg().get("couple_time") or "17:00").split(":"))
    soon = (now or datetime.now(tz())) + timedelta(minutes=30)
    days = {datetime.fromisoformat(c["scheduled_at"]).astimezone(tz()).date() for c in clips}
    times = {}
    for day in sorted(days):
        at = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz())
        if is_carousel_day(day) and at > soon:
            times[day] = at
    return times


def _couple_rows(db: DB, clips, out: Path) -> list[str]:
    import shutil
    from .stills import couple_post_for_day
    rows = []
    for day, at in couple_times(clips).items():
        src = couple_post_for_day(db, day)
        if not src:
            continue
        name = f"{at:%m%d_%H%M}_couple"
        shutil.copy(src / "post.jpg", out / f"{name}.jpg")
        cap = (src / "caption.txt").read_text(encoding="utf-8").strip()
        (out / f"{name}.txt").write_text(cap + "\n", encoding="utf-8")
        fb = cfg().get("fb_couple_time") or f"{at:%H:%M}"
        rows.append(f"## {at:%a %d %b} — 💑 JASON & LUCIA meme, Instagram {at:%H:%M} IST · Facebook {fb} IST — "
                    f"Screenshot: Rockstar Games\nPhoto: {name}.jpg\n\n{cap}\n")
    return rows
