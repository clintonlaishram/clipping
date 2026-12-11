"""Phase 7 — mission focus: one story mission (e.g. Mandy) across many creators.

1. find  — for each watched creator, search their oldest GTA VI streams for the
           mission's dialogue lines (YouTube auto-captions when the stream is in
           English, otherwise a Whisper pass over the audio, 15 min at a time,
           stopping as soon as the scene is found).
2. build — "🎭 Same Moment": N creators' reactions to the same beat (Mandy's
           bikini door reveal), ~12 s each, back to back, each tagged with the
           creator's name. Up to `daily` per day, never the same creator trio twice.
           The clip then goes through the normal render → QA → Telegram review.
"""

from __future__ import annotations

import difflib
import itertools
import json
import logging
import random
import re
import subprocess
import tempfile
from datetime import datetime, time
from pathlib import Path

import numpy as np

from . import DATA, captions, download, layout, sources, transcribe, ytdlp
from .config import settings
from .db import DB, now

log = logging.getLogger("gtc.mission")

FLAGS = {"hi": "🇮🇳", "pt": "🇧🇷", "es": "🇪🇸", "id": "🇮🇩", "de": "🇩🇪", "fr": "🇫🇷", "tr": "🇹🇷"}
STOP = {"the", "for", "here", "just", "again", "that", "this", "what", "from", "little", "until",
        "going", "you", "get", "come", "see", "keep", "take", "care", "first", "not", "i'm", "he",
        "his", "to", "me", "so", "i", "a", "of", "can", "learn", "silly", "getting", "your", "and"}
CHUNK = 900          # seconds of audio per Whisper pass
CLUSTER = 300        # anchor lines must fall within 5 minutes of each other


class MissionError(RuntimeError):
    pass


def cfg(mission: str = "mandy") -> dict:
    return settings().get("missions", {}).get(mission, {})


def active() -> list[str]:
    return [k for k, v in settings().get("missions", {}).items() if v.get("enabled")]


# ---------- 1. finding the scene ------------------------------------------

SPOKEN = {"gonna": "going to", "wanna": "want to", "gotta": "got to", "cuz": "because", "'cause": "because"}


def norm(text: str) -> list[str]:
    words = re.sub(r"[^a-z0-9' ]+", " ", (text or "").lower().replace("’", "'")).split()
    return " ".join(SPOKEN.get(w, w) for w in words).split()


def _tokens(words: list[tuple[float, str]]):
    toks = [(t, w) for t, raw in words for w in norm(raw)]
    at_word: dict[str, list[int]] = {}
    for i, (_, w) in enumerate(toks):
        at_word.setdefault(w, []).append(i)
    return toks, at_word


def line_times(toks, at_word, line: str) -> list[float]:
    """Stream seconds where `line` is said (fuzzy; one per 20 s)."""
    a = norm(line)
    n, target = len(a), " ".join(a)
    rare = [w for w in a if len(w) >= 4 and w not in STOP] or a
    starts = {s for w in rare for i in at_word.get(w, []) for s in range(max(0, i - n + 1), i + 1)}
    best: dict[int, tuple[float, float]] = {}
    for s in sorted(starts):
        window = " ".join(w for _, w in toks[s:s + n])
        r = difflib.SequenceMatcher(None, window, target).ratio()
        if r >= 0.78:
            t = toks[s][0]
            key = int(t // 20)
            if key not in best or r > best[key][1]:
                best[key] = (t, r)
    return sorted(t for t, _ in best.values())


def find_scene(words: list[tuple[float, str]], c: dict) -> dict | None:
    """words: [(stream_second, text)]. Returns {"t", "beat", "anchors"} when ≥2
    different anchor lines are said within 5 minutes; t = the door line (or a bit
    before the earliest line found); beat = the compared line, if heard."""
    toks, at_word = _tokens(words)
    if not toks:
        return None
    matches = sorted((t, anchor) for anchor in c["anchors"] for t in line_times(toks, at_word, anchor))
    top = None
    for i, (t0, _) in enumerate(matches):
        group = [(t, a) for t, a in matches[i:] if t - t0 <= CLUSTER]
        distinct = {a for _, a in group}
        if len(distinct) >= 2 and (top is None or len(distinct) > len(top[1])):
            top = (group, distinct)
    if not top:
        return None
    group, distinct = top
    door = [t for t, a in group if a == c.get("door")]
    t = door[0] if door else max(0.0, group[0][0] - 4)
    beat = beat_time(toks, at_word, c, t) if c.get("beat") else None
    return {"t": round(t, 2), "beat": round(beat, 2) if beat else None, "anchors": sorted(distinct)}


def beat_time(toks, at_word, c: dict, after: float) -> float | None:
    """The compared line, within 10 min after the scene starts — or worked out from
    a nearby line (beat_alts) when the streamer talked over it."""
    near = lambda ts: [x for x in ts if after <= x <= after + 600]          # noqa: E731
    hits = near(line_times(toks, at_word, c["beat"]))
    if hits:
        return hits[0]
    for line, before in c.get("beat_alts", []):
        hits = near(line_times(toks, at_word, line))
        if hits:
            return hits[0] + float(before)
    return None


def locate_beat(db: DB, h, c: dict, tr=None) -> float | None:
    """The compared line wasn't in the captions: transcribe a few minutes after the
    door line (the sink part comes ~1–6 min later) and find it."""
    if h["t_beat"]:
        return h["t_beat"]
    tr = tr or transcribe.transcribe
    a, b = h["t_anchor"] + 20, h["t_anchor"] + 480
    seg = download.download_audio(h["url"], a, b, f"beat-{h['id']}_{int(a)}")
    try:
        r = tr(seg.path, language="en")
    finally:
        seg.path.unlink(missing_ok=True)
        for f in (DATA / "audio").glob(f"beat-{h['id']}_full.*"):
            f.unlink(missing_ok=True)
    toks, at_word = _tokens([(a + w["s"], w["w"]) for w in r["words"]])
    t = beat_time(toks, at_word, c, a)
    if t is None:
        return None
    db.conn.execute("UPDATE mission_hits SET t_beat=? WHERE id=?", (t, h["id"]))
    db.conn.commit()
    return t


def caption_words(url: str, lang: str = "en") -> list[tuple[float, str]] | None:
    """YouTube auto-captions as [(second, text)] — free and fast for long streams."""
    with tempfile.TemporaryDirectory() as tmp:
        for sl in (f"{lang}-orig", lang):
            try:
                ytdlp.run(url, "--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", sl,
                          "--sub-format", "json3", "-o", f"{tmp}/s.%(ext)s", timeout=300)
            except ytdlp.YtdlpError as e:
                log.info("captions %s (%s): %s", url, sl, e)
                continue
            files = sorted(Path(tmp).glob("s.*.json3"))
            if files:
                d = json.loads(files[0].read_text(encoding="utf-8"))
                out = []
                for ev in d.get("events", []):
                    base = ev.get("tStartMs", 0)
                    for seg in ev.get("segs") or []:
                        txt = (seg.get("utf8") or "").strip()
                        if txt:
                            out.append(((base + seg.get("tOffsetMs", 0)) / 1000, txt))
                return out
    return None


def whisper_find(url: str, key: str, duration: float, c: dict, tr=None) -> tuple[dict | None, float]:
    """Transcribes the stream 15 minutes at a time (English: the game's dialogue)
    until the scene is found. Returns (hit, seconds searched)."""
    tr = tr or transcribe.transcribe
    limit = min(duration or c.get("scan_hours", 8) * 3600, c.get("scan_hours", 8) * 3600)
    words: list[tuple[float, str]] = []
    base = f"mis-{key}"
    t = 0.0
    try:
        while t < limit:
            end = min(t + CHUNK + 30, limit)                      # 30 s overlap between chunks
            seg = download.download_audio(url, t, end, f"{base}_{int(t)}")
            r = tr(seg.path, language="en")
            seg.path.unlink(missing_ok=True)
            words += [(t + w["s"], w["w"]) for w in r["words"]]
            hit = find_scene([w for w in words if w[0] >= t - CLUSTER], c)
            if hit:
                return hit, end
            t += CHUNK
        return None, limit
    finally:
        for f in (DATA / "audio").glob(f"{base}_full.*"):        # don't keep hours of audio
            f.unlink(missing_ok=True)


def candidate_streams(s: dict, n: int) -> list[dict]:
    """A creator's OLDEST GTA VI streams/videos first — story missions come early."""
    out = []
    if s.get("youtube"):
        h = s["youtube"].lstrip("/")
        for tab in ["streams"] + (["videos"] if s.get("youtube_videos") else []):
            try:
                es = ytdlp.flat_list(f"https://www.youtube.com/{h}/{tab}", 30)
            except ytdlp.YtdlpError as e:
                if "does not have a" in str(e):
                    continue
                raise
            for e in reversed(es):
                if e.get("id") and sources.is_gta(e.get("title")) and \
                        e.get("live_status") not in ("is_live", "is_upcoming"):
                    out.append({"url": f"https://www.youtube.com/watch?v={e['id']}", "title": e.get("title"),
                                "duration": float(e.get("duration") or 0), "platform": "youtube"})
    if s.get("twitch"):
        try:
            es = ytdlp.flat_list(f"https://www.twitch.tv/{s['twitch']}/videos?filter=archives&sort=time", 30)
        except ytdlp.YtdlpError:
            es = []
        for e in reversed(es):
            vid = str(e.get("id") or "").lstrip("v")
            if vid and sources.is_gta(e.get("title")):
                out.append({"url": f"https://www.twitch.tv/videos/{vid}", "title": e.get("title"),
                            "duration": float(e.get("duration") or 0), "platform": "twitch"})
    return out[:n]


def scan_stream(db: DB, mission: str, s: dict, cand: dict, tr=None, captions_fn=None) -> dict | None:
    c = cfg(mission)
    lang = s.get("lang") or "en"
    hit, method, searched = None, None, 0.0
    if cand["platform"] == "youtube" and lang == "en":
        words = (captions_fn or caption_words)(cand["url"], "en")
        if words:
            method, searched = "captions", words[-1][0]
            hit = find_scene(words, c)
    if method is None:      # no captions (Twitch, non-English): Whisper; captions are trusted when present
        dur = cand["duration"] or float(ytdlp.info(cand["url"]).get("duration") or 0)
        key = re.sub(r"\W+", "", cand["url"].rsplit("/", 1)[-1].split("=")[-1])[:20]
        hit, searched = whisper_find(cand["url"], key, dur, c, tr=tr)
        method = "whisper"
    db.conn.execute("INSERT OR REPLACE INTO mission_scans (mission, url, streamer, status, method, scanned_s, at) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (mission, cand["url"], s["name"], "found" if hit else "not_found", method, searched, now()))
    if hit:
        db.conn.execute("INSERT OR IGNORE INTO mission_hits (mission, streamer, lang, platform, url, title, "
                        "t_anchor, t_beat, anchors, method, at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (mission, s["name"], lang, cand["platform"], cand["url"], cand["title"], hit["t"],
                         hit.get("beat"), json.dumps(hit["anchors"]), method, now()))
    db.conn.commit()
    return hit


def scan_next(db: DB, mission: str = "mandy", list_fn=None, tr=None, captions_fn=None) -> str | None:
    """Searches ONE not-yet-searched stream of a creator who has no hit yet."""
    c = cfg(mission)
    found = {r[0] for r in db.conn.execute("SELECT streamer FROM mission_hits WHERE mission=?", (mission,))}
    scanned = {r[0] for r in db.conn.execute("SELECT url FROM mission_scans WHERE mission=?", (mission,))}
    for s in sources.watchlist():
        if s["name"] in found or sources.permission(db, s) == "blocked":
            continue
        miss_key = f"mission_{mission}_exhausted_{s['name']}"
        if db.get(miss_key):
            continue
        cands = [x for x in (list_fn or candidate_streams)(s, c.get("streams_per_creator", 4))
                 if x["url"] not in scanned]
        if not cands:
            db.set(miss_key, now())        # nothing left to search for this creator
            continue
        cand = cands[0]
        try:
            hit = scan_stream(db, mission, s, cand, tr=tr, captions_fn=captions_fn)
        except Exception as e:  # noqa: BLE001 — record and move on to the next stream
            db.conn.execute("INSERT OR REPLACE INTO mission_scans (mission, url, streamer, status, note, at) "
                            "VALUES (?,?,?,?,?,?)", (mission, cand["url"], s["name"], "error", str(e)[:200], now()))
            db.conn.commit()
            log.warning("mission scan failed for %s: %s", cand["url"], e)
            return None
        if hit:
            return f"🎯 Found the {c.get('title', mission)} scene in {s['name']}'s stream at {_hms(hit['t'])}"
        return None
    return None


def _hms(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}"


# ---------- 2. building a comparison --------------------------------------

KINDS = ("compare", "single")     # 🎭 several creators back to back · one creator's full reaction


def built_today(db: DB, mission: str, kind: str = "compare") -> int:
    """Mission clips made today (rejected / dropped ones count too — no endless rebuilding)."""
    from .review import tz
    start = datetime.combine(datetime.now(tz()).date(), time(0), tz())
    rows = db.conn.execute("SELECT created_at, moment_json FROM clips WHERE format='compare'").fetchall()
    n = 0
    for r in rows:
        m = json.loads(r["moment_json"] or "{}")
        if datetime.fromisoformat(r["created_at"]) >= start and m.get("mission") == mission and \
                m.get("kind", "compare") == kind:
            n += 1
    return n


def daily_target(mission: str, kind: str) -> int:
    c = cfg(mission)
    if "daily_total" in c:          # e.g. 1 a day: comparison one day, single-creator clip the next
        if int(c["daily_total"]) <= 0:
            return 0
        from datetime import date
        return int(c["daily_total"]) if kind == KINDS[date.today().toordinal() % len(KINDS)] else 0
    return int(c.get(f"daily_{kind}", c.get("daily", 3) if kind == "compare" else 0))


def excluded(db: DB, mission: str) -> set[str]:
    """Creators taken out of this mission's clips (e.g. bad audio) — /mandy drop name."""
    return set(json.loads(db.get(f"mission_{mission}_exclude") or "[]"))


def set_excluded(db: DB, mission: str, name: str, out: bool) -> str:
    hit = db.conn.execute("SELECT streamer FROM mission_hits WHERE mission=? AND lower(replace(streamer,' ',''))="
                          "lower(replace(?,' ',''))", (mission, name)).fetchone()
    s = sources.find_streamer(name)
    real = hit["streamer"] if hit else (s["name"] if s else None)
    if not real:
        raise MissionError(f"'{name}' isn't on the watchlist.")
    ex = excluded(db, mission)
    ex = ex | {real} if out else ex - {real}
    db.set(f"mission_{mission}_exclude", json.dumps(sorted(ex)))
    return real


def pick_combo(db: DB, mission: str, k: int, rng: random.Random | None = None,
               kind: str = "compare") -> list | None:
    """k creators (one hit each) never shown together before; favours creators used
    least, and mixing Indian with global creators."""
    rng = rng or random.Random()
    col = "used" if kind == "compare" else "used_single"
    hits = {}
    for h in db.conn.execute(f"SELECT * FROM mission_hits WHERE mission=? ORDER BY {col}, id", (mission,)):
        if h["streamer"] not in hits and h["streamer"] not in excluded(db, mission) and \
                sources.permission(db, {"name": h["streamer"]}) != "blocked":
            hits[h["streamer"]] = h
    if len(hits) < k:
        return None
    used = {frozenset(x) for x in json.loads(db.get(f"mission_{mission}_{kind}_combos") or "[]")}
    best, best_score = None, None
    for combo in itertools.combinations(hits.values(), k):
        if frozenset(h["streamer"] for h in combo) in used:
            continue
        langs = {h["lang"] == "hi" for h in combo}
        score = (-sum(h[col] for h in combo), len(langs), rng.random())
        if best_score is None or score > best_score:
            best, best_score = combo, score
    return list(best) if best else None


def reaction_window(seg_path: Path, beat: float, length: float, offset: float = -6) -> tuple[float, float]:
    """Where in the downloaded piece to cut: `offset` s before the compared line
    (±2 s, nudged toward the loudest reaction)."""
    from .signals import loudness_per_second
    loud = loudness_per_second(seg_path)
    lo, hi = max(0, int(beat + offset)), min(len(loud), int(beat + offset + length))
    if hi - lo >= 3:
        sm = np.convolve(loud[lo:hi], np.ones(3) / 3, mode="same")
        peak = lo + int(np.argmax(sm))
    else:
        peak = beat + offset + length / 2
    start = min(max(peak - length * 0.5, beat + offset - 2), beat + offset + 2)
    return max(0.0, start), max(0.0, start) + length


def heading_for(names: list[str], quotes: list[str], mission: str, ask=None) -> dict:
    """Claude writes the title/caption; a fixed template if that fails."""
    c = cfg(mission)
    single = len(names) == 1
    scene = c.get("scene", "Jason fixing the kitchen sink")
    fallback = {"heading": (f"{names[0].upper()} FIXING MANDY'S SINK 😭" if single else
                            "STREAMERS FIXING MANDY'S SINK 😳") if mission == "mandy" else
                           (f"{names[0].upper()} MEETS {mission.upper()} 😭" if single else
                            f"{len(names)} STREAMERS VS {mission.upper()} 😭"),
                "caption": (f"{names[0]} vs {scene} 😭" if single else
                            f"Same moment, {len(names)} reactions — {', '.join(names)} 😭 Who did it best?"),
                "spice": 4}
    try:
        from .ranker import ask as default_ask
        res = (ask or default_ask)(
            "You write titles for a GTA VI clipping channel's YouTube Shorts / Reels. Punchy, ALL CAPS "
            "heading ≤ 45 characters (4–7 words) with one emoji — a relatable or curious line a "
            "stranger gets instantly (e.g. \"NOBODY EXPECTED MANDY TO DO THIS 😭\"), true to the clip. "
            "Caption: one line, then a comment bait (\"Who reacted best? 👇\") or a share nudge "
            "(\"Send this to your GTA squad 👀\"), then 3–5 hashtags: #GTA6 plus fitting ones from "
            "#GTA6Funny #GTA6Mandy #GTA6Story #ViceCity #GTAVI #Gaming — never #fyp/#viral spam. "
            "No real-person sexual content, no slurs; tease the reactions, not the character's body.",
            (f"Format: one streamer's reaction to a GTA VI story moment — {c.get('title', mission)}, "
             f"{scene}: {names[0]}." if single else
             f"Format: the same GTA VI story moment — {c.get('title', mission)}, {scene} "
             f"— shown as {len(names)} streamers' reactions back to back: {', '.join(names)}. "
             f"The heading must be about the comparison as a whole (e.g. how differently they reacted), "
             f"not about one streamer.") +
            "\nWhat they said:\n" +
            "\n".join(f"- {n}: {q[:200]}" for n, q in zip(names, quotes)),
            {"type": "object", "additionalProperties": False, "required": ["heading", "caption", "spice"],
             "properties": {"heading": {"type": "string"}, "caption": {"type": "string"},
                            "spice": {"type": "integer"}}},
            "mission-title")
        if res.get("heading"):
            return {**fallback, **res}
    except Exception as e:  # noqa: BLE001
        log.warning("title generation failed, using template: %s", e)
    return fallback


def build(db: DB, mission: str = "mandy", ask=None, section_fn=None, tr=None, layout_fn=None,
          rng: random.Random | None = None, kind: str = "compare", beat_fn=None,
          hit_ids: list[int] | None = None) -> int | None:
    """Creates one mission clip — kind "compare" (several creators back to back) or
    "single" (one creator's full reaction) — with status 'rerender' → the bot
    renders, checks and sends it for review. Returns the clip id, or None if not
    enough creators are found yet."""
    c = cfg(mission)
    if kind == "single":
        k, length = 1, float(c.get("single_seconds", 35))
    else:
        k, length = int(c.get("creators_per_video", 3)), float(c.get("seconds_per_creator", 12))
    offset = float(c.get("beat_offset", -6))
    if hit_ids:          # regenerate: exactly these creators, in this order
        rows = {h["id"]: h for h in db.conn.execute(
            f"SELECT * FROM mission_hits WHERE id IN ({','.join('?' * len(hit_ids))})", hit_ids)}
        combo = [rows[i] for i in hit_ids if i in rows]
    else:
        combo = pick_combo(db, mission, k, rng, kind=kind)
    if not combo:
        return None
    beats = {}
    for h in combo:
        beats[h["id"]] = (beat_fn or locate_beat)(db, h, c) if c.get("beat") else h["t_anchor"]
        if beats[h["id"]] is None:      # couldn't find the sink part: don't use this creator here
            db.conn.execute(f"UPDATE mission_hits SET {'used' if kind == 'compare' else 'used_single'} = "
                            f"{'used' if kind == 'compare' else 'used_single'} + 100 WHERE id=?", (h["id"],))
            db.conn.commit()
            log.warning("%s: no '%s' line found near the scene — skipped", h["streamer"], c.get("beat"))
            return None
    segs, quotes, words_all = [], [], []
    for h in combo:
        name = f"{mission}_{kind}_{h['id']}"
        beat = beats[h["id"]]
        seg = (section_fn or download.download_section)(h["url"], beat + offset - 6, beat + offset + length + 6, name)
        a, b = reaction_window(Path(seg.path), beat - seg.offset, length, offset)
        t = (tr or transcribe.transcribe)(seg.path, start=a, end=b, language=None if h["lang"] != "en" else "en")
        lang = t.get("language") or h["lang"]
        prepared = captions.prepare(t["words"], lang, extra_words=set(db.words()))
        if layout_fn:
            lay = layout_fn(seg.path, a, b)
        else:   # the reaction is the point: find the webcam with vision, fall back to face detection
            try:
                lay = layout.find_webcam(seg.path, a, b, ask=ask) or layout.decide(seg.path, a, b)
            except Exception as e:  # noqa: BLE001
                log.warning("webcam finder failed (%s), using face detection", e)
                lay = layout.decide(seg.path, a, b)
        segs.append({"hit": h["id"], "streamer": h["streamer"], "lang": h["lang"], "url": h["url"],
                     "stream_t": round(seg.offset + a, 2), "path": str(seg.path), "start": a, "end": b,
                     "layout": lay, "captions": prepared,
                     "bleeps": captions.bleep_windows(prepared, db.get("bleep_level") or settings()["bleep"]["level"]),
                     "tag": f"{FLAGS.get(h['lang'], '')} {h['streamer']}".strip()})
        quotes.append(t.get("text") or "")
        pos = sum(x["end"] - x["start"] for x in segs[:-1])        # this piece's place in the final video
        words_all += [{**w, "s": w["s"] + pos, "e": w["e"] + pos} for w in t["words"]]
    names = [s["streamer"] for s in segs]
    meta = heading_for(names, quotes, mission, ask=ask)
    tags = " ".join(c.get("hashtags", ["#GTA6"]))
    if kind == "single":
        segs[0]["tag"] = segs[0]["tag"] if segs[0]["lang"] != "en" else None   # name is in the credits
    cid = db.add_clip(
        status="rerender", streamer=" vs ".join(names), source_url=segs[0]["url"],
        source_start=segs[0]["stream_t"], heading=meta["heading"][:90],
        caption=f"{meta['caption']}\n\n{tags}", spice=max(1, min(6, int(meta.get("spice") or 4))),
        format="compare", lang=segs[0]["lang"] if kind == "single" else "multi",
        raw_path=segs[0]["path"], prepared=1,
        transcript_json=json.dumps(words_all),
        risk_level="medium",
        moment_json=json.dumps({"type": "compare", "kind": kind, "mission": mission, "segments": segs,
                                "quote_en": " · ".join(f"{n}: {q[:50]}" for n, q in zip(names, quotes))}),
        checks_json={"content": {"ok": True, "note": (f"🎭 Same Moment — " if kind == "compare" else "🎯 ") +
                                                     f"{c.get('title', mission)}: {', '.join(names)}"},
                     "quality": {"ok": True, "note": f"{len(segs)} × {length:.0f}s"}},
    )
    if hit_ids:
        db.log(cid, f"mission_{kind}", f"{mission}: regenerated — {', '.join(names)}")
        return cid
    col = "used" if kind == "compare" else "used_single"
    for h in combo:
        db.conn.execute(f"UPDATE mission_hits SET {col} = {col} + 1 WHERE id=?", (h["id"],))
    combos = json.loads(db.get(f"mission_{mission}_{kind}_combos") or "[]") + [names]
    db.set(f"mission_{mission}_{kind}_combos", json.dumps(combos))
    db.conn.commit()
    db.log(cid, f"mission_{kind}", f"{mission}: {', '.join(names)}")
    return cid


def redo(db: DB, clip_id: int, **kw) -> int:
    """Regenerates a mission clip from scratch: fresh downloads, transcripts,
    webcam boxes and title, same creators. The old case is closed."""
    clip = db.get_clip(clip_id)
    if not clip or clip["format"] != "compare":
        raise MissionError(f"Case #{clip_id} isn't a Mandy/mission clip.")
    m = json.loads(clip["moment_json"])
    for sgm in m["segments"]:
        Path(sgm["path"]).unlink(missing_ok=True)           # force a fresh download
    work = DATA / "renders" / f"case_{clip_id}"
    if work.exists():
        import shutil
        shutil.rmtree(work, ignore_errors=True)
    new = build(db, m.get("mission", "mandy"), kind=m.get("kind", "compare"),
                hit_ids=[sgm["hit"] for sgm in m["segments"]], **kw)
    if not new:
        raise MissionError("Couldn't rebuild — see the bot log.")
    db.update_clip(clip_id, status="rejected", reject_reason=f"regenerated as Case #{new}")
    return new


def render_compare(db: DB, clip_id: int) -> Path:
    """Renders each creator's piece with the normal branding + their name tag,
    then joins them and makes the whole thing loop seamlessly."""
    from .render import RenderError, loop_video, render_branded
    clip = db.get_clip(clip_id)
    m = json.loads(clip["moment_json"])
    work = DATA / "renders" / f"case_{clip_id}"
    use_captions = db.get("captions", "on") != "off"
    parts = []
    for i, s in enumerate(m["segments"]):
        out = work / f"part{i}.mp4"
        render_branded(s["path"], out, heading=clip["heading"] or "", case_no=clip_id,
                       spice=clip["spice"] or 4, bleeps=s.get("bleeps") or [], bleep_style=db.get("bleep_style"),
                       start=s["start"], end=s["end"], layout=s.get("layout") or {},
                       captions=s.get("captions") if use_captions else None,
                       caption_level=db.get("bleep_level"), tag=s["tag"],
                       work_dir=work / f"p{i}", loop=False,       # the joined video loops instead
                       tame_clanks=bool(cfg(m.get("mission", "mandy")).get("tame_clanks", False)))
        parts.append(out)
    final = work / "final.mp4"
    joined = work / "joined.mp4"
    lst = work / "parts.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    res = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                          "-c", "copy", "-movflags", "+faststart", str(joined)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RenderError(f"joining the reactions failed: {res.stderr[-300:]}")
    loop_video(joined, final)
    joined.unlink(missing_ok=True)
    return final


def status_text(db: DB, mission: str = "mandy") -> str:
    c = cfg(mission)
    hits = db.conn.execute("SELECT streamer, t_anchor, t_beat, used, used_single, method FROM mission_hits WHERE mission=? "
                           "ORDER BY streamer", (mission,)).fetchall()
    scans = db.conn.execute("SELECT streamer, status, COUNT(*) n FROM mission_scans WHERE mission=? "
                            "GROUP BY streamer, status", (mission,)).fetchall()
    lines = [f"🎭 {c.get('title', mission)} — {len(hits)} creators found · today: "
             f"{built_today(db, mission, 'compare')}/{daily_target(mission, 'compare')} comparison, "
             f"{built_today(db, mission, 'single')}/{daily_target(mission, 'single')} single"]
    lines += [f"  ✅ {h['streamer']} at {_hms(h['t_beat'] or h['t_anchor'])} ({h['method']}, "
              f"{h['used']} comparison / {h['used_single']} single)" for h in hits]
    ex = excluded(db, mission)
    if ex:
        lines.append(f"  🚫 left out: {', '.join(sorted(ex))} (/mandy add name to bring back)")
    found = {h["streamer"] for h in hits}
    pending = {}
    for r in scans:
        if r["streamer"] not in found:
            pending[r["streamer"]] = pending.get(r["streamer"], 0) + r["n"]
    lines += [f"  🔎 {n}: {k} stream(s) searched, not found yet" for n, k in sorted(pending.items())]
    return "\n".join(lines)
